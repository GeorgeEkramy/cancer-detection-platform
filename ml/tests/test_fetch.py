import json

import pytest

from earlylight_ml.fetch import ALLOWED, HOSTS, REGISTRY, File, download, licence_code


@pytest.mark.parametrize(
    ("label", "code"),
    [
        ("cc-by-4.0", "CC-BY-4.0"),
        ("CC BY 4.0", "CC-BY-4.0"),
        ("Attribution 4.0 International (CC BY 4.0)", "CC-BY-4.0"),
        ("CC0: Public Domain", "CC0-1.0"),
    ],
)
def test_the_same_licence_is_spelled_one_way(label, code):
    assert licence_code(label) == code


@pytest.mark.parametrize(
    "label", ["CC BY-NC 4.0", "cc-by-nc-sa-4.0", "CC BY-SA 4.0", "Other (specified in description)"]
)
def test_a_licence_with_conditions_is_not_accepted(label):
    assert licence_code(label) not in ALLOWED


def test_every_registered_dataset_may_be_used():
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    assert len({e["id"] for e in registry}) == len(registry)
    for entry in registry:
        assert entry["licence"] in ALLOWED, entry["id"]
        assert entry["source"] in HOSTS, entry["id"]


def test_a_file_name_cannot_leave_its_folder(tmp_path):
    with pytest.raises(ValueError, match="leaves the dataset folder"):
        download(File("../outside.txt", "https://example.invalid/x"), tmp_path / "set")


def test_a_file_that_does_not_match_its_checksum_is_thrown_away(tmp_path):
    (tmp_path / "source.bin").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="checksum"):
        download(File("data.bin", (tmp_path / "source.bin").as_uri(), "sha256:" + "0" * 64), tmp_path / "set")
    assert not list((tmp_path / "set").iterdir())
