import hashlib
import http.client
import io
import json
import urllib.error
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from scipy.io import savemat

from earlylight_ml import data_page, fetch, readers
from earlylight_ml.fetch import ALLOWED, HOSTS, REGISTRY, File, download, from_matlab, licence_code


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


def test_a_connection_that_drops_is_picked_up_where_it_stopped(tmp_path, monkeypatch):
    class Response(io.BytesIO):
        def __init__(self, body, status, drops=False, length=None):
            super().__init__(body)
            self.status, self.drops = status, drops
            self.headers = {} if length is None else {"Content-Length": str(length)}

        def read1(self, size=-1):  # as http.client: what has arrived, without waiting for more
            chunk = super().read1(size)
            if not chunk and self.drops:
                raise http.client.IncompleteRead(b"")
            return chunk

    asked = []

    def urlopen(request, timeout):
        asked.append(request.get_header("Range"))
        return Response(b"half", 200, drops=True) if len(asked) == 1 else Response(b"rest", 206)

    monkeypatch.setattr(fetch.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(fetch.urllib.request, "urlopen", urlopen)
    saved = download(File("data.bin", "https://example.invalid/data.bin"), tmp_path / "set")
    assert saved.read_bytes() == b"halfrest" and asked == [None, "bytes=4-"]

    asked.clear()  # a connection that only closes early, without saying anything went wrong

    def quietly(request, timeout):
        asked.append(request.get_header("Range"))
        return Response(b"half", 200, length=8) if len(asked) == 1 else Response(b"rest", 206, length=4)

    monkeypatch.setattr(fetch.urllib.request, "urlopen", quietly)
    saved = download(File("more.bin", "https://example.invalid/more.bin"), tmp_path / "set")
    assert saved.read_bytes() == b"halfrest" and asked == [None, "bytes=4-"]


def test_a_host_that_is_briefly_busy_is_asked_again(monkeypatch):
    answers = [
        urllib.error.HTTPError("https://example.invalid/x", 503, "busy", {}, None),
        http.client.RemoteDisconnected("gone"),
        io.BytesIO(b"x"),
    ]

    def urlopen(request, timeout):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(fetch.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(fetch.urllib.request, "urlopen", urlopen)
    fetch._first_byte("https://example.invalid/x")
    assert not answers
    refused = urllib.error.HTTPError("https://example.invalid/x", 404, "gone", {}, None)
    answers = [refused, io.BytesIO(b"x")]
    with pytest.raises(urllib.error.HTTPError):  # a refusal is not asked about again
        fetch._first_byte("https://example.invalid/x")
    assert len(answers) == 1


def test_a_publisher_that_does_not_answer_is_replaced_by_the_checked_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch.time, "sleep", lambda seconds: None)
    (tmp_path / "copy.csv").write_bytes(b"labels")
    sums = "sha256:" + hashlib.sha256(b"labels").hexdigest()
    gone, copy = (tmp_path / "gone.csv").as_uri(), (tmp_path / "copy.csv").as_uri()
    saved = download(File("labels.csv", gone, sums, mirror=copy), tmp_path / "set")
    assert saved.read_bytes() == b"labels"
    with pytest.raises(ValueError, match="checksum"):  # a copy that is not the publisher's file is refused
        download(File("other.csv", gone, "sha256:" + "0" * 64, mirror=copy), tmp_path / "set")


def test_a_pinned_list_gives_each_set_its_own_pictures_and_only_them(tmp_path, monkeypatch):
    table = "id,set,hospital,patient,class,diagnosis,licence\n"
    table += "A,train,New York,p1,benign,Nevus,CC-0\nB,outside,Buenos Aires,p2,melanoma,Melanoma,CC-BY\n"
    monkeypatch.setattr(fetch.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(table.encode()))
    entry = {"manifest": "https://example.invalid/list.csv", "sha256": "0", "set": "outside", "page": "x"}
    label, _, files = fetch.isic(entry)
    assert label == "CC-BY-4.0" and [f.path for f in files] == ["B.jpg", "manifest.csv"]
    folder = tmp_path / "isic-dermoscopy-outside"
    folder.mkdir()
    (folder / "manifest.csv").write_text(table, encoding="utf-8")
    for name in ("A.jpg", "B.jpg"):  # a picture of the other set left in the folder is still not read
        (folder / name).write_bytes(b"")
    with readers.Folder(folder) as archive:
        assert [(s.patient, s.label) for s in readers.dermoscopy(archive)] == [("isic:p2", "melanoma")]


def test_the_catalogue_is_written_from_the_registry():
    catalogue = Path(__file__).parents[2] / "docs" / "datasets.md"
    assert catalogue.read_text(encoding="utf-8") == data_page.page(), "run python -m earlylight_ml.data_page"


def test_a_large_picture_is_kept_small_after_it_is_checked(tmp_path):
    image = pytest.importorskip("PIL.Image")
    image.new("RGB", (400, 200)).save(tmp_path / "large.png")
    saved = download(File("cells.png", (tmp_path / "large.png").as_uri()), tmp_path / "set", shrink=100)
    with image.open(saved) as picture:
        assert picture.size == (100, 50)
    assert list((tmp_path / "set").iterdir()) == [saved]


@pytest.mark.parametrize(
    ("address", "code"),
    [
        ("https://creativecommons.org/licenses/by/4.0/", "CC-BY-4.0"),
        ("https://creativecommons.org/licenses/by-nc/4.0/", "CC BY-NC"),
    ],
)
def test_figshare_names_its_licence_without_a_version(monkeypatch, address, code):
    article = {
        "title": "A set",
        "authors": [{"full_name": "A. Author"}],
        "doi": "10.0/x",
        "license": {"name": "CC BY" if "by-nc" not in address else "CC BY-NC", "url": address},
        "files": [{"name": "set.zip", "download_url": "https://example.invalid/f", "computed_md5": "ab"}],
    }
    monkeypatch.setattr(fetch, "_json", lambda url: article)
    label, credit, files = fetch.figshare({"ref": "1"})
    assert licence_code(label) == code
    assert credit["authors"] == ["A. Author"]
    assert files == [File("set.zip", "https://example.invalid/f", "md5:ab")]


def test_scans_in_a_matlab_file_become_pictures(tmp_path):
    patient = np.zeros(1, dtype=[("id", "O"), ("images", "O")])
    patient[0] = (3, np.stack([np.full((4, 6), shade, np.uint8) for shade in (10, 200)]))
    savemat(tmp_path / "scans.mat", {"data": patient})
    from_matlab(tmp_path / "scans.mat")
    with Image.open(tmp_path / "p03-1.png") as second:
        assert second.size == (6, 4) and second.getpixel((0, 0)) == 200
    assert (tmp_path / "p03-0.png").is_file()
