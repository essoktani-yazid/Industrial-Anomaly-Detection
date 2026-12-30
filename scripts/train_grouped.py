"""Train both architectures under a fixed, group-disjoint split and explicit seed.

The original delivery remains untouched. Every run writes to its own directory;
seed 42 is designated for deployment before seeing any test scores.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from PIL import Image
from sklearn.utils.class_weight import compute_class_weight
from torch.utils.data import DataLoader

from backend.model_utils import compute_gradcam_overlay_base64
from backend.preprocessing import get_eval_transform, get_train_transform, get_preprocessing_spec, load_class_mapping
from scripts.grouped_split import load_frozen_manifest, SPLIT_SEED
from train import (
    MagneticTileDataset, benchmark_cpu_inference_ms, discover_dataset_samples,
    evaluate_model_on_loader, export_test_samples, get_training_device, plot_confusion_matrices,
    plot_dataset_distribution, plot_training_curves, resolve_dataset_dir,
    save_checkpoint, set_global_seed, train_baseline_model, train_improved_model,
)


def logits_for(model, loader):
    values, labels = [], []
    model.eval()
    device = next(model.parameters()).device
    with torch.no_grad():
        for x, y in loader:
            values.append(model(x.to(device)).cpu())
            labels.append(y.cpu())
    return torch.cat(values), torch.cat(labels)


def calibration_stats(logits, labels, temperature=1.):
    probs = (logits / temperature).softmax(1)
    confidence, prediction = probs.max(1)
    correct = prediction.eq(labels).float()
    ece = 0.
    for idx in range(15):
        lo, hi = idx / 15, (idx + 1) / 15
        mask = (confidence >= lo) & ((confidence < hi) if idx < 14 else (confidence <= hi))
        if mask.any():
            ece += float(mask.float().mean() * (confidence[mask].mean() - correct[mask].mean()).abs())
    return {"nll": round(float(torch.nn.functional.cross_entropy(logits / temperature, labels)), 6),
            "ece_15": round(ece, 6),
            "brier": round(float((probs - torch.nn.functional.one_hot(labels, logits.shape[1])).square().sum(1).mean()), 6)}


def fit_temperature(logits, labels):
    # Deterministic bounded grid search on validation NLL only. No test access.
    temperatures = np.geomspace(.25, 8., 201)
    return float(min(temperatures, key=lambda t: torch.nn.functional.cross_entropy(logits / float(t), labels).item()))


def without_predictions(report):
    return {k: v for k, v in report.items() if k not in {"y_true", "y_pred"}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir")
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--protocol", type=Path, default=Path("experiments/grouped-v2/protocol"))
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--baseline-epochs", type=int, default=16)
    p.add_argument("--warmup-epochs", type=int, default=4)
    p.add_argument("--finetune-epochs", type=int, default=20)
    p.add_argument("--batch-size", type=int, default=32)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--workers", type=int, default=0)
    args = p.parse_args()
    if min(args.baseline_epochs, args.warmup_epochs, args.finetune_epochs, args.batch_size, args.threads) < 1:
        p.error("positive epochs, batch size and threads are required")
    torch.set_num_threads(args.threads)
    started = time.monotonic()
    cfg = load_class_mapping()
    names = cfg["class_names"]
    paths = {x: args.output / x for x in ("models", "results", "samples")}
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    df, stat = discover_dataset_samples(resolve_dataset_dir(args.data_dir), cfg)
    manifest, edges, grouping = load_frozen_manifest(df, args.protocol)
    # Copy the exact frozen manifest bytes; CSV serialization may vary by pandas version.
    import shutil
    for name in ("split.csv", "group_edges.csv", "grouping.json"):
        shutil.copyfile(args.protocol / name, paths["results"] / name)
    splits = [manifest[manifest.split == split].reset_index(drop=True) for split in ("train", "val", "test")]
    train, val, test = splits
    print("Grouping:", grouping, flush=True)
    print(manifest.groupby(["split", "raw_category"]).size().unstack().to_string(), flush=True)
    weights = compute_class_weight(class_weight="balanced", classes=np.arange(len(names)), y=train.label.to_numpy())
    w = torch.tensor(weights, dtype=torch.float32)
    device = get_training_device()
    training = MagneticTileDataset(train, get_train_transform())
    validation = MagneticTileDataset(val, get_eval_transform())
    testing = MagneticTileDataset(test, get_eval_transform())
    def loaders():
        generator = torch.Generator().manual_seed(args.seed)
        return (
            DataLoader(training, batch_size=args.batch_size, shuffle=True, generator=generator, num_workers=args.workers),
            DataLoader(validation, batch_size=args.batch_size, shuffle=False, num_workers=args.workers),
            DataLoader(testing, batch_size=args.batch_size, shuffle=False, num_workers=args.workers),
        )

    meta_models = {}
    reports = {}
    predictions = test[["md5", "filename", "raw_category", "target_class", "group_id"]].copy()
    # Use identical initial RNG seeds and data loader seeds for each architecture.
    for arch, filename, dropout in [("baseline_cnn", "baseline_model.pth", .35),
                                    ("resnet18_improved", "best_model.pth", .4)]:
        set_global_seed(args.seed)
        train_loader, val_loader, test_loader = loaders()
        if arch == "baseline_cnn":
            model, hist, meta = train_baseline_model(train_loader, val_loader, device, names,
                    epochs=args.baseline_epochs, class_weights_tensor=w)
        else:
            model, hist, meta = train_improved_model(train_loader, val_loader, w, device, names,
                    warmup_epochs=args.warmup_epochs, finetune_epochs=args.finetune_epochs, freeze_batchnorm=True)
        val_logits, val_labels = logits_for(model, val_loader)
        temperature = fit_temperature(val_logits, val_labels)
        criterion = torch.nn.CrossEntropyLoss(weight=w.to(device))
        test_report = evaluate_model_on_loader(model, test_loader, criterion, device, names)
        test_logits, test_labels = logits_for(model, test_loader)
        calibration = {"temperature": temperature, "fit_partition": "val",
                       "validation_before": calibration_stats(val_logits, val_labels),
                       "validation_after": calibration_stats(val_logits, val_labels, temperature),
                       "test_before": calibration_stats(test_logits, test_labels),
                       "test_after": calibration_stats(test_logits, test_labels, temperature)}
        probs = (test_logits / temperature).softmax(1)
        predictions[arch + "_prediction"] = [names[i] for i in test_report["y_pred"]]
        predictions[arch + "_confidence_calibrated"] = probs.max(1).values.numpy()
        duration = benchmark_cpu_inference_ms(model, testing)
        path = paths["models"] / filename
        save_checkpoint(model, path, arch, cfg, test_report, duration, dropout, meta)
        # Keep calibration alongside the model; existing API serves raw softmax until explicit promotion.
        meta_models[arch] = {"architecture_label": (
            "BaselineCNN pondéré (3 blocs, from scratch)" if arch == "baseline_cnn" else
            "ResNet-18 ImageNet, fine-tuning, tête régularisée et loss pondérée"),
            "training_meta": meta, "history": hist, "test_metrics": without_predictions(test_report),
            "inference_time_ms_cpu": duration, "calibration": calibration,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        reports[arch] = test_report
        print(arch, meta_models[arch]["test_metrics"], flush=True)

    # Fixed sample policy: first matching real test image by deterministic MD5 order,
    # never choose examples according to a test prediction.
    samples = export_test_samples(test, paths["samples"])
    image = paths["samples"] / "exemple_1.jpg"
    model.eval()
    with Image.open(image) as original:
        rgb = original.convert("RGB")
        tensor = get_eval_transform()(rgb).unsqueeze(0)
        with torch.no_grad():
            idx = int(model(tensor).argmax())
        cam = compute_gradcam_overlay_base64(model, "resnet18_improved", tensor, rgb, idx)
        (paths["results"] / "example_cam.png").write_bytes(base64.b64decode(cam))
    # Exact prediction records allow reviewers to recompute confusion matrices.
    predictions.to_csv(paths["results"] / "predictions.csv", index=False)
    labels = [cfg["display_names"][n] for n in names]
    plot_confusion_matrices(np.array(reports["baseline_cnn"]["confusion_matrix"]),
        np.array(reports["resnet18_improved"]["confusion_matrix"]), labels, paths["results"] / "confusion_matrix.png")
    plot_training_curves(meta_models["baseline_cnn"]["history"], meta_models["resnet18_improved"]["history"],
        args.warmup_epochs, paths["results"] / "training_curves.png")
    plot_dataset_distribution(stat, paths["results"] / "dataset_distribution.png")
    rows = []
    for arch, m in meta_models.items():
        scores = m["test_metrics"]
        rows.append(dict(modele=arch, architecture=m["architecture_label"],
                         accuracy=scores["accuracy"], macro_f1=scores["macro_f1"],
                         macro_precision=scores["macro_precision"], macro_recall=scores["macro_recall"],
                         rappel_defaut_critique=scores["critical_recall"], f1_defaut_critique=scores["critical_f1"],
                         temps_inference_ms_cpu=m["inference_time_ms_cpu"]))
    pd.DataFrame(rows).to_csv(paths["results"] / "comparison.csv", index=False)
    manifest_sha = hashlib.sha256((paths["results"] / "split.csv").read_bytes()).hexdigest()
    payload = {
        "project": "Projet 3 : Classification d'anomalies industrielles",
        "protocol": "grouped-v2", "seed": args.seed, "split_seed": SPLIT_SEED, "split_sha256": manifest_sha,
        "framework": "PyTorch", "pytorch_version": str(torch.__version__), "training_device": str(device),
        "batch_size": args.batch_size, "warmup_epochs": args.warmup_epochs,
        "epochs_requested": {"baseline": args.baseline_epochs, "finetune": args.finetune_epochs},
        "best_model_file": "models/best_model.pth", "baseline_model_file": "models/baseline_model.pth",
        "active_architecture": "resnet18_improved",
        "preprocessing": get_preprocessing_spec(),
        "dataset": {**stat, "split_sizes": {k: len(x) for k,x in zip(("train","val","test"), splits)},
                    "split_class_counts": {k: {c: int((x.target_class == c).sum()) for c in names}
                                           for k,x in zip(("train","val","test"), splits)},
                    "class_weights_train": {c: round(float(v), 4) for c,v in zip(names, weights)},
                    "grouping": grouping},
        "models": meta_models, "exported_test_samples": samples,
        "limitations": ["Risque de faux négatif critique : validation humaine indispensable.",
                        "Les groupes visuels ne sont pas des identifiants de pièces ou de lots physiques.",
                        "Le jeu de test est issu d'un seul domaine et le regroupement par gravité est pédagogique.",
                        "Les probabilités calibrées sont évaluées sur ce corpus uniquement ; pas de garantie externe."],
        "runtime_seconds": round(time.monotonic() - started, 1), "platform": platform.platform(),
    }
    (paths["models"] / "metrics.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print("Completed", args.seed, manifest_sha, flush=True)


if __name__ == "__main__":
    main()
