"""Read-only Observatory routes."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas.runs import CaseResponse, HealthResponse, RunListResponse, RunRecord
from app.services.runs import fetch_case, fetch_run, fetch_summaries

router = APIRouter(prefix="/api")


def _root(request: Request):
    return request.app.state.store_root


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service="agenteval-observatory")


@router.get("/runs", response_model=RunListResponse)
def runs(request: Request) -> RunListResponse:
    return RunListResponse(runs=fetch_summaries(_root(request)))


@router.get("/runs/{run_id}", response_model=RunRecord)
def run_detail(run_id: str, request: Request) -> dict:
    return fetch_run(_root(request), run_id)


@router.get("/runs/{run_id}/cases/{ordinal}", response_model=CaseResponse)
def run_case(run_id: str, ordinal: int, request: Request) -> dict:
    return fetch_case(_root(request), run_id, ordinal)
