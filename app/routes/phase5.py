"""Phase 5 contract routes: corrections, filing and timeline."""

from json import JSONDecodeError
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.db import get_db
from app.deadline_calendar import SHARED_CALENDAR
from app.routes.decisions import request_errors
from app.schemas import (
    CorrectionCreate,
    DecisionCreated,
    FilingCreate,
    FilingCreated,
    IncidentTimeline,
)
from app.services.phase5 import Phase5Repository, Phase5Service
from app.services.phase5_store import SQLAlchemyPhase5Repository

router = APIRouter(tags=["phase5"])


def get_phase5_repository(session: Annotated[Session, Depends(get_db)]) -> Phase5Repository:
    """PostgreSQL Phase 5 storage on the request's shared session."""
    return SQLAlchemyPhase5Repository(session)


def get_phase5_service(
    repository: Annotated[Phase5Repository, Depends(get_phase5_repository)],
) -> Phase5Service:
    return Phase5Service(repository, SHARED_CALENDAR)


Service = Annotated[Phase5Service, Depends(get_phase5_service)]
IncidentId = Annotated[str, Path(alias="incidentId")]
ERRORS: dict[int | str, dict[str, Any]] = {
    400: {"description": "Invalid request"},
    401: {"description": "Unauthorized"},
    404: {"description": "Unknown incident"},
    409: {"description": "State conflict"},
    503: {"description": "Phase 5 persistence unavailable"},
}

correction_schema = CorrectionCreate.model_json_schema(by_alias=True)
correction_definitions = correction_schema.pop("$defs", {})
correction_schema["properties"]["decision"] = correction_definitions["MaterialityDecision"]
filing_schema = FilingCreate.model_json_schema(by_alias=True)


async def parse_body[BodyModel: BaseModel](request: Request, model: type[BodyModel]) -> BodyModel:
    try:
        body = await request.json()
    except (JSONDecodeError, UnicodeDecodeError) as exc:
        raise RequestValidationError(
            [{"type": "json_invalid", "loc": ("body",), "msg": "Invalid JSON"}]
        ) from exc
    try:
        return model.model_validate(body)
    except ValidationError as exc:
        raise request_errors(exc, "body") from exc


@router.post(
    "/incidents/{incidentId}/corrections",
    status_code=201,
    response_model=DecisionCreated,
    responses=ERRORS,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": correction_schema}},
        }
    },
)
async def correct_decision(
    incident_id: IncidentId, request: Request, service: Service
) -> DecisionCreated:
    await run_in_threadpool(service.get_incident, incident_id)
    data = await parse_body(request, CorrectionCreate)
    return await run_in_threadpool(service.correct_decision, incident_id, data)


@router.post(
    "/incidents/{incidentId}/filing",
    description=(
        "filedAt must be at or after the current material determination and not in the future."
    ),
    status_code=201,
    response_model=FilingCreated,
    responses=ERRORS,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": filing_schema}},
        }
    },
)
async def record_filing(
    incident_id: IncidentId, request: Request, service: Service
) -> FilingCreated:
    await run_in_threadpool(service.get_incident, incident_id)
    data = await parse_body(request, FilingCreate)
    return await run_in_threadpool(service.record_filing, incident_id, data)


@router.get("/incidents/{incidentId}/timeline", response_model=IncidentTimeline, responses=ERRORS)
def timeline(incident_id: IncidentId, service: Service) -> IncidentTimeline:
    return service.timeline(incident_id)
