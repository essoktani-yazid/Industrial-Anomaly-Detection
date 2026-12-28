"""Validate and summarize the three predetermined seed runs without choosing on test.

The deployable candidate is seed 42 (declared before training). The remaining
seeds estimate training variability on the same fixed test set.
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, recall_score

SEEDS = (42, 123, 2027)
ARCHS = ("baseline_cnn", "resnet18_improved")
NAMES = ["etat_normal", "defaut_superficiel", "defaut_critique"]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    summaries = []
    manifest_hash = None
    reference = out / "protocol/split.csv"
    for seed in SEEDS:
        root = args.runs / f"seed-{seed}"
        m = json.loads((root / "models/metrics.json").read_text())
        assert m["protocol"] == "grouped-v2" and m["seed"] == seed
        assert m["split_seed"] == 42
        assert m["dataset"]["grouping"]["cross_partition_flagged_pairs"] == 0
        manifest = root / "results/split.csv"
        assert digest(manifest) == m["split_sha256"]
        if reference.exists():
            assert digest(reference) == m["split_sha256"], "Partition differs from frozen manifest"
        if manifest_hash is None:
            manifest_hash = m["split_sha256"]
        else:
            assert manifest_hash == m["split_sha256"], "Different splits per seed"
        test = pd.read_csv(manifest).query("split == 'test'")
        predictions = pd.read_csv(root / "results/predictions.csv")
        assert predictions.md5.tolist() == test.md5.tolist()
        assert predictions.target_class.tolist() == test.target_class.tolist()
        for arch, filename in zip(ARCHS, ("baseline_model.pth", "best_model.pth")):
            model = m["models"][arch]
            assert model["sha256"] == digest(root / "models" / filename)
            metrics = model["test_metrics"]
            y, pred = predictions.target_class, predictions[arch + "_prediction"]
            assert confusion_matrix(y, pred, labels=NAMES).tolist() == metrics["confusion_matrix"]
            assert round(accuracy_score(y, pred), 4) == metrics["accuracy"]
            assert round(f1_score(y, pred, labels=NAMES, average="macro", zero_division=0), 4) == metrics["macro_f1"]
            assert round(recall_score(y, pred, labels=["defaut_critique"], average="macro", zero_division=0), 4) == metrics["critical_recall"]
            summaries.append(dict(seed=seed, architecture=arch, accuracy=metrics["accuracy"],
                                  macro_f1=metrics["macro_f1"], critical_recall=metrics["critical_recall"],
                                  best_val_macro_f1=model["training_meta"]["best_val_macro_f1"],
                                  temperature=model["calibration"]["temperature"],
                                  test_ece_before=model["calibration"]["test_before"]["ece_15"],
                                  test_ece_after=model["calibration"]["test_after"]["ece_15"]))
        # Keep all numeric traces and prediction records, but avoid duplicating
        # large weights for the non-deployment seeds in Git history.
        destination = out / "runs" / f"seed-{seed}"
        destination.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / "models/metrics.json", destination / "metrics.json")
        shutil.copy2(root / "results/predictions.csv", destination / "predictions.csv")

    frame = pd.DataFrame(summaries)
    frame.to_csv(out / "seed_metrics.csv", index=False)
    fields = ["accuracy", "macro_f1", "critical_recall", "test_ece_before", "test_ece_after"]
    summary = frame.groupby("architecture")[fields].agg(["mean", "std"])
    aggregate = {arch: {metric: {"mean": float(summary.loc[arch, (metric,"mean")]),
                                "sample_std": float(summary.loc[arch, (metric,"std")])}
                         for metric in fields} for arch in ARCHS}
    (out / "aggregate.json").write_text(json.dumps({"seeds": SEEDS, "deployment_seed": 42,
        "split_sha256": manifest_hash, "fixed_test": True, "metrics": aggregate}, indent=2) + "\n")
    candidate = out / "candidate"
    shutil.copytree(args.runs / "seed-42", candidate, dirs_exist_ok=True)
    # Generate a concise scientific addendum from measured results; no hard-coded scores.
    lines = ["# Résultats du protocole groupé v2", "",
             "Les trois entraînements utilisent le même jeu de test, séparé par groupes visuels.",
             "La graine 42 est désignée à l'avance pour le candidat. Aucun classement par métrique test.",
             "Ces groupes ne sont pas des identifiants de pièces physiques.", "",
             "| Modèle | Graine | Accuracy | Macro-F1 | Rappel critique | ECE avant/après |",
             "|---|---:|---:|---:|---:|---:|"]
    for row in summaries:
        lines.append(f"| {row['architecture']} | {row['seed']} | {row['accuracy']:.2%} | {row['macro_f1']:.4f} | {row['critical_recall']:.2%} | {row['test_ece_before']:.4f} / {row['test_ece_after']:.4f} |")
    lines += ["", "## Variabilité (moyenne ± écart-type échantillonnal sur 3 graines)", "",
              "| Modèle | Accuracy | Macro-F1 | Rappel critique |", "|---|---:|---:|---:|"]
    for arch, metrics in aggregate.items():
        lines.append("| " + arch + " | " + " | ".join(
            f"{metrics[k]['mean']:.4f} ± {metrics[k]['sample_std']:.4f}" for k in fields[:3]) + " |")
    lines += ["", "La température est ajustée exclusivement sur les logits de validation. ECE (15 intervalles), NLL et Brier sont disponibles par graine.",
              "Un score calibré sur ce corpus ne prouve pas sa calibration sur des lots externes.",
              "", "Le candidat et les checkpoints d'origine sont séparés. Ne remplacer la livraison historique qu'après validation de la nouvelle intégration et régénération de ses livrables."]
    (out / "RESULTS.md").write_text("\n".join(lines) + "\n")
    print(frame.to_string(index=False))
    print("All three seed manifests, checkpoint hashes and test scores verified.")


if __name__ == "__main__":
    main()
