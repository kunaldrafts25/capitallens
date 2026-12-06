"""Stage 1 core tests: database pragmas, migrations, security guards, schemas, repositories."""

from __future__ import annotations

import zipfile
from io import BytesIO
from pathlib import Path

import openpyxl
import pytest
from alembic import command
from alembic.config import Config
from pydantic import ValidationError
from sqlalchemy import inspect, text

from app.core.database import create_engine_from_url, get_session_factory
from app.core.exceptions import PayloadTooLargeError, UnsupportedMediaError, ValidationDomainError
from app.core.hashing import compute_config_hash
from app.core.security import (
    MAX_UPLOAD_BYTES,
    neutralize_formula_injection,
    parse_cashflows_upload,
    validate_upload_metadata,
)
from app.models import ProjectModel
from app.repositories import AuditRepository, ProjectRepository
from app.schemas import MonteCarloRequest, ProjectAssumptions, ProjectCreate


def test_alembic_migration_and_sqlite_foreign_keys(tmp_path: Path) -> None:
    db_file = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    backend_dir = Path(__file__).resolve().parents[2]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    engine = create_engine_from_url(db_url)
    try:
        tables = set(inspect(engine).get_table_names())
        assert {
            "projects",
            "project_assumptions",
            "wacc_configs",
            "scenarios",
            "valuation_snapshots",
            "simulation_runs",
            "decision_snapshots",
            "audit_logs",
        }.issubset(tables)

        with engine.connect() as conn:
            fk_enabled = conn.execute(text("PRAGMA foreign_keys")).scalar()
            assert fk_enabled == 1

        session_factory = get_session_factory(db_url)
        with session_factory() as db:
            repo = ProjectRepository(db)
            audit = AuditRepository(db)
            assumptions = ProjectAssumptions().model_dump()
            project = repo.create_project(
                project_fields={
                    "name": "Test Cascade Project",
                    "code": "TEST-1",
                    "category": "IT",
                    "description": "Cascade delete test",
                    "organization_label": "Hypothetical Financial Services Organization",
                    "is_hypothetical": True,
                    "is_benchmark": False,
                    "tags_json": ["test"],
                },
                assumptions_fields=assumptions,
                config_hash=compute_config_hash(assumptions),
            )
            audit.log_event(
                action="CREATED",
                entity_type="project",
                entity_id=project.id,
                project_id=project.id,
            )
            db.commit()

            fetched = repo.get_by_id(project.id)
            assert fetched is not None
            assert fetched.assumptions is not None

            repo.delete_project(fetched)
            db.commit()
            assert repo.get_by_id(project.id) is None
            assert db.query(ProjectModel).count() == 0
    finally:
        engine.dispose()


def test_pydantic_rejects_nan_inf_and_invalid_psd_matrix() -> None:
    with pytest.raises(ValidationError):
        ProjectAssumptions(discount_rate=float("nan"))
    with pytest.raises(ValidationError):
        ProjectAssumptions(annual_gross_savings=float("inf"))

    # Non-PSD correlation matrix must be rejected
    with pytest.raises(ValidationError):
        MonteCarloRequest(
            iterations=1000,
            seed=42,
            distributions=[
                {
                    "variable_key": "annual_gross_savings",
                    "distribution": "normal",
                    "params": {"mean": 900000.0, "std": 50000.0},
                },
                {
                    "variable_key": "annual_operating_cost",
                    "distribution": "normal",
                    "params": {"mean": 150000.0, "std": 10000.0},
                },
                {
                    "variable_key": "initial_outlay",
                    "distribution": "uniform",
                    "params": {"min": 2000000.0, "max": 3000000.0},
                },
            ],
            correlation_matrix=[
                [1.0, 0.9, 0.9],
                [0.9, 1.0, -0.9],
                [0.9, -0.9, 1.0],
            ],
        )


def test_security_formula_neutralization_and_upload_validation() -> None:
    assert neutralize_formula_injection("=CMD('calc')") == "'=CMD('calc')"
    assert neutralize_formula_injection("+1+1") == "'+1+1"
    assert neutralize_formula_injection("-1+1") == "'-1+1"
    assert neutralize_formula_injection("@SUM(A1)") == "'@SUM(A1)"
    assert neutralize_formula_injection("\t=1") == "'\t=1"
    assert neutralize_formula_injection("Normal text") == "Normal text"

    assert validate_upload_metadata("cashflows.csv", "text/csv") == "csv"
    assert (
        validate_upload_metadata(
            "cashflows.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        == "xlsx"
    )
    with pytest.raises(UnsupportedMediaError):
        validate_upload_metadata("macro.xlsm", "application/vnd.ms-excel")

    # Reject formula payload in numeric CSV cell
    bad_csv = b"period,direct_net_cash_flow\n0,=1+1\n"
    with pytest.raises(ValidationDomainError):
        parse_cashflows_upload(bad_csv, "csv", horizon_years=5)

    # Reject duplicate period
    dup_csv = b"period,direct_net_cash_flow\n0,-2500000\n0,-1000\n"
    with pytest.raises(ValidationDomainError):
        parse_cashflows_upload(dup_csv, "csv", horizon_years=5)

    # Neutralize text cell while accepting valid finite negative floats
    ok_csv = b"period,label,direct_net_cash_flow\n0,=Attack,-2500000\n1,Year 1,750000\n"
    parsed = parse_cashflows_upload(ok_csv, "csv", horizon_years=5)
    assert parsed.sanitized_cells == 1
    assert parsed.overrides[0]["direct_net_cash_flow"] == -2500000.0


def test_xlsx_security_rejects_corrupted_zip_and_vba_macros() -> None:
    # Corrupted bytes disguised as .xlsx
    with pytest.raises(ValidationDomainError):
        parse_cashflows_upload(b"not-a-zip-file", "xlsx", horizon_years=5)

    # Fake xlsx zip containing vbaProject.bin
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("xl/vbaProject.bin", b"malicious-macro")
    with pytest.raises(ValidationDomainError):
        parse_cashflows_upload(buf.getvalue(), "xlsx", horizon_years=5)

    # Valid clean xlsx workbook parses cleanly with read_only/data_only
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["period", "direct_net_cash_flow"])
    ws.append([0, -2500000.0])
    ws.append([1, 750000.0])
    xlsx_buf = BytesIO()
    wb.save(xlsx_buf)
    wb.close()

    parsed = parse_cashflows_upload(xlsx_buf.getvalue(), "xlsx", horizon_years=5)
    assert parsed.rows_parsed == 2
    assert parsed.overrides[0]["direct_net_cash_flow"] == -2500000.0
    assert MAX_UPLOAD_BYTES == 2 * 1024 * 1024
    assert PayloadTooLargeError is not None
    assert ProjectCreate is not None
