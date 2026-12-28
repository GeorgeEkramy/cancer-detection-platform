"""The signed-in person's worklist."""

from typing import Annotated

from fastapi import APIRouter, Query

from ...domain.entities import Case
from ...services.fhir import report
from ..deps import Cases, OwnAccount, User, user_limit
from ..schemas import CaseIn, CasePage, CaseView, OutcomeIn

router = APIRouter(prefix="/cases", tags=["cases"], dependencies=[user_limit("limit_default")])


@router.post("", status_code=201, dependencies=[OwnAccount])
def keep(body: CaseIn, cases: Cases, user: User) -> CaseView:
    case = Case(body.task, body.title, body.answer, body.probability, user.username, body.reading)
    return CaseView.model_validate(cases.keep(case))


@router.get("")
def worklist(
    cases: Cases,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> CasePage:
    page = cases.search(offset, limit)
    return CasePage(items=[CaseView.model_validate(c) for c in page.items], total=page.total)


@router.get("/agreement")
def agreement(cases: Cases) -> dict:
    return cases.agreement()


@router.get("/{case_id}/fhir")
def as_fhir(case_id: int, cases: Cases) -> dict:
    return report(cases.get(case_id))


@router.patch("/{case_id}", dependencies=[OwnAccount])
def add_outcome(case_id: int, body: OutcomeIn, cases: Cases) -> CaseView:
    return CaseView.model_validate(cases.set_outcome(case_id, body.outcome))


@router.delete("/{case_id}", status_code=204, dependencies=[OwnAccount])
def remove(case_id: int, cases: Cases) -> None:
    cases.remove(case_id)
