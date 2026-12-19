"""Replay both checkpoints on the original partition. Never train or select on test."""
import argparse
import base64
import hashlib
import json
import shutil
from pathlib import Path
from PIL import Image

import pandas as pd
import torch
from torch.utils.data import DataLoader

from scripts.similarity import screen, sensitivity
from backend.model_utils import load_checkpoint_model, compute_gradcam_overlay_base64
from backend.preprocessing import get_eval_transform, load_class_mapping
from train import (MagneticTileDataset, discover_dataset_samples, evaluate_model_on_loader,
                   make_stratified_splits, resolve_dataset_dir, set_global_seed, PROJECT_ROOT)

OUT = PROJECT_ROOT / "results"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir")
    args = parser.parse_args()
    cfg = load_class_mapping()
    metrics = json.loads((PROJECT_ROOT / "models/metrics.json").read_text())
    set_global_seed(metrics["seed"])
    names = cfg["class_names"]
    df, stats = discover_dataset_samples(resolve_dataset_dir(args.data_dir), cfg)
    partitions = make_stratified_splits(df, metrics["seed"])
    manifest = pd.concat([part.assign(split=key) for part, key in
                          zip(partitions, ["train", "val", "test"])])
    recorded = metrics["dataset"]
    for field in ("total_images_used", "excluded_png_masks", "duplicate_images_removed",
                  "raw_folder_counts", "target_class_counts"):
        if stats[field] != recorded[field]:
            raise ValueError(f"Dataset mismatch: {field}")
    if not manifest["md5"].is_unique or not manifest["filepath"].is_unique:
        raise ValueError("Duplicate in split manifest")
    for name, split in manifest.groupby("split"):
        if (len(split) != recorded["split_sizes"][name] or
                split.target_class.value_counts().to_dict() != recorded["split_class_counts"][name]):
            raise ValueError(f"Invalid partition: {name}")
    train = partitions[0]
    weights = [len(train) / (len(names) * (train.target_class == name).sum()) for name in names]
    if [round(w, 4) for w in weights] != [recorded["class_weights_train"][name] for name in names]:
        raise ValueError("Dataset distribution differs from the recorded run")
    target = OUT / "split.csv"
    content = manifest.drop(columns="filepath").to_csv(index=False, lineterminator="\n")
    if target.exists() and target.read_text() != content:
        raise ValueError("Split or file hashes differ from results/split.csv")
    test = partitions[-1]
    for sample in metrics["exported_test_samples"]:
        source = test[(test.filename == sample["original_filename"]) &
                      (test.raw_category == sample["raw_category"]) &
                      (test.target_class == sample["target_class"])]
        if len(source) != 1 or (PROJECT_ROOT / sample["sample_file"]).read_bytes() != Path(source.iloc[0].filepath).read_bytes():
            raise ValueError(f"Sample does not match its test image: {sample}")
    dataset = MagneticTileDataset(test, get_eval_transform())
    # The original loss averages batch means by batch size. Preserve its batch boundaries.
    batch_size = metrics.get("batch_size", 32)
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=False)
    validation = DataLoader(MagneticTileDataset(partitions[1], get_eval_transform()),
                            batch_size=batch_size, shuffle=False)
    comparison = pd.read_csv(OUT / "comparison.csv").rename(columns={
        "rappel_defaut_critique": "critical_recall", "f1_defaut_critique": "critical_f1",
        "temps_inference_ms_cpu": "inference_time_ms_cpu"})
    if len(comparison) != 2:
        raise ValueError("Expected two model comparisons")
    audit = {"torch": str(torch.__version__), "seed": metrics["seed"], "test_size": len(test)}
    audit["partitions"] = recorded["split_class_counts"]
    audit["unique_files"] = int(manifest.md5.nunique())
    audit["batch_size"] = batch_size
    excluded, audit["similarity"] = screen(manifest, OUT)
    print("Similarity:", audit["similarity"])
    audit["sensitivity"] = {}
    for i, key in enumerate(["baseline_model_file", "best_model_file"]):
        path = PROJECT_ROOT / metrics[key]
        model, meta = load_checkpoint_model(path)
        arch = meta["architecture"]
        recorded_model = metrics["models"][arch]
        if meta["class_names"] != names or meta["training_meta"] != recorded_model["training_meta"]:
            raise ValueError(f"Metadata mismatch: {arch}")
        criterion = torch.nn.CrossEntropyLoss(weight=torch.tensor(weights, dtype=torch.float32) if i else None)
        report = evaluate_model_on_loader(model, loader, criterion, torch.device("cpu"), names)
        scores = {k: v for k, v in report.items() if k not in ("y_true", "y_pred")}
        val = evaluate_model_on_loader(model, validation, criterion, torch.device("cpu"), names)
        if val["macro_f1"] != meta["training_meta"]["best_val_macro_f1"]:
            raise ValueError(f"Validation macro-F1 differs for {arch}")
        scores_csv = {**scores, "inference_time_ms_cpu": meta["inference_time_ms_cpu"]}
        if recorded_model["inference_time_ms_cpu"] != meta["inference_time_ms_cpu"] or any(
                scores_csv[col] != value for col, value in comparison.iloc[i].items()
                if col not in ("modele", "architecture")):
            raise ValueError(f"Comparison CSV mismatch: {arch}")
        for source in [meta["test_metrics"], metrics["models"][arch]["test_metrics"]]:
            if any(source[k] != v for k, v in scores.items()):
                raise ValueError(f"{arch} differs from recorded metrics: {scores}")
        audit[arch] = dict(scores, validation_macro_f1=val["macro_f1"], sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        audit["sensitivity"][arch] = sensitivity(test, report, excluded, names)
        print(arch, scores, "Sensitivity:", audit["sensitivity"][arch])
    sample = PROJECT_ROOT / "samples/exemple_1.jpg"
    with Image.open(sample) as original:
        tensor = get_eval_transform()(original.convert("RGB")).unsqueeze(0)
        with torch.no_grad():
            predicted = int(model(tensor).argmax())
        cam = compute_gradcam_overlay_base64(model, arch, tensor, original, predicted)
        (OUT / "example_cam.png").write_bytes(base64.b64decode(cam))
    target.write_text(content)
    errors = OUT / "errors"
    errors.mkdir(exist_ok=True)
    audit["errors"] = []
    for i, (truth, pred) in enumerate(zip(report["y_true"], report["y_pred"])):
        if truth == pred:
            continue
        row = test.iloc[i]
        image = Path(row.filepath)
        tensor = dataset[i][0].unsqueeze(0)
        with torch.no_grad():
            prob = model(tensor).softmax(1)[0]
        if int(prob.argmax()) != pred:
            raise ValueError("Unexpected difference between batched and single inference")
        with Image.open(image) as original:
            cam = compute_gradcam_overlay_base64(model, arch, tensor, original, pred)
        shutil.copyfile(image, errors / image.name)
        (errors / f"{image.stem}.png").write_bytes(base64.b64decode(cam))
        audit["errors"].append(dict(filename=image.name, category=row.raw_category,
                                    actual=names[truth], predicted=names[pred],
                                    confidence=round(float(prob[pred]), 5)))
    (OUT / "audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    print(audit["errors"])


if __name__ == "__main__":
    main()
