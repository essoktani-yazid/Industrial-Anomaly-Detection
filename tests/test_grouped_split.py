import hashlib

import numpy as np
import pandas as pd
from PIL import Image

from scripts.grouped_split import group_views, select_partitions


def test_decoded_duplicates_share_group(tmp_path):
    arr = np.random.default_rng(0).integers(0, 256, (60, 80), dtype=np.uint8)
    rows = []
    for i, fmt in enumerate(["PNG", "BMP"]):
        path = tmp_path / f"{i}.{fmt.lower()}"
        Image.fromarray(arr).save(path, format=fmt)
        rows.append(dict(filepath=str(path), filename=path.name,
                         md5=hashlib.md5(path.read_bytes()).hexdigest()))
    grouped, edges, stats = group_views(pd.DataFrame(rows))
    assert grouped.group_id.nunique() == 1
    assert "identical_decoded" in edges.reason.tolist()
    assert stats["unique_decoded"] == 1


def test_reproducible_group_disjoint_stratification():
    rows = [dict(group_id=f"{category}-{i // 2}", raw_category=category, md5=f"{category}-{i}")
            for category in "abcdef" for i in range(42)]
    df = pd.DataFrame(rows)
    a, b = select_partitions(df, 42), select_partitions(df, 42)
    assert a.split.tolist() == b.split.tolist()
    assert a.groupby("group_id").split.nunique().max() == 1
    assert set(a.split) == {"train", "val", "test"}
    assert (a.groupby("split").raw_category.nunique() == 6).all()
