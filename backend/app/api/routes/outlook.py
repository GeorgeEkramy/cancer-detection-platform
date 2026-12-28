"""Survival seen in patients like this one: a few answers in, curves out. Nothing is kept."""

from fastapi import APIRouter, Request

from earlylight_ml.outlook import TYPES, estimate

from ...core.errors import InvalidInputError, UnavailableError
from ..deps import MACHINE, ip_limit, user_limit
from ..schemas import OutlookIn, Outlooks

router = APIRouter(prefix="/outlook", tags=["outlook"])
ENDPOINTS = ("OS", "PFI")  # alive; no progression of the cancer (a death from something else does not count)


def installed(request: Request) -> dict:
    if not request.app.state.outlook:
        raise UnavailableError("Survival estimates are not installed on this server.")
    return request.app.state.outlook


@router.get("", dependencies=[ip_limit("limit_default")])
def about(request: Request) -> dict:
    """The cancers covered and how well the model did: public, like the other models' results."""
    fitted = installed(request)
    known = sorted({kind for model in fitted["models"].values() for kind in model["cancers"]})
    return {
        "types": {kind: TYPES.get(kind, kind) for kind in known},
        "trained": fitted["trained"],
        "results": fitted["results"],
    }


@router.post("", dependencies=[user_limit("limit_analyse")], openapi_extra=MACHINE)
def outlook(request: Request, patient: OutlookIn) -> Outlooks:
    fitted = installed(request)
    given = patient.model_dump(exclude_none=True)
    found = {
        name: estimate(fitted["models"][name], given)
        for name in ENDPOINTS
        if patient.type in fitted["models"][name]["cancers"]
    }
    if not found:
        raise InvalidInputError("There are no records of this cancer to estimate from.")
    return Outlooks.model_validate(found)
