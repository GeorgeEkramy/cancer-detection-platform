"""Parts of a large archive on a web server, without downloading all of it.

`RangeZip` reads single members of a zip with range requests; `ResumingStream` reads a file from start to end
and takes it up again where a broken connection left it, for archives that can only be read in order.
"""

from __future__ import annotations

import http.client
import io
import struct
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

BROKEN = (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError)
AGENT = {"User-Agent": "earlylight-fetch"}
PIECE = 8 << 20  # bytes asked for at once
TOGETHER = 16  # pieces of one large member asked for at a time: hosts slow each connection, not the sum
# A connection slower than this for this long is dropped and taken up again: a new one is usually quick. The
# figures allow several connections to share a slow link.
SLOWEST, PATIENCE = 20_000, 60  # bytes a second, seconds


def _open(url: str, headers: dict, timeout: int = 300):
    request = urllib.request.Request(url, headers=AGENT | headers)  # noqa: S310 - registry hosts
    return urllib.request.urlopen(request, timeout=timeout)  # noqa: S310  # nosec B310


class Pace:
    """Raises TimeoutError, which the callers retry, once a connection has crawled for PATIENCE seconds."""

    def __init__(self) -> None:
        self.since, self.got = time.monotonic(), 0

    def add(self, count: int) -> None:
        self.got += count
        if (spent := time.monotonic() - self.since) > PATIENCE:
            if self.got < SLOWEST * spent:
                raise TimeoutError("the connection slowed to a crawl")
            self.since, self.got = time.monotonic(), 0


def steadily(response) -> Iterator[bytes]:
    """A response's body as it arrives, unless it arrives too slowly."""
    pace = Pace()
    while chunk := response.read1(1 << 16):  # read1: what has arrived, without waiting for more
        yield chunk
        pace.add(len(chunk))


def span(url: str, start: int, end: int, tries: int = 12) -> tuple[bytes, int]:
    """Bytes `start` to `end` (both included) of the file at `url`, and the file's whole size."""
    for attempt in range(1, tries + 1):
        try:
            with _open(url, {"Range": f"bytes={start}-{end}"}) as response:
                if response.status != 206:
                    raise OSError(f"the host sends the whole file, not a part: {url}")
                size = int(response.headers["Content-Range"].rsplit("/", 1)[1])
                body = b"".join(steadily(response))
            if len(body) == min(end, size - 1) - start + 1:
                return body, size
        except urllib.error.HTTPError as error:
            # 403 as well: a signed address that ran out, or a host asking to slow down for a moment
            retry = error.code >= 500 or error.code in (403, 408, 429)
            if not retry or attempt == tries:
                raise
        except BROKEN:
            if attempt == tries:
                raise
        time.sleep(min(60, 3 * attempt))
    raise OSError(f"part never arrived whole: {url}")


class _Reader(io.RawIOBase):
    """A file object over range requests, a megabyte at a time: enough for zipfile to read a directory.

    `start` and `size` make one part of the file at `url` a file of its own."""

    def __init__(self, url: str, start: int = 0, size: int | None = None):
        self.url, self.start, self.pos, self.at, self.block = url, start, 0, 0, b""
        self.size = span(url, 0, 0)[1] if size is None else size

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = 0) -> int:
        self.pos = offset + (0 if whence == 0 else self.pos if whence == 1 else self.size)
        return self.pos

    def read(self, n: int = -1) -> bytes:
        n = self.size - self.pos if n < 0 else min(n, self.size - self.pos)
        if n <= 0:
            return b""
        if not (self.at <= self.pos and self.pos + n <= self.at + len(self.block)):
            self.at = self.pos
            end = min(self.size, self.pos + max(n, 1 << 20)) - 1
            self.block = span(self.url, self.start + self.pos, self.start + end)[0]
        out = self.block[self.pos - self.at : self.pos - self.at + n]
        self.pos += n
        return out


class RangeZip:
    """The members of a zip on a web server, each fetched by itself and checked against its CRC."""

    def __init__(self, url: str):
        self.url = url
        self.members = {i.filename: i for i in zipfile.ZipFile(_Reader(url)).infolist() if not i.is_dir()}

    def _start(self, info: zipfile.ZipInfo) -> int:
        """Where a member's bytes begin."""
        # the local header's name and extra field may differ in length from the directory's: ask for some more
        head = span(self.url, info.header_offset, info.header_offset + 29)[0]
        name_length, extra_length = struct.unpack_from("<HH", head, 26)
        return info.header_offset + 30 + name_length + extra_length

    def inside(self, name: str) -> zipfile.ZipFile:
        """A zip kept unpacked inside this one, its members read in parts the same way."""
        info = self.members[name]
        if info.compress_type != zipfile.ZIP_STORED:
            raise ValueError(f"{name} is compressed inside the archive: it cannot be read in parts")
        return zipfile.ZipFile(_Reader(self.url, self._start(info), info.compress_size))

    def read(self, name: str) -> bytes:
        info = self.members[name]
        begin = self._start(info)
        # a large member in pieces: a broken connection then costs one piece, not the whole of it
        end = begin + info.compress_size
        with ThreadPoolExecutor(TOGETHER) as threads:
            pieces = threads.map(
                lambda at: span(self.url, at, min(at + PIECE, end) - 1)[0], range(begin, end, PIECE)
            )
            data = b"".join(pieces)
        if info.compress_type == zipfile.ZIP_DEFLATED:
            data = zlib.decompress(data, -15)
        elif info.compress_type != zipfile.ZIP_STORED:
            raise ValueError(f"unexpected compression in {name}")
        if zlib.crc32(data) != info.CRC:
            raise ValueError(f"{name} arrived damaged")
        return data


class ResumingStream(io.RawIOBase):
    """A file read from start to end, taken up where it was whenever the connection breaks."""

    def __init__(self, url: str, tries: int = 40):
        self.url, self.pos, self.tries, self.response, self.size = url, 0, tries, None, 0

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:
        for attempt in range(1, self.tries + 1):
            try:
                if self.response is None:
                    headers = {"Range": f"bytes={self.pos}-"} if self.pos else {}
                    self.response = _open(self.url, headers, timeout=120)
                    if self.pos and self.response.status != 206:
                        raise OSError(f"the host cannot take up a download: {self.url}")
                    self.size = self.size or self.pos + int(self.response.headers.get("Content-Length") or 0)
                    self.pace = Pace()
                got = self.response.read1(len(buffer))
                self.pace.add(len(got))
                if not got and self.pos < self.size:  # the connection closed early
                    raise ConnectionError("closed early")
                buffer[: len(got)] = got
                self.pos += len(got)
                return len(got)
            except BROKEN:
                self.response = None
                if attempt == self.tries:
                    raise
                time.sleep(min(60, 3 * attempt))
        raise OSError(f"gave up: {self.url}")
