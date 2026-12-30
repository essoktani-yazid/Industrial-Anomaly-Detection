"""Group visually similar images before splitting, without using model predictions.

A group approximates a related view, not a verified physical tile or lot.
Thresholds are fixed from the previous exploratory audit; union-find prevents
transitive pairs from leaking across train, validation and test.
"""
from __future__ import annotations

import hashlib
from itertools import permutations
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageFilter
from sklearn.model_selection import StratifiedGroupKFold

COARSE_THRESHOLD = .99
DETAIL_THRESHOLD = .50
SPLIT_SEED = 42
FRACTIONS = np.array([.70, .15, .15])


def _unit(vector):
    x = np.asarray(vector, dtype=np.float32).ravel()
    x -= x.mean()
    length = np.linalg.norm(x)
    return x / length if length > 0 else np.zeros_like(x)


def group_views(df: pd.DataFrame):
    """Return deterministic group IDs and complete similarity-edge evidence."""
    df = df.sort_values("md5").reset_index(drop=True).copy()
    if not df.md5.is_unique:
        raise ValueError("Exact duplicate files must be removed before grouping")
    parent = list(range(len(df)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        a, b = root(i), root(j)
        if a != b:
            parent[max(a, b)] = min(a, b)

    coarse, detail, decoded = [], [], {}
    identical = []
    for i, path in enumerate(df.filepath):
        with Image.open(path) as source:
            grey = source.convert("L")
            digest = (grey.size, hashlib.sha256(grey.tobytes()).hexdigest())
            if digest in decoded:
                j = decoded[digest]
                union(i, j)
                identical.append((j, i))
            else:
                decoded[digest] = i
            coarse.append(_unit(np.asarray(grey.resize((32, 32), Image.Resampling.BILINEAR))))
            large = grey.resize((224, 224), Image.Resampling.BICUBIC)
            blur = large.filter(ImageFilter.GaussianBlur(3))
            detail.append(_unit(np.asarray(large, dtype=np.float32) - np.asarray(blur, dtype=np.float32)))

    coarse = np.stack(coarse)
    similarity = coarse @ coarse.T
    pairs = np.argwhere(np.triu(similarity > COARSE_THRESHOLD, k=1))
    edges = []
    for i, j in pairs:
        r = float(np.dot(detail[i], detail[j]))
        if r > DETAIL_THRESHOLD:
            union(int(i), int(j))
            edges.append((int(i), int(j), float(similarity[i, j]), r, "visual"))
    edges.extend((j, i, 1., 1., "identical_decoded") for j, i in identical)
    df["group_id"] = [df.md5.iloc[root(i)] for i in range(len(df))]
    evidence = pd.DataFrame([
        dict(md5_a=df.md5.iloc[i], md5_b=df.md5.iloc[j],
             filename_a=df.filename.iloc[i], filename_b=df.filename.iloc[j],
             correlation=a, detail_correlation=b, reason=kind)
        for i, j, a, b, kind in edges
    ], columns=["md5_a", "md5_b", "filename_a", "filename_b",
                "correlation", "detail_correlation", "reason"])
    return df, evidence, {"coarse_pairs": len(pairs), "flagged_pairs": len(edges),
                           "unique_decoded": len(decoded), "groups": int(df.group_id.nunique()),
                           "largest_group": int(df.group_id.value_counts().max())}


def select_partitions(df: pd.DataFrame, seed: int = SPLIT_SEED):
    """Choose a quota-balanced partition using categories only, not model scores.

    Try deterministic 7-fold grouped stratifications, combine 5/1/1 folds.
    Exact ratios are not guaranteed because groups are indivisible.
    """
    categories = sorted(df.raw_category.unique())
    counts = df.raw_category.value_counts().reindex(categories).to_numpy()
    # Normalize errors per original category so minority classes matter.
    target = FRACTIONS[:, None] * counts
    best = None
    for attempt in range(12):
        splitter = StratifiedGroupKFold(n_splits=7, shuffle=True, random_state=seed + attempt)
        folds = [test for _, test in splitter.split(df, df.raw_category, df.group_id)]
        fold_counts = np.array([df.iloc[f].raw_category.value_counts().reindex(categories, fill_value=0)
                                for f in folds])
        for val, test in permutations(range(7), 2):
            actual = np.stack((counts - fold_counts[val] - fold_counts[test],
                               fold_counts[val], fold_counts[test]))
            if np.any(actual == 0):
                continue
            error = float(np.square((actual - target) / np.maximum(target, 1)).mean())
            key = (error, attempt, val, test)
            if best is None or key < best[0]:
                best = (key, folds, val, test)
    if best is None:
        raise ValueError("Cannot create three grouped splits containing every source category")
    _, folds, val, test = best
    df = df.copy()
    df["split"] = "train"
    df.loc[df.index[folds[val]], "split"] = "val"
    df.loc[df.index[folds[test]], "split"] = "test"
    assert df.groupby("group_id").split.nunique().max() == 1
    return df


def make_grouped_manifest(df, seed=SPLIT_SEED):
    grouped, edges, stats = group_views(df)
    manifest = select_partitions(grouped, seed)
    lookup = manifest.set_index("md5").split
    edges["split_a"] = edges.md5_a.map(lookup)
    edges["split_b"] = edges.md5_b.map(lookup)
    n_cross = int((edges.split_a != edges.split_b).sum())
    if n_cross:
        raise AssertionError("Flagged related views cross partitions")
    stats.update(split_seed=seed, cross_partition_flagged_pairs=n_cross,
                 coarse_threshold=COARSE_THRESHOLD, detail_threshold=DETAIL_THRESHOLD,
                 method="stratified_group_7fold_5_1_1",
                 scope="Visual groups are not verified physical tile or lot IDs")
    return manifest, edges, stats


def write_manifest(manifest, edges, stats, out: Path):
    import json
    out.mkdir(parents=True, exist_ok=True)
    manifest.drop(columns="filepath").to_csv(out / "split.csv", index=False, lineterminator="\n")
    edges.to_csv(out / "group_edges.csv", index=False, lineterminator="\n")
    (out / "grouping.json").write_text(json.dumps(stats, indent=2) + "\n")


def load_frozen_manifest(df, protocol: Path):
    """Verify incoming dataset against the published split; never regenerate folds.

    This prevents a scikit-learn version change from silently changing test membership.
    """
    import json
    recorded = pd.read_csv(protocol / "split.csv", dtype={"md5": str, "group_id": str})
    edges = pd.read_csv(protocol / "group_edges.csv", dtype={"md5_a": str, "md5_b": str})
    stats = json.loads((protocol / "grouping.json").read_text())
    columns = ["md5", "filename", "raw_category", "target_class", "label"]
    if not recorded.md5.is_unique or not df.md5.is_unique:
        raise ValueError("Duplicate MD5 in dataset or frozen manifest")
    if set(recorded.md5) != set(df.md5):
        raise ValueError("Dataset files differ from frozen manifest")
    merged = recorded.merge(df[columns + ["filepath"]], on=columns, how="left", validate="one_to_one")
    if merged.filepath.isna().any():
        raise ValueError("Dataset categories or filenames differ from frozen manifest")
    if set(merged.split) != {"train", "val", "test"} or merged.groupby("group_id").split.nunique().max() != 1:
        raise ValueError("Invalid frozen group partition")
    if not (merged.groupby("split").raw_category.nunique() == merged.raw_category.nunique()).all():
        raise ValueError("Missing categories in frozen split")
    lookup = merged.set_index("md5").split
    a, b = edges.md5_a.map(lookup), edges.md5_b.map(lookup)
    if a.isna().any() or b.isna().any() or (a != b).any():
        raise ValueError("Frozen edge crosses splits or references missing image")
    if len(edges) != stats["flagged_pairs"] or stats["cross_partition_flagged_pairs"] != 0:
        raise ValueError("Grouping evidence differs from metadata")
    return merged, edges, stats
