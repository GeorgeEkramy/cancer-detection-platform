"""Hospital studies over DICOMweb: search the configured archive, then bring one rendered picture in.

Search terms and study numbers travel in request bodies, never in addresses, so they do not reach the
logs of proxies or servers. Nothing is stored: one picture is passed on in memory.
"""

from fastapi import APIRouter, Request, Response

from ...core.errors import (
    AppError,
    InvalidInputError,
    NotFoundError,
    UnavailableError,
)
from ...domain.entities import AuditEvent
from ...services.dicomweb import DicomWebError
from ..deps import Archive, DbSession, User, audit_log, client_ip, user_limit
from ..schemas import ArchiveImageRef, ArchiveSearch, ArchiveSeriesRef, ArchiveStudyRef

router = APIRouter(prefix="/dicomweb", tags=["dicomweb"], dependencies=[user_limit("limit_dicomweb")])


def _failure(error: DicomWebError) -> AppError:
    """A short, fixed sentence for each kind of archive failure: never the archive's own words."""
    reason = error.reason
    if reason == "query":
        return InvalidInputError("Search by a patient name, patient ID, accession number or date.")
    if reason in ("not_found", "bad_uid"):
        return NotFoundError("That study or image was not found in the hospital archive.")
    if reason == "too_large":
        failure = AppError("The scan from the hospital archive is too large to open here.")
        failure.status = 413
        return failure
    if reason == "refused":
        return UnavailableError(
            "The hospital archive refused the request. Check its address and sign-in settings."
        )
    if reason == "bad_answer":
        return UnavailableError("The hospital archive sent an answer that could not be read.")
    return UnavailableError("The hospital archive could not be reached. Please try again.")


@router.post("/studies")
def archive_studies(
    request: Request,
    session: DbSession,
    user: User,
    archive: Archive,
    body: ArchiveSearch,
) -> list[dict]:
    """Find studies in the hospital archive by patient name, patient ID, accession number or date."""
    try:
        studies = archive.search_studies(
            name=body.name, patient_id=body.patient_id, accession=body.accession, date=body.date
        )
    except DicomWebError as error:
        raise _failure(error) from None
    audit_log(request, session).record(
        AuditEvent(actor=user.username, action="dicomweb_search", ip=client_ip(request))
    )
    return studies


@router.post("/series")
def archive_series(
    archive: Archive,
    body: ArchiveStudyRef,
) -> list[dict]:
    """The series of one study, with their descriptions and modalities."""
    try:
        return archive.list_series(body.study)
    except DicomWebError as error:
        raise _failure(error) from None


@router.post("/instances")
def archive_instances(
    archive: Archive,
    body: ArchiveSeriesRef,
) -> list[dict]:
    """The images (instances) of one series, in slice order."""
    try:
        return archive.list_instances(body.study, body.series)
    except DicomWebError as error:
        raise _failure(error) from None


@router.post("/image")
def archive_image(
    request: Request,
    session: DbSession,
    user: User,
    archive: Archive,
    body: ArchiveImageRef,
) -> Response:
    """One rendered image from the archive, as PNG or JPEG. It is passed on in memory and not kept."""
    try:
        media_type, picture = archive.image(body.study, body.series, body.instance)
    except DicomWebError as error:
        raise _failure(error) from None
    # Who brought a hospital picture in is recorded; which patient it was is not.
    audit_log(request, session).record(
        AuditEvent(actor=user.username, action="dicomweb_import", ip=client_ip(request))
    )
    return Response(content=picture, media_type=media_type)
