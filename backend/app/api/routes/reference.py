"""What anyone may read: the cancers known about, and how well each installed model did."""

from dataclasses import asdict

from fastapi import APIRouter, Request

from earlylight_ml.catalogue import catalogue

from ..deps import ip_limit

router = APIRouter(tags=["reference"], dependencies=[ip_limit("limit_default")])
HIDDEN = {"sha256", "bytes"}  # about the files, not about the results


@router.get("/cancers")
def cancers() -> list[dict]:
    return [asdict(cancer) for cancer in catalogue()]


@router.get("/models")
def models(request: Request) -> dict:
    return {
        task: {key: value for key, value in model.meta.items() if key not in HIDDEN}
        for task, model in request.app.state.models.items()
    }
