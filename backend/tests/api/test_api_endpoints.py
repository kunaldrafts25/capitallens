"""Comprehensive Stage 2 integration, security, and benchmark parity API tests."""

from __future__ import annotations

import csv
import json
import zipfile
from collections.abc import Iterator
from io import BytesIO, StringIO
from pathlib import Path

import openpyxl
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import reset_engine_cache
from app.main import create_app


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """Provide an isolated TestClient backed by a fresh migrated & seeded SQLite DB."""
    db_file = tmp_path / "api_integration.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    get_settings.cache_clear()
    reset_engine_cache()
    app = create_app()
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        reset_engine_cache()
        get_settings.cache_clear()


def _get_project_by_code(client: TestClient, code: str) -> dict:
    resp = client.get("/api/v1/projects")
    assert resp.status_code == 200
    for item in resp.json():
        if item["code"] == code:
            return item
    raise AssertionError(f"Seed project {code} not found")


def test_seeded_benchmark_accuracy_and_mode_b_parity(client: TestClient) -> None:
    simplified = _get_project_by_code(client, "BENCH-SIMPLIFIED")
    summary = simplified["latest_summary"]
    assert summary["npv"] == pytest.approx(203582.151759, abs=1e-4)
    assert summary["irr"] == pytest.approx(0.15238237, abs=1e-6)
    assert summary["irr_status"] == "single_root"
    assert summary["simple_payback_years"] == pytest.approx(3.33333333, abs=1e-6)
    assert summary["profitability_index"] == pytest.approx(1.08143286, abs=1e-6)

    # Verify Mode B detailed seeded project
    mode_b = _get_project_by_code(client, "BENCH-MODE-B")
    assert mode_b["assumptions"]["mode"] == "mode_b_detailed_fcf"
    assert mode_b["latest_summary"]["npv"] == pytest.approx(94417.125542, abs=1.0)
    assert mode_b["latest_summary"]["irr"] == pytest.approx(0.13171245, abs=1e-4)

    # Verify canonical scenarios on Simplified Benchmark
    sc_resp = client.get(f"/api/v1/projects/{simplified['id']}/scenarios")
    assert sc_resp.status_code == 200
    sc_data = sc_resp.json()
    by_name = {s["name"]: s for s in sc_data["scenarios"]}
    assert by_name["Pessimistic"]["valuation"]["npv"] == pytest.approx(-697611.898827, abs=1e-4)
    assert by_name["Base"]["valuation"]["npv"] == pytest.approx(203582.151759, abs=1e-4)
    assert by_name["Optimistic"]["valuation"]["npv"] == pytest.approx(1104776.202345, abs=1e-4)

    # Verify break-even all 5 drivers
    be_resp = client.post(f"/api/v1/projects/{simplified['id']}/breakeven")
    assert be_resp.status_code == 200
    be_items = {item["variable_key"]: item for item in be_resp.json()["items"]}
    assert len(be_items) == 5
    assert be_items["annual_gross_savings"]["break_even_value"] == pytest.approx(
        843524.329853, abs=1e-2
    )


def test_project_crud_clone_locked_delete_and_seed_idempotency(client: TestClient) -> None:
    # Create custom project
    create_payload = {
        "name": "Custom Treasury Automation",
        "code": "CUST-01",
        "category": "Treasury",
        "description": "Custom evaluation test",
        "organization_label": "Hypothetical Financial Services Organization",
        "is_hypothetical": True,
        "is_benchmark": False,
        "tags": ["custom"],
        "assumptions": {
            "mode": "mode_a_direct",
            "currency": "INR",
            "horizon_years": 4,
            "initial_outlay": 1000000.0,
            "discount_rate": 0.10,
            "annual_gross_savings": 450000.0,
            "annual_operating_cost": 50000.0,
            "residual_value": 0.0,
        },
    }
    created_resp = client.post("/api/v1/projects", json=create_payload)
    assert created_resp.status_code == 201
    created = created_resp.json()
    pid = created["id"]
    assert created["valuation"]["npv"] > 0

    # Persistence check across GET
    get_resp = client.get(f"/api/v1/projects/{pid}")
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Custom Treasury Automation"
    old_hash = get_resp.json()["config_hash"]
    old_npv = get_resp.json()["valuation"]["npv"]

    # PATCH assumptions triggers config_hash update and fresh valuation
    patch_resp = client.patch(
        f"/api/v1/projects/{pid}",
        json={"assumptions": {"annual_gross_savings": 550000.0}},
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    assert patched["config_hash"] != old_hash
    assert patched["valuation"]["npv"] > old_npv

    # Clone project
    clone_resp = client.post(f"/api/v1/projects/{pid}/clone")
    assert clone_resp.status_code == 201
    cloned = clone_resp.json()
    assert cloned["id"] != pid
    assert "(Copy)" in cloned["name"]
    assert cloned["valuation"]["npv"] == pytest.approx(patched["valuation"]["npv"], abs=1e-6)

    # Seed benchmark restores canonical 3 WITHOUT deleting user-created projects
    bench = _get_project_by_code(client, "BENCH-SIMPLIFIED")
    client.patch(
        f"/api/v1/projects/{bench['id']}",
        json={"assumptions": {"annual_gross_savings": 999999.0}},
    )
    seed_resp = client.post("/api/v1/projects/seed-benchmark")
    assert seed_resp.status_code == 200
    restored_bench = _get_project_by_code(client, "BENCH-SIMPLIFIED")
    assert restored_bench["latest_summary"]["npv"] == pytest.approx(203582.151759, abs=1e-4)
    # Custom project still exists!
    assert client.get(f"/api/v1/projects/{pid}").status_code == 200

    # Locked canonical benchmark cannot be deleted -> 409 standard error envelope
    del_bench = client.delete(f"/api/v1/projects/{bench['id']}")
    assert del_bench.status_code == 409
    assert del_bench.json()["error"]["code"] == "PROJECT_LOCKED"

    # Non-locked user project & clone delete cleanly -> 204
    assert client.delete(f"/api/v1/projects/{cloned['id']}").status_code == 204
    assert client.delete(f"/api/v1/projects/{pid}").status_code == 204
    assert client.get(f"/api/v1/projects/{pid}").status_code == 404


def test_wacc_sensitivity_monte_carlo_stale_prevention_and_decision(client: TestClient) -> None:
    bench = _get_project_by_code(client, "BENCH-SIMPLIFIED")
    pid = bench["id"]

    # Stateless valuation & WACC
    stateless_val = client.post(
        "/api/v1/valuation/evaluate",
        json=bench["assumptions"],
    )
    assert stateless_val.status_code == 200
    assert stateless_val.json()["npv"] == pytest.approx(203582.151759, abs=1e-4)

    wacc_calc = client.post(
        "/api/v1/wacc/calculate",
        json={
            "risk_free_rate": 0.07,
            "beta": 1.1,
            "equity_risk_premium": 0.065,
            "size_or_specific_premium": 0.0,
            "pre_tax_cost_of_debt": 0.09,
            "tax_rate": 0.25,
            "equity_weight": 0.70,
            "debt_weight": 0.30,
            "project_risk_adjustment": 0.01,
        },
    )
    assert wacc_calc.status_code == 200
    assert wacc_calc.json()["wacc"] == pytest.approx(0.1193, abs=1e-6)
    assert wacc_calc.json()["recommended_hurdle_rate"] == pytest.approx(0.1293, abs=1e-6)

    # Save WACC and apply as hurdle rate -> updates project valuation
    wacc_put = client.put(
        f"/api/v1/projects/{pid}/wacc",
        json={**wacc_calc.json(), "apply_as_hurdle_rate": True},
    )
    assert wacc_put.status_code == 200
    updated_proj = client.get(f"/api/v1/projects/{pid}").json()
    assert updated_proj["assumptions"]["discount_rate"] == pytest.approx(0.1293, abs=1e-6)
    assert updated_proj["valuation"]["npv"] < 203582.15

    # Restore benchmark before Monte Carlo
    client.post("/api/v1/projects/seed-benchmark")

    # Tornado & Two-Way sensitivity
    tornado_resp = client.post(
        f"/api/v1/projects/{pid}/sensitivity/tornado",
        json={"variation_pct": 0.20},
    )
    assert tornado_resp.status_code == 200
    t_items = tornado_resp.json()["items"]
    assert len(t_items) >= 4
    assert t_items[0]["swing_abs"] >= t_items[-1]["swing_abs"]

    tw_resp = client.post(
        f"/api/v1/projects/{pid}/sensitivity/two-way",
        json={
            "x_variable": "annual_gross_savings",
            "y_variable": "discount_rate",
            "x_values": [700000.0, 900000.0, 1100000.0],
            "y_values": [0.10, 0.12, 0.14],
        },
    )
    assert tw_resp.status_code == 200
    assert len(tw_resp.json()["npv_matrix"]) == 3
    assert len(tw_resp.json()["npv_matrix"][0]) == 3

    # Monte Carlo deterministic seed + correlated PSD run
    mc_payload = {
        "iterations": 1000,
        "seed": 42,
        "bins": 20,
        "distributions": [
            {
                "variable_key": "annual_gross_savings",
                "distribution": "triangular",
                "params": {"min": 650000.0, "mode": 900000.0, "max": 1150000.0},
            },
            {
                "variable_key": "annual_operating_cost",
                "distribution": "uniform",
                "params": {"min": 120000.0, "max": 180000.0},
            },
        ],
        "correlation_matrix": [[1.0, 0.25], [0.25, 1.0]],
    }
    mc_resp = client.post(f"/api/v1/projects/{pid}/monte-carlo", json=mc_payload)
    assert mc_resp.status_code == 200
    mc_data = mc_resp.json()
    assert mc_data["correlation_mode"] == "correlated"
    assert mc_data["seed"] == 42

    latest_mc = client.get(f"/api/v1/projects/{pid}/monte-carlo/latest")
    assert latest_mc.status_code == 200
    assert latest_mc.json()["mean_npv"] == pytest.approx(mc_data["mean_npv"], abs=1e-9)

    # Decision GET & POST custom preferences
    dec_get = client.get(f"/api/v1/projects/{pid}/decision")
    assert dec_get.status_code == 200
    assert dec_get.json()["verdict"] in {"APPROVE", "CONDITIONAL_APPROVE"}

    dec_post = client.post(
        f"/api/v1/projects/{pid}/decision",
        json={"max_payback_years": 2.0, "min_pi": 1.25},
    )
    assert dec_post.status_code == 200
    assert dec_post.json()["verdict"] != "APPROVE"

    # Mutating assumptions invalidates stale Monte Carlo run (config_hash prevention)
    client.patch(
        f"/api/v1/projects/{pid}", json={"assumptions": {"annual_gross_savings": 910000.0}}
    )
    stale_mc = client.get(f"/api/v1/projects/{pid}/monte-carlo/latest")
    assert stale_mc.status_code == 404


def test_irr_lab_compare_and_research_summary(client: TestClient) -> None:
    cases_resp = client.get("/api/v1/irr-lab/cases")
    assert cases_resp.status_code == 200
    cases = cases_resp.json()
    assert len(cases) == 7
    by_id = {c["case_id"]: c for c in cases}
    mr_roots = by_id["multiple_roots"]["options"][0]["valuation"]["irr_roots"]
    assert len(mr_roots) == 2
    assert mr_roots[0] == pytest.approx(0.10, abs=1e-5)
    assert mr_roots[1] == pytest.approx(0.20, abs=1e-5)

    custom_irr = client.post(
        "/api/v1/irr-lab/evaluate",
        json={
            "label": "Non-conventional",
            "cash_flows": [-100.0, 230.0, -132.0],
            "discount_rate": 0.15,
        },
    )
    assert custom_irr.status_code == 200
    assert custom_irr.json()["options"][0]["valuation"]["irr_status"] == "multiple_roots"
    assert custom_irr.json()["options"][0]["valuation"]["irr"] is None

    # Compare BENCH-SIMPLIFIED vs BENCH-ALT-CLOUD -> detects NPV vs IRR ranking conflict!
    b1 = _get_project_by_code(client, "BENCH-SIMPLIFIED")
    b3 = _get_project_by_code(client, "BENCH-ALT-CLOUD")
    cmp_resp = client.post("/api/v1/projects/compare", json={"project_ids": [b1["id"], b3["id"]]})
    assert cmp_resp.status_code == 200
    cmp_data = cmp_resp.json()
    assert cmp_data["ranking_conflict_detected"] is True
    assert cmp_data["best_npv_project_id"] == b1["id"]
    assert cmp_data["best_irr_project_id"] == b3["id"]
    assert len(cmp_data["incremental_comparisons"]) == 1

    # Research summary endpoint reads verified research/results/
    res_resp = client.get("/api/v1/research/summary")
    assert res_resp.status_code == 200
    res_data = res_resp.json()
    assert res_data["available"] is True
    assert res_data["reconciliation_report"]["status"] == "PASS"
    assert res_data["reconciliation_report"]["passed_checks"] == 117
    assert res_data["detailed_case_results"]["npv"] == pytest.approx(94417.125542, abs=1.0)


def test_import_cashflows_templates_security_and_exports(client: TestClient) -> None:
    # Download CSV and XLSX templates
    csv_tpl = client.get("/api/v1/projects/templates/cashflows.csv")
    assert csv_tpl.status_code == 200
    assert "text/csv" in csv_tpl.headers["content-type"]

    xlsx_tpl = client.get("/api/v1/projects/templates/cashflows.xlsx")
    assert xlsx_tpl.status_code == 200
    assert "spreadsheetml" in xlsx_tpl.headers["content-type"]

    # Create isolated project for import tests
    proj = client.post(
        "/api/v1/projects",
        json={
            "name": "Import Security Test",
            "category": "IT",
            "assumptions": {
                "mode": "mode_a_direct",
                "currency": "INR",
                "horizon_years": 2,
                "initial_outlay": 100.0,
                "discount_rate": 0.15,
                "annual_gross_savings": 100.0,
                "annual_operating_cost": 0.0,
            },
        },
    ).json()
    pid = proj["id"]

    # 1. Valid CSV import with multi-root stream + formula-like label sanitized
    csv_ok = b"period,label,direct_net_cash_flow\n0,=AttackLabel,-100\n1,Y1,230\n2,Y2,-132\n"
    imp_ok = client.post(
        f"/api/v1/projects/{pid}/import-cashflows",
        files={"file": ("cashflows.csv", csv_ok, "text/csv")},
    )
    assert imp_ok.status_code == 200
    imp_data = imp_ok.json()
    assert imp_data["imported_rows"] == 3
    assert imp_data["sanitized_cells"] == 1
    assert imp_data["valuation"]["irr_status"] == "multiple_roots"
    assert imp_data["valuation"]["irr"] is None

    # 2. Valid XLSX template round-trip import
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["period", "direct_net_cash_flow"])
    ws.append([0, -2500000.0])
    ws.append([1, 1500000.0])
    ws.append([2, 1500000.0])
    x_buf = BytesIO()
    wb.save(x_buf)
    wb.close()
    imp_xlsx = client.post(
        f"/api/v1/projects/{pid}/import-cashflows",
        files={
            "file": (
                "cashflows.xlsx",
                x_buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert imp_xlsx.status_code == 200
    assert imp_xlsx.json()["valuation"]["irr_status"] == "single_root"

    # 3. Security rejections: > 2 MB payload -> 413
    oversized = b"period,direct_net_cash_flow\n" + (b"0,-100\n" * 350000)
    resp_big = client.post(
        f"/api/v1/projects/{pid}/import-cashflows",
        files={"file": ("big.csv", oversized, "text/csv")},
    )
    assert resp_big.status_code == 413
    assert resp_big.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"

    # 4. Security rejections: macro extension -> 415, VBA inside xlsx -> 422, numeric formula -> 422
    resp_ext = client.post(
        f"/api/v1/projects/{pid}/import-cashflows",
        files={"file": ("bad.xlsm", b"abc", "application/vnd.ms-excel")},
    )
    assert resp_ext.status_code == 415
    assert "error" in resp_ext.json()

    vba_buf = BytesIO()
    with zipfile.ZipFile(vba_buf, "w") as zf:
        zf.writestr("xl/vbaProject.bin", b"vba")
    resp_vba = client.post(
        f"/api/v1/projects/{pid}/import-cashflows",
        files={
            "file": (
                "macro.xlsx",
                vba_buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert resp_vba.status_code == 422
    assert resp_vba.json()["error"]["code"] == "UNSAFE_WORKBOOK"

    resp_formula = client.post(
        f"/api/v1/projects/{pid}/import-cashflows",
        files={"file": ("inject.csv", b"period,direct_net_cash_flow\n0,=1+1\n", "text/csv")},
    )
    assert resp_formula.status_code == 422
    assert resp_formula.json()["error"]["code"] == "FORMULA_INJECTION_DETECTED"

    # 5. Out-of-range period -> 422
    resp_range = client.post(
        f"/api/v1/projects/{pid}/import-cashflows",
        files={"file": ("range.csv", b"period,direct_net_cash_flow\n9,100\n", "text/csv")},
    )
    assert resp_range.status_code == 422
    assert "error" in resp_range.json()

    # 6. Exports on canonical Simplified Benchmark (JSON, CSV, Excel, PDF)
    bench = _get_project_by_code(client, "BENCH-SIMPLIFIED")
    bid = bench["id"]

    ej = client.get(f"/api/v1/projects/{bid}/export/json")
    assert ej.status_code == 200
    assert json.loads(ej.content)["valuation"]["npv"] == pytest.approx(203582.151759, abs=1e-4)

    ec = client.get(f"/api/v1/projects/{bid}/export/csv")
    assert ec.status_code == 200
    csv_rows = list(csv.reader(StringIO(ec.content.decode("utf-8-sig"))))
    assert any(r[:2] == ["Valuation KPI", "NPV"] for r in csv_rows)

    ex = client.get(f"/api/v1/projects/{bid}/export/excel")
    assert ex.status_code == 200
    wb_exp = openpyxl.load_workbook(BytesIO(ex.content), data_only=False)
    try:
        assert "Cash_Flow_Model" in wb_exp.sheetnames
    finally:
        wb_exp.close()

    ep = client.get(f"/api/v1/projects/{bid}/export/pdf")
    assert ep.status_code == 200
    assert ep.content.startswith(b"%PDF-")


def test_standard_error_envelope_for_nan_and_validation_errors(client: TestClient) -> None:
    # Raw JSON with NaN/Infinity or invalid discount rate returns standard error envelope
    bad_rate = client.post(
        "/api/v1/valuation/evaluate",
        json={"discount_rate": -1.5},
    )
    assert bad_rate.status_code == 422
    body = bad_rate.json()
    assert "error" in body
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert isinstance(body["error"]["details"], list)

    # Non-JSON NaN string rejected cleanly
    bad_nan = client.post(
        "/api/v1/valuation/evaluate",
        content='{"discount_rate": NaN}',
        headers={"Content-Type": "application/json"},
    )
    assert bad_nan.status_code == 422
    assert "error" in bad_nan.json()
