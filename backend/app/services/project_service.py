"""Application service for Project CRUD, seeding, cash flow imports, and comparison."""

from __future__ import annotations

from typing import Any, Literal

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import parse_cashflows_upload
from app.finance.irr import analyze_irr
from app.finance.valuation import evaluate_cash_flows, evaluate_project
from app.finance.wacc import calculate_wacc
from app.models import ProjectModel
from app.repositories import AnalysisRepository, AuditRepository, ProjectRepository
from app.schemas import (
    CompareProjectEntry,
    CompareProjectsResponse,
    ImportCashflowsResponse,
    IncrementalPairComparison,
    ProjectAssumptions,
    ProjectCreate,
    ProjectDetailResponse,
    ProjectResponse,
    ProjectUpdate,
    ValuationResult,
    YearOverride,
)
from app.services.mappers import (
    compute_assumptions_hash,
    domain_valuation_to_schema,
    domain_wacc_to_schema,
    orm_assumptions_to_schema,
    orm_project_to_detail,
    orm_project_to_response,
    run_domain_call,
    schema_assumptions_to_domain,
    schema_wacc_to_domain,
    valuation_to_summary,
)
from app.services.seed_data import get_canonical_seed_specs


def evaluate_and_snapshot_project(
    db: Session,
    project: ProjectModel,
) -> ValuationResult:
    """Compute valuation from current project assumptions and persist snapshot."""
    assert project.assumptions is not None
    assumptions_schema = orm_assumptions_to_schema(project.assumptions)
    config_hash = compute_assumptions_hash(assumptions_schema)
    if project.config_hash != config_hash:
        project.config_hash = config_hash

    domain_assumptions = schema_assumptions_to_domain(assumptions_schema)
    domain_val = run_domain_call(lambda: evaluate_project(domain_assumptions))
    val_schema = domain_valuation_to_schema(domain_val)
    summary_schema = valuation_to_summary(val_schema)

    repo = ProjectRepository(db)
    repo.save_valuation_snapshot(
        project_id=project.id,
        config_hash=config_hash,
        summary_dict=summary_schema.model_dump(mode="json"),
        result_dict=val_schema.model_dump(mode="json"),
    )
    return val_schema


def ensure_fresh_valuation(
    db: Session,
    project: ProjectModel,
) -> ValuationResult:
    """Return non-stale ValuationResult matching project.config_hash, recomputing if needed."""
    assert project.assumptions is not None
    assumptions_schema = orm_assumptions_to_schema(project.assumptions)
    expected_hash = compute_assumptions_hash(assumptions_schema)
    repo = ProjectRepository(db)
    if project.config_hash != expected_hash:
        project.config_hash = expected_hash

    snapshot = repo.get_latest_valuation_snapshot(project.id, config_hash=expected_hash)
    if snapshot is not None:
        return ValuationResult.model_validate(snapshot.result_json)

    val = evaluate_and_snapshot_project(db, project)
    db.commit()
    return val


def list_projects(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 100,
    search: str | None = None,
    category: str | None = None,
) -> list[ProjectResponse]:
    """List projects with non-stale ValuationSummary values."""
    repo = ProjectRepository(db)
    projects, _total = repo.list_projects(
        skip=skip,
        limit=limit,
        search=search,
        category=category,
    )
    snapshots = repo.get_latest_snapshots_map(projects)
    items: list[ProjectResponse] = []
    mutated = False
    for proj in projects:
        snap = snapshots.get(proj.id)
        if snap is not None:
            val = ValuationResult.model_validate(snap.result_json)
            summary = valuation_to_summary(val)
        else:
            val = evaluate_and_snapshot_project(db, proj)
            summary = valuation_to_summary(val)
            mutated = True
        items.append(orm_project_to_response(proj, latest_summary=summary))
    if mutated:
        db.commit()
    return items


def get_project_or_404(db: Session, project_id: str) -> ProjectModel:
    """Fetch project by ID or raise NotFoundError."""
    project = ProjectRepository(db).get_by_id(project_id)
    if project is None or project.assumptions is None:
        raise NotFoundError(f"Project '{project_id}' was not found.")
    return project


def get_project_detail(db: Session, project_id: str) -> ProjectDetailResponse:
    """Fetch full project details and guaranteed non-stale ValuationResult."""
    project = get_project_or_404(db, project_id)
    val = ensure_fresh_valuation(db, project)
    return orm_project_to_detail(project, valuation=val)


def create_project(
    db: Session,
    payload: ProjectCreate,
    *,
    is_locked: bool = False,
) -> ProjectDetailResponse:
    """Create a new project, compute initial valuation snapshot, and record audit event."""
    domain_assumptions = schema_assumptions_to_domain(payload.assumptions)
    domain_val = run_domain_call(lambda: evaluate_project(domain_assumptions))
    val_schema = domain_valuation_to_schema(domain_val)
    summary_schema = valuation_to_summary(val_schema)

    config_hash = compute_assumptions_hash(payload.assumptions)
    assumptions_dict = payload.assumptions.model_dump(mode="json")

    repo = ProjectRepository(db)
    project = repo.create_project(
        project_fields={
            "name": payload.name,
            "code": payload.code,
            "category": payload.category,
            "description": payload.description,
            "organization_label": payload.organization_label,
            "is_hypothetical": payload.is_hypothetical,
            "is_benchmark": payload.is_benchmark,
            "tags_json": list(payload.tags),
        },
        assumptions_fields=assumptions_dict,
        config_hash=config_hash,
        is_locked=is_locked,
    )
    repo.save_valuation_snapshot(
        project_id=project.id,
        config_hash=config_hash,
        summary_dict=summary_schema.model_dump(mode="json"),
        result_dict=val_schema.model_dump(mode="json"),
    )
    AuditRepository(db).log_event(
        action="PROJECT_CREATED",
        entity_type="project",
        entity_id=project.id,
        project_id=project.id,
        details={"name": project.name, "mode": payload.assumptions.mode},
    )
    db.commit()
    db.refresh(project)
    return orm_project_to_detail(project, valuation=val_schema)


def update_project(
    db: Session,
    project_id: str,
    payload: ProjectUpdate,
) -> ProjectDetailResponse:
    """Update project metadata and/or assumptions, recomputing valuation and config_hash."""
    project = get_project_or_404(db, project_id)
    assert project.assumptions is not None

    metadata_updates: dict[str, Any] = {}
    for field_name in (
        "name",
        "code",
        "category",
        "description",
        "organization_label",
        "is_hypothetical",
        "is_benchmark",
    ):
        value = getattr(payload, field_name)
        if value is not None:
            metadata_updates[field_name] = value
    if payload.tags is not None:
        metadata_updates["tags_json"] = list(payload.tags)

    current_assumptions = orm_assumptions_to_schema(project.assumptions)
    assumptions_updates: dict[str, Any] | None = None
    new_config_hash = project.config_hash

    if payload.assumptions is not None:
        patch_data = payload.assumptions.model_dump(exclude_unset=True)
        if patch_data:
            merged_dict = current_assumptions.model_dump(mode="json")
            merged_dict.update(patch_data)
            merged_schema = ProjectAssumptions.model_validate(merged_dict)
            domain_assumptions = schema_assumptions_to_domain(merged_schema)
            # Validate via domain engine before committing
            run_domain_call(lambda: evaluate_project(domain_assumptions))
            assumptions_updates = merged_schema.model_dump(mode="json")
            new_config_hash = compute_assumptions_hash(merged_schema)

    repo = ProjectRepository(db)
    repo.update_project(
        project,
        metadata_updates=metadata_updates,
        assumptions_updates=assumptions_updates,
        config_hash=new_config_hash,
    )
    val_schema = evaluate_and_snapshot_project(db, project)

    AuditRepository(db).log_event(
        action="ASSUMPTIONS_UPDATED" if assumptions_updates else "PROJECT_UPDATED",
        entity_type="project",
        entity_id=project.id,
        project_id=project.id,
        details={
            "metadata_fields": list(metadata_updates.keys()),
            "assumptions_updated": assumptions_updates is not None,
        },
    )
    db.commit()
    db.refresh(project)
    return orm_project_to_detail(project, valuation=val_schema)


def delete_project(db: Session, project_id: str) -> None:
    """Delete a non-locked project (locked canonical benchmark rejects with 409)."""
    project = get_project_or_404(db, project_id)
    if project.is_locked:
        raise ConflictError(
            "This canonical benchmark project is locked against deletion. "
            "Clone it or create a new project to experiment freely.",
            code="PROJECT_LOCKED",
            details=[{"field": "project_id", "reason": "Project is locked"}],
        )
    AuditRepository(db).log_event(
        action="PROJECT_DELETED",
        entity_type="project",
        entity_id=project.id,
        project_id=None,
        details={"deleted_project_id": project.id, "name": project.name},
    )
    ProjectRepository(db).delete_project(project)
    db.commit()


def clone_project(db: Session, project_id: str) -> ProjectDetailResponse:
    """Clone an existing project (including WACC & scenarios) for side-by-side comparison."""
    source = get_project_or_404(db, project_id)
    assert source.assumptions is not None

    assumptions_schema = orm_assumptions_to_schema(source.assumptions)
    clone_create = ProjectCreate(
        name=f"{source.name} (Copy)",
        code=f"{source.code}-COPY" if source.code else None,
        category=source.category,
        description=source.description,
        organization_label=source.organization_label,
        is_hypothetical=source.is_hypothetical,
        is_benchmark=False,
        tags=list(source.tags_json or []),
        assumptions=assumptions_schema,
    )
    cloned_detail = create_project(db, clone_create, is_locked=False)

    analysis_repo = AnalysisRepository(db)
    if source.wacc_config is not None:
        w = source.wacc_config
        wacc_in = schema_wacc_to_domain(orm_wacc_to_schema_helper(w))
        wacc_res = domain_wacc_to_schema(calculate_wacc(wacc_in))
        analysis_repo.upsert_wacc_config(
            project_id=cloned_detail.id,
            wacc_fields={
                "risk_free_rate": w.risk_free_rate,
                "beta": w.beta,
                "equity_risk_premium": w.equity_risk_premium,
                "size_or_specific_premium": w.size_or_specific_premium,
                "pre_tax_cost_of_debt": w.pre_tax_cost_of_debt,
                "tax_rate": w.tax_rate,
                "equity_weight": w.equity_weight,
                "debt_weight": w.debt_weight,
                "market_value_equity": w.market_value_equity,
                "market_value_debt": w.market_value_debt,
                "project_risk_adjustment": w.project_risk_adjustment,
            },
            result_json=wacc_res.model_dump(mode="json"),
            apply_to_project=w.apply_to_project,
        )

    if source.scenarios:
        scenarios_payload = [
            {
                "name": sc.name,
                "probability": sc.probability,
                "annual_gross_savings": sc.annual_gross_savings,
                "annual_operating_cost": sc.annual_operating_cost,
                "initial_outlay": sc.initial_outlay,
                "discount_rate": sc.discount_rate,
                "residual_value": sc.residual_value,
                "horizon_years": sc.horizon_years,
                "savings_realization_pct": sc.savings_realization_pct,
                "implementation_delay_months": sc.implementation_delay_months,
                "revenue_growth_rate": sc.revenue_growth_rate,
                "notes": sc.notes,
                "valuation_summary_json": sc.valuation_summary_json,
            }
            for sc in source.scenarios
        ]
        analysis_repo.replace_scenarios(
            project_id=cloned_detail.id,
            scenarios_payload=scenarios_payload,
            config_hash=cloned_detail.config_hash or "",
        )

    AuditRepository(db).log_event(
        action="PROJECT_CLONED",
        entity_type="project",
        entity_id=cloned_detail.id,
        project_id=cloned_detail.id,
        details={"source_project_id": source.id},
    )
    db.commit()
    return get_project_detail(db, cloned_detail.id)


def orm_wacc_to_schema_helper(w: Any) -> Any:
    from app.schemas import WaccInput

    return WaccInput(
        risk_free_rate=w.risk_free_rate,
        beta=w.beta,
        equity_risk_premium=w.equity_risk_premium,
        size_or_specific_premium=w.size_or_specific_premium,
        pre_tax_cost_of_debt=w.pre_tax_cost_of_debt,
        tax_rate=w.tax_rate,
        equity_weight=w.equity_weight,
        debt_weight=w.debt_weight,
        market_value_equity=w.market_value_equity,
        market_value_debt=w.market_value_debt,
        project_risk_adjustment=w.project_risk_adjustment,
    )


def import_project_cashflows(
    db: Session,
    project_id: str,
    *,
    raw_bytes: bytes,
    file_kind: Literal["csv", "xlsx"],
) -> ImportCashflowsResponse:
    """Safely parse CSV/XLSX cash flows, update annual_overrides, and recalculate."""
    project = get_project_or_404(db, project_id)
    assert project.assumptions is not None

    current_assumptions = orm_assumptions_to_schema(project.assumptions)
    parsed = parse_cashflows_upload(
        raw_bytes,
        file_kind,
        horizon_years=current_assumptions.horizon_years,
    )

    overrides = [YearOverride.model_validate(item) for item in parsed.overrides]
    merged_dict = current_assumptions.model_dump(mode="json")
    merged_dict["annual_overrides"] = [ov.model_dump(mode="json") for ov in overrides]
    updated_assumptions = ProjectAssumptions.model_validate(merged_dict)

    domain_assumptions = schema_assumptions_to_domain(updated_assumptions)
    run_domain_call(lambda: evaluate_project(domain_assumptions))

    new_hash = compute_assumptions_hash(updated_assumptions)
    ProjectRepository(db).update_project(
        project,
        metadata_updates={},
        assumptions_updates=updated_assumptions.model_dump(mode="json"),
        config_hash=new_hash,
    )
    val_schema = evaluate_and_snapshot_project(db, project)

    AuditRepository(db).log_event(
        action="CASHFLOWS_IMPORTED",
        entity_type="project",
        entity_id=project.id,
        project_id=project.id,
        details={
            "file_kind": file_kind,
            "rows_parsed": parsed.rows_parsed,
            "sanitized_cells": parsed.sanitized_cells,
        },
    )
    db.commit()
    db.refresh(project)
    detail = orm_project_to_detail(project, valuation=val_schema)

    return ImportCashflowsResponse(
        project_id=project.id,
        imported_rows=parsed.rows_parsed,
        sanitized_cells=parsed.sanitized_cells,
        warnings=parsed.warnings,
        annual_overrides=overrides,
        valuation=val_schema,
        project=detail,
    )


def seed_canonical_benchmarks(db: Session) -> list[ProjectResponse]:
    """Idempotently upsert/restore the 3 canonical hypothetical projects."""
    from app.finance.scenarios import analyze_scenarios
    from app.services.mappers import scenario_schema_to_domain_input

    repo = ProjectRepository(db)
    analysis_repo = AnalysisRepository(db)
    audit_repo = AuditRepository(db)
    specs = get_canonical_seed_specs()
    responses: list[ProjectResponse] = []

    for spec in specs:
        existing = repo.get_by_code(spec.code)
        assumptions_dict = spec.project.assumptions.model_dump(mode="json")
        config_hash = compute_assumptions_hash(spec.project.assumptions)

        if existing is None:
            proj = repo.create_project(
                project_fields={
                    "name": spec.project.name,
                    "code": spec.project.code,
                    "category": spec.project.category,
                    "description": spec.project.description,
                    "organization_label": spec.project.organization_label,
                    "is_hypothetical": spec.project.is_hypothetical,
                    "is_benchmark": spec.project.is_benchmark,
                    "tags_json": list(spec.project.tags),
                },
                assumptions_fields=assumptions_dict,
                config_hash=config_hash,
                is_locked=spec.is_locked,
            )
        else:
            proj = repo.update_project(
                existing,
                metadata_updates={
                    "name": spec.project.name,
                    "code": spec.project.code,
                    "category": spec.project.category,
                    "description": spec.project.description,
                    "organization_label": spec.project.organization_label,
                    "is_hypothetical": spec.project.is_hypothetical,
                    "is_benchmark": spec.project.is_benchmark,
                    "is_locked": spec.is_locked,
                    "tags_json": list(spec.project.tags),
                },
                assumptions_updates=assumptions_dict,
                config_hash=config_hash,
            )

        val_schema = evaluate_and_snapshot_project(db, proj)

        # Restore default WACC configuration (without overriding project hurdle rate)
        wacc_res = domain_wacc_to_schema(calculate_wacc(schema_wacc_to_domain(spec.wacc)))
        analysis_repo.upsert_wacc_config(
            project_id=proj.id,
            wacc_fields=spec.wacc.model_dump(mode="json"),
            result_json=wacc_res.model_dump(mode="json"),
            apply_to_project=False,
        )

        # Restore canonical scenarios
        domain_assumptions = schema_assumptions_to_domain(spec.project.assumptions)
        domain_scenarios = [scenario_schema_to_domain_input(s) for s in spec.scenarios]
        sc_analysis = analyze_scenarios(
            domain_assumptions,
            domain_scenarios,
            project_id=proj.id,
            strict_probabilities=True,
        )
        scenarios_payload = []
        for idx, sc_in in enumerate(spec.scenarios):
            sc_val_schema = domain_valuation_to_schema(sc_analysis.scenarios[idx].valuation)
            scenarios_payload.append(
                {
                    **sc_in.model_dump(mode="json"),
                    "valuation_summary_json": valuation_to_summary(sc_val_schema).model_dump(
                        mode="json"
                    ),
                }
            )
        analysis_repo.replace_scenarios(
            project_id=proj.id,
            scenarios_payload=scenarios_payload,
            config_hash=config_hash,
        )

        responses.append(
            orm_project_to_response(proj, latest_summary=valuation_to_summary(val_schema))
        )

    audit_repo.log_event(
        action="BENCHMARK_SEEDED",
        entity_type="system",
        entity_id=None,
        project_id=None,
        details={"seeded_codes": [s.code for s in specs]},
    )
    db.commit()
    return responses


def ensure_seeded_if_empty(db: Session) -> None:
    """Seed canonical hypothetical projects automatically when database has zero projects."""
    _, total = ProjectRepository(db).list_projects(skip=0, limit=1)
    if total == 0:
        seed_canonical_benchmarks(db)


def compare_projects(db: Session, project_ids: list[str]) -> CompareProjectsResponse:
    """Compare multiple projects side-by-side with ranking conflict & incremental CF analysis."""
    seen: set[str] = set()
    ordered_ids: list[str] = []
    for pid in project_ids:
        if pid not in seen:
            seen.add(pid)
            ordered_ids.append(pid)

    entries: list[CompareProjectEntry] = []
    for pid in ordered_ids:
        proj = get_project_or_404(db, pid)
        val = ensure_fresh_valuation(db, proj)
        proj_resp = orm_project_to_response(proj, latest_summary=valuation_to_summary(val))
        entries.append(CompareProjectEntry(project=proj_resp, valuation=val))

    best_npv_entry = max(entries, key=lambda e: e.valuation.npv)
    irr_entries = [e for e in entries if e.valuation.irr is not None]
    best_irr_entry = (
        max(irr_entries, key=lambda e: e.valuation.irr or float("-inf")) if irr_entries else None
    )

    ranking_conflict = False
    notes: list[str] = []
    if len(entries) >= 2:
        if best_irr_entry is None:
            ranking_conflict = True
            notes.append(
                "One or more compared projects lack a unique real IRR; evaluate using NPV and MIRR."
            )
        elif best_npv_entry.project.id != best_irr_entry.project.id:
            ranking_conflict = True
            notes.append(
                f"NPV vs IRR conflict detected: NPV selects '{best_npv_entry.project.name}' "
                f"while IRR selects '{best_irr_entry.project.name}'. Under wealth maximization, "
                "NPV and incremental cash flow analysis govern mutually exclusive choices."
            )

    incremental_pairs: list[IncrementalPairComparison] = []
    if len(entries) >= 2:
        # Sort by Year 0 outlay ascending so challenger - base represents incremental investment
        sorted_entries = sorted(entries, key=lambda e: e.project.assumptions.initial_outlay)
        for i in range(len(sorted_entries)):
            for j in range(i + 1, len(sorted_entries)):
                if len(incremental_pairs) >= 10:
                    break
                base_e = sorted_entries[i]
                chal_e = sorted_entries[j]
                cf_a = [row.net_cash_flow for row in base_e.valuation.cash_flows]
                cf_b = [row.net_cash_flow for row in chal_e.valuation.cash_flows]
                max_len = max(len(cf_a), len(cf_b))
                padded_a = cf_a + [0.0] * (max_len - len(cf_a))
                padded_b = cf_b + [0.0] * (max_len - len(cf_b))
                inc_cf = [b - a for a, b in zip(padded_a, padded_b, strict=True)]

                ref_rate = chal_e.valuation.discount_rate
                if abs(base_e.valuation.discount_rate - chal_e.valuation.discount_rate) > 1e-6:
                    notes.append(
                        f"Discount rates differ between '{base_e.project.name}' "
                        f"({base_e.valuation.discount_rate:.2%}) and '{chal_e.project.name}' "
                        f"({chal_e.valuation.discount_rate:.2%}); incremental evaluation uses "
                        f"{ref_rate:.2%}."
                    )

                inc_val = domain_valuation_to_schema(evaluate_cash_flows(inc_cf, ref_rate))
                irr_res = analyze_irr(inc_cf)
                crossover: float | None = None
                if irr_res.irr_roots:
                    non_neg = [r for r in irr_res.irr_roots if r >= 0.0]
                    crossover = non_neg[0] if non_neg else irr_res.irr_roots[0]

                pair_conflict = False
                if base_e.valuation.irr is not None and chal_e.valuation.irr is not None:
                    npv_winner = (
                        chal_e.project.id
                        if chal_e.valuation.npv >= base_e.valuation.npv
                        else base_e.project.id
                    )
                    irr_winner = (
                        chal_e.project.id
                        if chal_e.valuation.irr >= base_e.valuation.irr
                        else base_e.project.id
                    )
                    pair_conflict = npv_winner != irr_winner
                else:
                    pair_conflict = True

                explanation = (
                    f"Incremental stream ({chal_e.project.name} - {base_e.project.name}) yields "
                    f"NPV = {inc_val.npv:,.2f} at {ref_rate:.2%} hurdle."
                )
                if crossover is not None:
                    explanation += f" Fisher crossover rate = {crossover:.2%}."

                incremental_pairs.append(
                    IncrementalPairComparison(
                        base_project_id=base_e.project.id,
                        challenger_project_id=chal_e.project.id,
                        base_project_name=base_e.project.name,
                        challenger_project_name=chal_e.project.name,
                        incremental_cash_flows=inc_cf,
                        incremental_valuation=inc_val,
                        crossover_rate=crossover,
                        ranking_conflict=pair_conflict,
                        explanation=explanation,
                    )
                )

    return CompareProjectsResponse(
        projects=entries,
        best_npv_project_id=best_npv_entry.project.id if entries else None,
        best_irr_project_id=best_irr_entry.project.id if best_irr_entry else None,
        ranking_conflict_detected=ranking_conflict,
        incremental_comparisons=incremental_pairs,
        notes=list(dict.fromkeys(notes)),
    )
