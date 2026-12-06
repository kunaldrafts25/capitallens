"""Project CRUD, benchmark seeding, comparison, and cash flow import/template endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Query, Response, UploadFile, status

from app.api.v1.deps import DbSession
from app.core.config import get_settings
from app.core.security import read_upload_bytes_limited, validate_upload_metadata
from app.reporting import (
    generate_cashflow_csv_template_bytes,
    generate_cashflow_xlsx_template_bytes,
)
from app.schemas import (
    CompareProjectsRequest,
    CompareProjectsResponse,
    ImportCashflowsResponse,
    ProjectCreate,
    ProjectDetailResponse,
    ProjectResponse,
    ProjectUpdate,
)
from app.services import project_service

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    db: DbSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
) -> list[ProjectResponse]:
    """List projects with latest non-stale valuation summaries."""
    return project_service.list_projects(
        db,
        skip=skip,
        limit=limit,
        search=search,
        category=category,
    )


@router.post("", response_model=ProjectDetailResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    db: DbSession,
) -> ProjectDetailResponse:
    """Create a new capital investment project and compute initial valuation."""
    return project_service.create_project(db, payload)


@router.post("/seed-benchmark", response_model=list[ProjectResponse])
def seed_benchmark_projects(db: DbSession) -> list[ProjectResponse]:
    """Upsert/restore the 3 canonical hypothetical benchmark projects without deleting user data."""
    return project_service.seed_canonical_benchmarks(db)


@router.post("/compare", response_model=CompareProjectsResponse)
def compare_projects(
    payload: CompareProjectsRequest,
    db: DbSession,
) -> CompareProjectsResponse:
    """Side-by-side multi-project comparison matrix with incremental CF conflict diagnostics."""
    return project_service.compare_projects(db, payload.project_ids)


@router.get("/templates/cashflows.csv")
def download_cashflows_csv_template(
    horizon_years: int = Query(default=5, ge=1, le=50),
) -> Response:
    """Download a clean CSV template for cash flow schedule import."""
    content = generate_cashflow_csv_template_bytes(horizon_years=horizon_years)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="capitallens_cashflows_template.csv"'
        },
    )


@router.get("/templates/cashflows.xlsx")
def download_cashflows_xlsx_template(
    horizon_years: int = Query(default=5, ge=1, le=50),
) -> Response:
    """Download a clean XLSX template for cash flow schedule import."""
    content = generate_cashflow_xlsx_template_bytes(horizon_years=horizon_years)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="capitallens_cashflows_template.xlsx"'
        },
    )


@router.get("/{project_id}", response_model=ProjectDetailResponse)
def get_project(
    project_id: str,
    db: DbSession,
) -> ProjectDetailResponse:
    """Fetch full project details, assumptions, and non-stale valuation."""
    return project_service.get_project_detail(db, project_id)


@router.patch("/{project_id}", response_model=ProjectDetailResponse)
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    db: DbSession,
) -> ProjectDetailResponse:
    """Update project metadata or assumptions and recompute valuation snapshot."""
    return project_service.update_project(db, project_id, payload)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: str,
    db: DbSession,
) -> Response:
    """Delete a non-locked project."""
    project_service.delete_project(db, project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{project_id}/clone", response_model=ProjectDetailResponse, status_code=status.HTTP_201_CREATED
)
def clone_project(
    project_id: str,
    db: DbSession,
) -> ProjectDetailResponse:
    """Clone an existing project for side-by-side comparison."""
    return project_service.clone_project(db, project_id)


@router.post("/{project_id}/import-cashflows", response_model=ImportCashflowsResponse)
async def import_cashflows(
    project_id: str,
    file: Annotated[UploadFile, File(...)],
    db: DbSession,
) -> ImportCashflowsResponse:
    """Securely import CSV/XLSX cash flows (<= 2 MB) into project annual_overrides."""
    file_kind = validate_upload_metadata(file.filename, file.content_type)
    max_bytes = get_settings().max_upload_bytes
    raw_bytes = await read_upload_bytes_limited(file, max_bytes=max_bytes)
    return project_service.import_project_cashflows(
        db,
        project_id,
        raw_bytes=raw_bytes,
        file_kind=file_kind,
    )
