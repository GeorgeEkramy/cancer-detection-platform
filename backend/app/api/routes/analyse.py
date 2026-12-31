"""A picture in, an answer out. The picture is the request body itself and is not kept."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request
from fastapi.concurrency import run_in_threadpool
from prometheus_client import Counter, Histogram
from pydantic import ValidationError

from earlylight_ml.predict import Model

from ...core.errors import InvalidInputError
from ...services.analysis import analyse
from ..deps import MACHINE, User, installed_model, user_limit
from ..schemas import Analysis, Answers

router = APIRouter(prefix="/analyse", tags=["analyse"])

# Counts only, nothing about a person or a picture. A check that starts doubting or refusing far more than it
# did is the first sign of a new scanner, camera or laboratory (docs/architecture.md, "Watching the models").
ANSWERS = Counter("earlylight_answers_total", "Answers given, by check", ["check", "answer"])
SECONDS = Histogram("earlylight_inference_seconds", "Time one check takes to read a picture", ["check"])


@router.post("/{task}", dependencies=[user_limit("limit_analyse")], openapi_extra=MACHINE)
async def analyse_picture(
    task: str,
    request: Request,
    user: User,
    model: Annotated[Model, Depends(installed_model)],
    # The patient's answers travel in a header: an address with them in it would be written to access logs.
    x_answers: Annotated[str | None, Header(max_length=300)] = None,
) -> Analysis:
    given = _answers(x_answers, model)
    body = await request.body()
    # Running the model takes the processor for a while: off the event loop, so other requests carry on.
    kind = request.headers.get("content-type", "")
    async with request.app.state.inference:  # a few at a time: more would only fight for the processor
        with SECONDS.labels(task).time():
            result = await run_in_threadpool(analyse, model, body, kind, given, request.app.state.kinds, task)
    ANSWERS.labels(task, result.get("reason") or result["answer"]).inc()
    if (
        result.get("looks_like") not in request.app.state.models
    ):  # only a check this server has can be offered
        result["looks_like"] = None
    if result["answer"] != "other_kind":
        said = {key: result[key] for key in ("answer", "probability")}
        version = model.meta.get("sha256", {}).get("model.onnx", "")[:12]
        said |= {"task": task, "model": version}
        result["receipt"] = request.app.state.tokens.sign_reading(user.id, said)
    return Analysis.model_validate(result)


def _answers(text: str | None, model: Model) -> dict | None:
    """None for a check that asks nothing."""
    spec = model.meta.get("answers")
    if not spec or not text:
        return None
    try:
        given = Answers.model_validate_json(text)
    except ValidationError:
        given = None
    if given is None or (given.region and given.region not in spec["regions"]):
        raise InvalidInputError("The answers about the patient could not be read. Check them and try again.")
    return given.model_dump(exclude_none=True)
