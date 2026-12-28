import io
import zipfile

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from earlylight_ml.fetch import sample_rows
from earlylight_ml.prepare import named_split
from earlylight_ml.readers import Folder, camelyon17


def test_every_nth_block_of_rows_becomes_pictures_and_a_table_the_reader_takes(tmp_path):
    rows = [
        {
            "image": {"bytes": f"picture {i}".encode(), "path": None},
            "label": i % 2,
            "center": 3,
            "patient": 7,
            "slide": 4,
            "image_id": i,
        }
        for i in range(12)
    ]
    source = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(rows), source, row_group_size=2)
    sample_rows(source, tmp_path / "train-0.zip", every=3)  # blocks 0 and 3: rows 0, 1, 6, 7

    with zipfile.ZipFile(tmp_path / "train-0.zip") as made:
        assert made.read("train-0/6.png") == b"picture 6"
    with Folder(tmp_path) as archive:
        found = list(camelyon17(archive))
    assert [s.image for s in found] == [f"train-0/{i}.png" for i in (0, 1, 6, 7)]
    assert [s.label for s in found] == ["no_tumor", "tumor", "no_tumor", "tumor"]
    assert found[0].patient == "camelyon17:3-7" and found[0].extra == {"hospital": "3", "slide": "4"}


def test_a_named_split_puts_each_patient_on_one_side():
    patients, outside = ["a", "b", "b", "c", "d"], np.array([False, False, False, False, True])
    assert named_split(patients, outside, {"val": ["b"], "test": ["c"]}) == [
        "train",
        "val",
        "val",
        "test",
        "outside",
    ]
    with pytest.raises(ValueError, match="does not hold"):
        named_split(patients, outside, {"val": ["z"]})
