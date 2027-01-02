"""Hospital studies from a DICOMweb archive: QIDO-RS searches and a WADO-RS rendered picture.

Only the configured archive is ever contacted, at addresses built here from validated study, series
and instance numbers. Redirects are refused, answers are size-limited, and nothing is stored or
logged: a study list is shown, and one picture passes through memory to the browser.
"""

from __future__ import annotations

import base64
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from ..core.config import Settings

MAX_JSON_BYTES = 1_000_000
MAX_IMAGE_BYTES = 10_000_000
TIMEOUT_SECONDS = 15.0
SEARCH_LIMIT = 20
TERM_LIMIT = 100
TEXT_LIMIT = 120
UID_PATTERN = re.compile(r"^(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*))*$")
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8"

# Study, series and instance numbers are DICOM unique identifiers: digits and dots only.
_STUDY_UID = "0020000D"
_PATIENT_NAME = "00100010"
_PATIENT_ID = "00100020"
_STUDY_DATE = "00080020"
_STUDY_DESCRIPTION = "00081030"
_MODALITIES_IN_STUDY = "00080061"
_MODALITY = "00080060"
_SERIES_COUNT = "00201206"
_STUDY_INSTANCES = "00201208"
_SERIES_UID = "0020000E"
_SERIES_DESCRIPTION = "0008103E"
_SERIES_NUMBER = "00200011"
_SERIES_INSTANCES = "00201209"
_INSTANCE_UID = "00080018"
_INSTANCE_NUMBER = "00200013"


class DicomWebError(Exception):
    """What went wrong, in a short word the API layer turns into a sentence."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Answer:
    status: int
    content_type: str
    body: bytes


Transport = Callable[[str, dict[str, str]], Answer]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect could send credentials or a request to an address nobody configured."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http_get(url: str, headers: dict[str, str], timeout: float = TIMEOUT_SECONDS) -> Answer:
    """Read one answer from the archive. Never logs the address or the body, and never follows a redirect."""
    if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
        raise DicomWebError("unreachable")
    request = urllib.request.Request(  # noqa: S310  # nosec B310 (scheme checked above)
        url, headers=headers, method="GET"
    )
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(request, timeout=timeout) as answer:  # nosec B310 (scheme checked above)
            declared = answer.headers.get("Content-Length", "")
            if declared.isdigit() and int(declared) > MAX_IMAGE_BYTES:
                raise DicomWebError("too_large")
            body = answer.read(MAX_IMAGE_BYTES + 1)
            return Answer(answer.status, answer.headers.get("Content-Type", ""), body)
    except DicomWebError:
        raise
    except urllib.error.HTTPError as error:
        error.close()
        if error.code == 404:
            raise DicomWebError("not_found") from None
        if error.code in (401, 403):
            raise DicomWebError("refused") from None
        raise DicomWebError("unreachable") from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        raise DicomWebError("unreachable") from None


def _clean(value: str, limit: int = TEXT_LIMIT) -> str:
    return re.sub(r"[\x00-\x1f\x7f]", "", value).strip()[:limit]


def _tag_values(dataset: dict[str, Any], tag: str) -> list[Any]:
    item = dataset.get(tag)
    if not isinstance(item, dict):
        return []
    values = item.get("Value")
    return values if isinstance(values, list) else []


def _tag_text(dataset: dict[str, Any], tag: str, limit: int = TEXT_LIMIT) -> str:
    for value in _tag_values(dataset, tag):
        if isinstance(value, dict):
            text: Any = value.get("Alphabetic") or value.get("Ideographic") or value.get("Phonetic") or ""
        else:
            text = value
        if isinstance(text, (int, float)) and not isinstance(text, bool):
            text = str(text)
        if isinstance(text, str) and text.strip():
            return _clean(text, limit)
    return ""


def _tag_int(dataset: dict[str, Any], tag: str) -> int | None:
    text = _tag_text(dataset, tag, 20)
    if not text:
        return None
    try:
        number = int(text)
    except ValueError:
        return None
    return number if number >= 0 else None


def _modalities(dataset: dict[str, Any]) -> list[str]:
    values = _tag_values(dataset, _MODALITIES_IN_STUDY) or _tag_values(dataset, _MODALITY)
    names: list[str] = []
    for value in values:
        if isinstance(value, str):
            names.extend(
                part.strip() for part in value.split("\\") if part.strip() and len(part.strip()) <= 16
            )
    return names[:8]


def _valid_uid(value: str) -> bool:
    return bool(UID_PATTERN.fullmatch(value)) and len(value) <= 64


def _uid(value: str) -> str:
    text = value.strip()
    if not _valid_uid(text):
        raise DicomWebError("bad_uid")
    return text


def _term(value: str, limit: int = TERM_LIMIT) -> str:
    text = value.strip()
    if not text or len(text) > limit or any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        raise DicomWebError("query")
    return text


def _search_date(value: str) -> str:
    """A single day or a range, as the archive writes it: YYYYMMDD or YYYYMMDD-YYYYMMDD."""
    text = value.strip()
    if not text:
        return ""
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        text = text.replace("-", "")
    elif re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        text = text[:10].replace("-", "") + "-" + text[11:].replace("-", "")
    if not re.fullmatch(r"[0-9]{8}(-[0-9]{8})?", text):
        raise DicomWebError("query")
    try:
        for part in text.split("-"):
            datetime.strptime(part, "%Y%m%d")
    except ValueError:
        raise DicomWebError("query") from None
    return text


def _first_image_part(body: bytes, content_type: str) -> bytes:
    match = re.search(r'boundary=(?:"([^"]+)"|([^;\s]+))', content_type, re.I)
    raw = (match.group(1) or match.group(2)) if match else ""
    if not raw:
        raise DicomWebError("bad_answer")
    boundary = b"--" + raw.encode("latin-1")
    parts = body.split(boundary)
    if len(parts) < 2:
        raise DicomWebError("bad_answer")
    for part in parts[1:]:
        if part.startswith(b"--"):
            break
        part = part.removeprefix(b"\r\n").removeprefix(b"\n")
        head, separator, data = part.partition(b"\r\n\r\n")
        if not separator:
            head, separator, data = part.partition(b"\n\n")
        if not separator:
            continue
        if data.endswith(b"\r\n"):
            data = data[:-2]
        elif data.endswith(b"\n"):
            data = data[:-1]
        declared = ""
        for line in head.split(b"\n"):
            name, _, value = line.partition(b":")
            if name.strip().lower() == b"content-type":
                declared = value.decode("latin-1").split(";", 1)[0].strip().lower()
        if declared in ("image/png", "image/jpeg") or data.startswith((PNG_MAGIC, JPEG_MAGIC)):
            return data
    raise DicomWebError("bad_answer")


class DicomWebClient:
    """The configured hospital archive."""

    def __init__(self, settings: Settings):
        self._base = settings.dicomweb_url.rstrip("/")
        self._headers: dict[str, str] = {}
        token = settings.dicomweb_token.get_secret_value()
        if token:
            self._headers["Authorization"] = f"Bearer {token}"
        elif settings.dicomweb_username:
            pair = f"{settings.dicomweb_username}:{settings.dicomweb_password.get_secret_value()}"
            self._headers["Authorization"] = "Basic " + base64.b64encode(pair.encode("utf-8")).decode("ascii")
        self._transport: Transport | None = None  # replaced in tests

    def _call(self, url: str, accept: str) -> Answer:
        if not url.startswith(self._base + "/"):
            raise DicomWebError("unreachable")
        headers = {**self._headers, "Accept": accept}
        call = self._transport or http_get
        try:
            answer = call(url, headers)
        except DicomWebError:
            raise
        except Exception:
            raise DicomWebError("unreachable") from None
        if not isinstance(answer, Answer):
            raise DicomWebError("bad_answer")
        return answer

    @staticmethod
    def _status(answer: Answer) -> None:
        if answer.status == 200:
            return
        if answer.status == 404:
            raise DicomWebError("not_found")
        if answer.status in (401, 403):
            raise DicomWebError("refused")
        if answer.status >= 500 or answer.status == 429:
            raise DicomWebError("unreachable")
        raise DicomWebError("bad_answer")

    def _json(self, path: str, params: dict[str, str] | None = None) -> list[dict[str, Any]]:
        url = f"{self._base}{path}"
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        answer = self._call(url, "application/dicom+json")
        if answer.status == 204:
            return []
        self._status(answer)
        if len(answer.body) > MAX_JSON_BYTES:
            raise DicomWebError("bad_answer")
        try:
            parsed = json.loads(answer.body)
        except (ValueError, UnicodeDecodeError):
            raise DicomWebError("bad_answer") from None
        if not isinstance(parsed, list) or any(not isinstance(item, dict) for item in parsed):
            raise DicomWebError("bad_answer")
        return parsed

    def search_studies(
        self, *, name: str = "", patient_id: str = "", accession: str = "", date: str = ""
    ) -> list[dict[str, Any]]:
        fields: dict[str, str] = {}
        for key, value in (("PatientName", name), ("PatientID", patient_id), ("AccessionNumber", accession)):
            if value.strip():
                fields[key] = _term(value)
        when = _search_date(date)
        if when:
            fields["StudyDate"] = when
        if not fields:
            raise DicomWebError("query")
        fields["limit"] = str(SEARCH_LIMIT)
        studies: list[dict[str, Any]] = []
        for row in self._json("/studies", fields):
            study = _tag_text(row, _STUDY_UID, 64)
            if not _valid_uid(study):
                continue
            studies.append(
                {
                    "study": study,
                    "patient_name": _tag_text(row, _PATIENT_NAME),
                    "patient_id": _tag_text(row, _PATIENT_ID, 64),
                    "study_date": _tag_text(row, _STUDY_DATE, 32),
                    "description": _tag_text(row, _STUDY_DESCRIPTION),
                    "modalities": _modalities(row),
                    "series_count": _tag_int(row, _SERIES_COUNT),
                    "instances_count": _tag_int(row, _STUDY_INSTANCES),
                }
            )
        return studies

    def list_series(self, study: str) -> list[dict[str, Any]]:
        study_uid = _uid(study)
        series: list[dict[str, Any]] = []
        for row in self._json(f"/studies/{study_uid}/series"):
            series_uid = _tag_text(row, _SERIES_UID, 64)
            if not _valid_uid(series_uid):
                continue
            series.append(
                {
                    "series": series_uid,
                    "description": _tag_text(row, _SERIES_DESCRIPTION),
                    "modality": _tag_text(row, _MODALITY, 16),
                    "number": _tag_int(row, _SERIES_NUMBER),
                    "instances_count": _tag_int(row, _SERIES_INSTANCES),
                }
            )
        series.sort(key=lambda item: (item["number"] is None, item["number"] or 0, item["series"]))
        return series

    def list_instances(self, study: str, series: str) -> list[dict[str, Any]]:
        study_uid, series_uid = _uid(study), _uid(series)
        instances: list[dict[str, Any]] = []
        for row in self._json(f"/studies/{study_uid}/series/{series_uid}/instances"):
            instance_uid = _tag_text(row, _INSTANCE_UID, 64)
            if not _valid_uid(instance_uid):
                continue
            instances.append({"instance": instance_uid, "number": _tag_int(row, _INSTANCE_NUMBER)})
        instances.sort(key=lambda item: (item["number"] is None, item["number"] or 0, item["instance"]))
        return instances

    def image(self, study: str, series: str, instance: str) -> tuple[str, bytes]:
        """One rendered instance as PNG or JPEG, sniffed from its first bytes."""
        study_uid, series_uid, instance_uid = _uid(study), _uid(series), _uid(instance)
        url = f"{self._base}/studies/{study_uid}/series/{series_uid}/instances/{instance_uid}/rendered"
        answer = self._call(url, "image/png, image/jpeg;q=0.9")
        if answer.status == 204:
            raise DicomWebError("not_found")
        self._status(answer)
        if len(answer.body) > MAX_IMAGE_BYTES:
            raise DicomWebError("too_large")
        kind = answer.content_type.split(";", 1)[0].strip().lower()
        data = (
            _first_image_part(answer.body, answer.content_type)
            if kind == "multipart/related"
            else answer.body
        )
        if not data:
            raise DicomWebError("bad_answer")
        if data.startswith(PNG_MAGIC):
            return "image/png", data
        if data.startswith(JPEG_MAGIC):
            return "image/jpeg", data
        raise DicomWebError("bad_answer")
