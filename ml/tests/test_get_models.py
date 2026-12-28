import hashlib
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
spec = importlib.util.spec_from_file_location("get_models", ROOT / "deploy" / "get_models.py")
get_models = importlib.util.module_from_spec(spec)
spec.loader.exec_module(get_models)


def manifest(source: Path, content: bytes, sha256: str | None = None) -> dict:
    (source / "breast-model.onnx").write_bytes(content)
    file = {"asset": "breast-model.onnx", "sha256": sha256 or hashlib.sha256(content).hexdigest()}
    return {"base": source.as_uri() + "/", "files": {"breast/model.onnx": file}}


def test_downloads_what_is_missing_and_leaves_what_is_right(tmp_path):
    wanted = manifest(tmp_path, b"weights")

    assert get_models.get(tmp_path / "out", wanted, "file:") == ["breast/model.onnx"]
    assert (tmp_path / "out/breast/model.onnx").read_bytes() == b"weights"
    assert get_models.get(tmp_path / "out", wanted, "file:") == []


def test_a_file_that_is_not_the_released_one_is_not_kept(tmp_path):
    wanted = manifest(tmp_path, b"tampered", sha256=hashlib.sha256(b"weights").hexdigest())

    with pytest.raises(ValueError, match="not the released file"):
        get_models.get(tmp_path / "out", wanted, "file:")
    assert list((tmp_path / "out/breast").iterdir()) == []


def test_refuses_an_unencrypted_address(tmp_path):
    with pytest.raises(ValueError, match="https"):
        get_models.get(tmp_path, {"base": "http://example.org/", "files": {}})


def test_a_later_file_comes_from_its_own_release(tmp_path):
    wanted = manifest(tmp_path, b"weights")
    later = tmp_path / "later"
    later.mkdir()
    (later / "skin-model.onnx").write_bytes(b"skin")
    wanted["files"]["skin/model.onnx"] = {
        "base": later.as_uri() + "/",
        "asset": "skin-model.onnx",
        "sha256": hashlib.sha256(b"skin").hexdigest(),
    }

    assert get_models.get(tmp_path / "out", wanted, "file:") == ["breast/model.onnx", "skin/model.onnx"]
    wanted["files"]["skin/model.onnx"]["base"] = "http://example.org/"
    with pytest.raises(ValueError, match="https"):
        get_models.get(tmp_path / "fresh", wanted | {"base": "https://example.org/"})
