"""Post-hoc visual similarity diagnostic. Never used for fitting or checkpoint selection."""
import hashlib

import numpy as np
import pandas as pd
from PIL import Image, ImageFilter
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score


def screen(manifest, out):
    """Flag similar lighting AND spatial detail across partitions, independently of labels."""
    pixels, coarse, details = set(), [], []
    for path in manifest.filepath:
        with Image.open(path) as img:
            grey = img.convert("L")
            pixels.add((grey.size, hashlib.sha256(grey.tobytes()).digest()))
            coarse.append(np.asarray(grey.resize((32, 32), Image.Resampling.BILINEAR)).ravel())
            image = grey.resize((224, 224), Image.Resampling.BICUBIC)
            blurred = image.filter(ImageFilter.GaussianBlur(3))
            details.append((np.asarray(image, dtype=np.int16) - np.asarray(blurred)).ravel())
    if len(pixels) != len(manifest):
        raise ValueError("Identical decoded image pixels in manifest")
    corr = np.corrcoef(coarse)
    splits = manifest.split.to_numpy()
    pairs = np.argwhere(np.tril((corr > .99) & (splits[:, None] != splits[None, :])))
    records = []
    excluded = set()
    for i, j in pairs:
        r = np.corrcoef(details[i], details[j])[0, 1]
        a, b = manifest.iloc[i], manifest.iloc[j]
        if r > .5 and a.split == "test":
            excluded.add(a.filename)
        records.append(dict(split=a.split, filename=a.filename, other_split=b.split,
                            other_filename=b.filename, correlation=round(float(corr[i, j]), 6),
                            detail_correlation=round(float(r), 6), flagged=bool(r > .5)))
    table = pd.DataFrame(records, columns=["split", "filename", "other_split", "other_filename",
                                          "correlation", "detail_correlation", "flagged"])
    table.to_csv(out / "similarity.csv", index=False)
    return excluded, dict(unique_decoded=len(pixels), coarse_pairs=len(pairs),
                          flagged_pairs=int(table.flagged.sum()), flagged_test_images=len(excluded),
                          criterion="Pearson > 0.99 at 32x32 and > 0.50 on high-pass residuals at 224x224",
                          scope="Exploratory only. Physical identity cannot be inferred.")


def sensitivity(test, report, excluded, names):
    """Recompute descriptive scores without the flagged test images, with frozen predictions."""
    keep = ~test.filename.isin(excluded).to_numpy()
    y = np.array(report["y_true"])[keep]
    pred = np.array(report["y_pred"])[keep]
    labels = np.arange(len(names))
    matrix = confusion_matrix(y, pred, labels=labels)
    idx = names.index("defaut_critique")
    n = int(matrix[idx].sum())
    return dict(size=len(y), correct=int((y == pred).sum()), confusion_matrix=matrix.tolist(),
                accuracy=round(float(accuracy_score(y, pred)), 4) if len(y) else None,
                macro_f1=round(float(f1_score(y, pred, labels=labels, average="macro", zero_division=0)), 4)
                if len(y) else None, critical_support=n,
                critical_recall=round(float(matrix[idx, idx]) / n, 4) if n else None)
