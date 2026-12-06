"""Document export REST endpoints: JSON dossier, CSV, formula Excel (.xlsx), and PDF."""

from __future__ import annotations

from fastapi import APIRouter, Response

from app.api.v1.deps import DbSession
from app.reporting import (
    export_project_csv_bytes,
    export_project_excel_bytes,
    export_project_json_bytes,
    export_project_pdf_bytes,
    safe_filename,
)
from app.services import build_project_report_bundle

router = APIRouter(prefix="/projects/{project_id}/export", tags=["exports"])


@router.get("/json")
def export_project_json(
    project_id: str,
    db: DbSession,
) -> Response:
    """Download complete finite-safe structured JSON dossier."""
    bundle = build_project_report_bundle(db, project_id)
    slug = safe_filename(bundle.project.code or bundle.project.name)
    content = export_project_json_bytes(bundle)
    return Response(
        content=content,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{slug}_dossier.json"'},
    )


@router.get("/csv")
def export_project_csv(
    project_id: str,
    db: DbSession,
) -> Response:
    """Download formula-injection-protected CSV cash flow and valuation export."""
    bundle = build_project_report_bundle(db, project_id)
    slug = safe_filename(bundle.project.code or bundle.project.name)
    content = export_project_csv_bytes(bundle)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{slug}_cash_flows.csv"'},
    )


@router.get("/excel")
def export_project_excel(
    project_id: str,
    db: DbSession,
) -> Response:
    """Download editable, formula-driven OpenPyXL .xlsx financial model."""
    bundle = build_project_report_bundle(db, project_id)
    slug = safe_filename(bundle.project.code or bundle.project.name)
    content = export_project_excel_bytes(bundle)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{slug}_financial_model.xlsx"'},
    )


@router.get("/pdf")
def export_project_pdf(
    project_id: str,
    db: DbSession,
) -> Response:
    """Download ReportLab executive PDF decision brief with embedded charts."""
    bundle = build_project_report_bundle(db, project_id)
    slug = safe_filename(bundle.project.code or bundle.project.name)
    content = export_project_pdf_bytes(bundle)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{slug}_decision_brief.pdf"'},
    )
