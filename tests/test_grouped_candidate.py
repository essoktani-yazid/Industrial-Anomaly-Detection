"""Smoke tests of the published, opt-in grouped-v2 model artifacts."""
from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
from pathlib import Path

import pytest
import torch
from fastapi.testclient import TestClient
from PIL import Image

from backend.app import app
from backend.preprocessing import preprocess_image_bytes

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "experiments/grouped-v2/candidate"
METRICS = CANDIDATE / "models/metrics.json"
pytestmark = pytest.mark.skipif(not METRICS.exists(), reason="Grouped experiment not yet published")


@pytest.fixture
def candidate_client(monkeypatch, tmp_path):
    monkeypatch.setenv("TILEVISION_ARTIFACT_ROOT", str(CANDIDATE))
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "candidate.db"))
    monkeypatch.setenv("INFERENCE_DEVICE", "cpu")
    for name in ("METRICS_PATH", "MODEL_PATH", "BASELINE_PATH"):
        monkeypatch.delenv(name, raising=False)
    with TestClient(app) as client:
        yield client


def test_candidate_metadata_and_checkpoint_integrity(candidate_client):
    metrics = json.loads(METRICS.read_text())
    assert metrics["protocol"] == "grouped-v2"
    assert metrics["seed"] == 42
    assert metrics["dataset"]["grouping"]["cross_partition_flagged_pairs"] == 0
    assert metrics["dataset"]["split_sizes"] == {"train": 957, "val": 193, "test": 194}
    assert hashlib.sha256((CANDIDATE / "results/split.csv").read_bytes()).hexdigest() == metrics["split_sha256"]
    for arch, file in (("baseline_cnn", "baseline_model.pth"), ("resnet18_improved", "best_model.pth")):
        recorded = metrics["models"][arch]
        assert hashlib.sha256((CANDIDATE / "models" / file).read_bytes()).hexdigest() == recorded["sha256"]
        assert recorded["calibration"]["fit_partition"] == "val"
    response = candidate_client.get("/health")
    assert response.status_code == 200
    assert response.json()["model_loaded"] is True
    info = candidate_client.get("/model-info")
    assert info.status_code == 200
    data = info.json()
    assert data["comparison_available"] is True
    assert data["architecture"] == "resnet18_improved"
    assert data["test_metrics"] == metrics["models"]["resnet18_improved"]["test_metrics"]
    assert data["dataset_summary"]["split_sizes"]["test"] == 194
    for predictor in (app.state.predictor, app.state.baseline):
        assert predictor.calibration_applied
        assert predictor.temperature == metrics["models"][predictor.meta["architecture"]]["calibration"]["temperature"]


def test_candidate_predict_and_calibrated_comparison(candidate_client):
    metrics = json.loads(METRICS.read_text())
    with (CANDIDATE / "results/predictions.csv").open(newline="") as f:
        recorded = {(row["filename"], row["raw_category"]): row for row in csv.DictReader(f)}
    for sample in metrics["exported_test_samples"]:
        expected_row = recorded[(sample["original_filename"], sample["raw_category"])]
        assert expected_row["target_class"] == sample["target_class"]
        path = CANDIDATE / sample["sample_file"]
        data = path.read_bytes()
        tensor, _ = preprocess_image_bytes(data)
        files = {"file": (path.name, data, "image/jpeg")}
        response = candidate_client.post("/predict?include_gradcam=true", files=files)
        assert response.status_code == 200
        payload = response.json()
        # Model errors are part of the published experiment, not API failures.
        assert payload["predicted_class"] == expected_row["resnet18_improved_prediction"]
        assert payload["confidence"] == pytest.approx(float(expected_row["resnet18_improved_confidence_calibrated"]), abs=1e-4)
        assert "calibré" in payload["message"]
        assert sum(x["probability"] for x in payload["top_3"]) == pytest.approx(1, abs=1e-5)
        with Image.open(io.BytesIO(base64.b64decode(payload["gradcam_base64"]))) as image:
            assert image.format == "PNG"
        compare = candidate_client.post("/compare", files=files)
        assert compare.status_code == 200
        for model in (app.state.predictor, app.state.baseline):
            with torch.no_grad():
                expected = (model.model(tensor.to(model.device)) / model.temperature).softmax(1)[0].tolist()
            arch = model.meta["architecture"]
            result = compare.json()[arch]
            assert result["predicted_class"] == expected_row[f"{arch}_prediction"]
            assert result["confidence"] == pytest.approx(float(expected_row[f"{arch}_confidence_calibrated"]), abs=1e-4)
            for entry in result["top_3"]:
                idx = model.meta["class_names"].index(entry["class_name"])
                assert entry["probability"] == pytest.approx(expected[idx], abs=1e-6)
        assert payload["confidence"] == compare.json()["resnet18_improved"]["confidence"]
    bad = candidate_client.post("/predict", files={"file": ("bad.jpg", b"bad data", "image/jpeg")})
    assert bad.status_code == 400
