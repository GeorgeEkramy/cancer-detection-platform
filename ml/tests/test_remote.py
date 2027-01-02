import io
import urllib.error
import zipfile

import pytest

from earlylight_ml import remote


def zipped(**members) -> bytes:
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        for name, body in members.items():
            archive.writestr(name, body, zipfile.ZIP_DEFLATED)
    return packed.getvalue()


@pytest.fixture
def served(monkeypatch):
    """Archives "on a web server": span() answers from memory."""
    blobs = {}

    def span(url, start, end, tries=12):
        return blobs[url][start : end + 1], len(blobs[url])

    monkeypatch.setattr(remote, "span", span)
    return blobs


def test_members_of_a_zip_on_a_server_are_read_one_at_a_time(served, monkeypatch):
    body = bytes(range(256)) * 400
    served["u"] = zipped(a=body, b=b"small")
    monkeypatch.setattr(remote, "PIECE", 1000)  # many pieces
    archive = remote.RangeZip("u")
    assert set(archive.members) == {"a", "b"}
    assert archive.read("a") == body and archive.read("b") == b"small"
    served["u"] = served["u"].replace(b"a", b"A", 1)  # the header of "a", which is not checked
    archive.members["a"].CRC ^= 1
    with pytest.raises(ValueError, match="damaged"):
        archive.read("a")


def test_a_zip_kept_unpacked_inside_another_is_read_in_parts(served):
    inner = zipped(scan=b"pixels" * 300)
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        archive.writestr("inner.zip", inner, zipfile.ZIP_STORED)
        archive.writestr("packed.zip", inner, zipfile.ZIP_DEFLATED)
    served["u"] = packed.getvalue()
    outer = remote.RangeZip("u")
    assert outer.inside("inner.zip").read("scan") == b"pixels" * 300
    with pytest.raises(ValueError, match="cannot be read in parts"):
        outer.inside("packed.zip")


def test_a_stream_is_taken_up_where_the_connection_broke(monkeypatch):
    body, asked = b"0123456789" * 10, []

    class Response(io.BytesIO):
        def __init__(self, start):
            super().__init__(body[start : start + 35])  # closes early every time
            self.status = 206 if start else 200
            self.headers = {"Content-Length": str(len(body) - start)}

    def opened(url, headers, timeout=300):
        start = int(headers.get("Range", "bytes=0-")[6:-1])
        asked.append(start)
        return Response(start)

    monkeypatch.setattr(remote, "_open", opened)
    monkeypatch.setattr(remote.time, "sleep", lambda _: None)
    assert io.BufferedReader(remote.ResumingStream("u"), 16).read() == body
    assert asked[0] == 0 and asked == sorted(asked) and len(asked) > 2


def test_a_part_refused_with_403_is_asked_for_again(monkeypatch):
    body, refused = b"0123456789", [True]

    class Response(io.BytesIO):
        status = 206
        headers = {"Content-Range": f"bytes 2-5/{len(body)}"}

    def opened(url, headers, timeout=300):
        if refused[0]:
            refused[0] = False
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
        return Response(body[2:6])

    monkeypatch.setattr(remote, "_open", opened)
    monkeypatch.setattr(remote.time, "sleep", lambda _: None)
    assert remote.span("u", 2, 5) == (body[2:6], len(body))


def test_a_missing_part_is_not_asked_for_again(monkeypatch):
    asked = []

    def opened(url, headers, timeout=300):
        asked.append(1)
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

    monkeypatch.setattr(remote, "_open", opened)
    monkeypatch.setattr(remote.time, "sleep", lambda _: None)
    with pytest.raises(urllib.error.HTTPError):
        remote.span("u", 0, 10)
    assert len(asked) == 1


def test_a_connection_that_crawls_is_given_up(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(remote.time, "monotonic", lambda: clock[0])
    pace = remote.Pace()
    clock[0] = 50
    pace.add(1)  # not yet long enough to judge
    clock[0] = 61
    with pytest.raises(TimeoutError):
        pace.add(1)
    pace = remote.Pace()
    for _ in range(5):  # steady at the floor or above: kept
        clock[0] += 61
        pace.add(61 * remote.SLOWEST)
