"""Canonical hypothetical seed project specifications for CapitalLens."""

from __future__ import annotations

from dataclasses import dataclass

from app.schemas import ProjectAssumptions, ProjectCreate, ScenarioItemInput, WaccInput


@dataclass(frozen=True, slots=True)
class BenchmarkSeedSpec:
    """Definition for one seeded hypothetical project and its default WACC/scenarios."""

    code: str
    is_locked: bool
    project: ProjectCreate
    wacc: WaccInput
    scenarios: list[ScenarioItemInput]


def get_canonical_seed_specs() -> list[BenchmarkSeedSpec]:
    """Return the 3 canonical hypothetical benchmark and comparison project definitions."""
    simplified = BenchmarkSeedSpec(
        code="BENCH-SIMPLIFIED",
        is_locked=True,
        project=ProjectCreate(
            name="Pricing Operations Automation — Simplified Benchmark",
            code="BENCH-SIMPLIFIED",
            category="Operations Automation",
            description=(
                "Canonical simplified benchmark case (Mode A Direct, excluding tax, "
                "depreciation, inflation, and working capital) evaluating pricing operations "
                "automation for a hypothetical financial services organization."
            ),
            organization_label="Hypothetical Financial Services Organization",
            is_hypothetical=True,
            is_benchmark=True,
            tags=["benchmark", "mode-a", "hypothetical", "mahe-mbo649"],
            assumptions=ProjectAssumptions(
                mode="mode_a_direct",
                currency="INR",
                horizon_years=5,
                initial_outlay=2500000.0,
                one_time_implementation_cost_y0=0.0,
                discount_rate=0.12,
                reinvestment_rate=0.12,
                finance_rate=0.12,
                annual_gross_savings=900000.0,
                annual_operating_cost=150000.0,
                residual_value=0.0,
            ),
        ),
        wacc=WaccInput(
            risk_free_rate=0.07,
            beta=1.10,
            equity_risk_premium=0.065,
            size_or_specific_premium=0.0,
            pre_tax_cost_of_debt=0.09,
            tax_rate=0.25,
            equity_weight=0.70,
            debt_weight=0.30,
            project_risk_adjustment=0.0007,
        ),
        scenarios=[
            ScenarioItemInput(
                name="Pessimistic",
                probability=0.25,
                annual_gross_savings=650000.0,
                notes="Lower realized cost savings (₹6,50,000/yr).",
            ),
            ScenarioItemInput(
                name="Base",
                probability=0.50,
                annual_gross_savings=900000.0,
                notes="Canonical simplified benchmark (₹9,00,000/yr gross savings).",
            ),
            ScenarioItemInput(
                name="Optimistic",
                probability=0.25,
                annual_gross_savings=1150000.0,
                notes="Higher realized automation throughput (₹11,50,000/yr).",
            ),
        ],
    )

    detailed_mode_b = BenchmarkSeedSpec(
        code="BENCH-MODE-B",
        is_locked=False,
        project=ProjectCreate(
            name="Pricing Operations Automation — Detailed Mode B FCF",
            code="BENCH-MODE-B",
            category="Operations Automation",
            description=(
                "Detailed Mode B unlevered Free Cash Flow evaluation incorporating Year 0 CapEx "
                "breakdown (₹28,50,000), 85% realizable cash savings, 3-month implementation "
                "delay, 25% corporate tax, straight-line depreciation, NWC build & recovery, "
                "Year 3 replacement CapEx, and salvage value for a hypothetical financial "
                "services organization."
            ),
            organization_label="Hypothetical Financial Services Organization",
            is_hypothetical=True,
            is_benchmark=True,
            tags=["mode-b", "detailed-fcf", "tax-and-nwc", "hypothetical"],
            assumptions=ProjectAssumptions(
                mode="mode_b_detailed_fcf",
                currency="INR",
                horizon_years=5,
                initial_outlay=2850000.0,
                one_time_implementation_cost_y0=0.0,
                software_license_cost=1050000.0,
                infrastructure_cost=500000.0,
                implementation_cost=1000000.0,
                training_cost=300000.0,
                discount_rate=0.12,
                reinvestment_rate=0.12,
                finance_rate=0.12,
                annual_gross_savings=1200000.0,
                annual_operating_cost=220000.0,
                residual_value=200000.0,
                additional_annual_revenue=120000.0,
                savings_realization_pct=0.85,
                implementation_delay_months=3,
                replacement_capex_year=3,
                replacement_capex_amount=150000.0,
                initial_working_capital=50000.0,
                allow_negative_tax_shield=False,
                price_basis="nominal",
                inflation_rate=0.045,
                revenue_growth_rate=0.04,
                cost_inflation_rate=0.05,
                tax_rate=0.25,
                depreciation_method="straight_line",
                depreciable_base=2850000.0,
                useful_life_years=5,
                wdv_rate=0.40,
                working_capital_pct_of_savings=0.05,
                recover_working_capital_at_end=True,
            ),
        ),
        wacc=WaccInput(
            risk_free_rate=0.07,
            beta=1.10,
            equity_risk_premium=0.065,
            size_or_specific_premium=0.005,
            pre_tax_cost_of_debt=0.09,
            tax_rate=0.25,
            equity_weight=0.70,
            debt_weight=0.30,
            project_risk_adjustment=0.0,
        ),
        scenarios=[
            ScenarioItemInput(
                name="Pessimistic",
                probability=0.25,
                annual_gross_savings=950000.0,
                savings_realization_pct=0.75,
                implementation_delay_months=6,
                notes="Delayed deployment and 75% cash realization.",
            ),
            ScenarioItemInput(
                name="Base",
                probability=0.50,
                annual_gross_savings=1200000.0,
                savings_realization_pct=0.85,
                implementation_delay_months=3,
                notes="Expected Mode B operating ramp.",
            ),
            ScenarioItemInput(
                name="Optimistic",
                probability=0.25,
                annual_gross_savings=1400000.0,
                savings_realization_pct=0.95,
                implementation_delay_months=1,
                notes="Rapid onboarding with 95% cash savings realization.",
            ),
        ],
    )

    alt_cloud = BenchmarkSeedSpec(
        code="BENCH-ALT-CLOUD",
        is_locked=False,
        project=ProjectCreate(
            name="Pricing Rules Engine — Modular Cloud SaaS Option",
            code="BENCH-ALT-CLOUD",
            category="SaaS Modernization",
            description=(
                "Lower-outlay modular cloud SaaS pricing engine alternative for mutually "
                "exclusive scale-disparity and NPV-vs-IRR comparison in a hypothetical "
                "financial services organization."
            ),
            organization_label="Hypothetical Financial Services Organization",
            is_hypothetical=True,
            is_benchmark=True,
            tags=["alternative", "comparison", "saas", "hypothetical"],
            assumptions=ProjectAssumptions(
                mode="mode_a_direct",
                currency="INR",
                horizon_years=5,
                initial_outlay=1200000.0,
                one_time_implementation_cost_y0=0.0,
                discount_rate=0.12,
                reinvestment_rate=0.12,
                finance_rate=0.12,
                annual_gross_savings=700000.0,
                annual_operating_cost=320000.0,
                residual_value=0.0,
            ),
        ),
        wacc=WaccInput(
            risk_free_rate=0.07,
            beta=1.05,
            equity_risk_premium=0.065,
            size_or_specific_premium=0.0,
            pre_tax_cost_of_debt=0.09,
            tax_rate=0.25,
            equity_weight=0.75,
            debt_weight=0.25,
            project_risk_adjustment=0.0005,
        ),
        scenarios=[
            ScenarioItemInput(
                name="Pessimistic",
                probability=0.25,
                annual_gross_savings=550000.0,
                notes="Slower adoption of modular SaaS pricing rules.",
            ),
            ScenarioItemInput(
                name="Base",
                probability=0.50,
                annual_gross_savings=700000.0,
                notes="Baseline cloud subscription operating case.",
            ),
            ScenarioItemInput(
                name="Optimistic",
                probability=0.25,
                annual_gross_savings=850000.0,
                notes="Expanded multi-desk pricing coverage.",
            ),
        ],
    )

    return [simplified, detailed_mode_b, alt_cloud]
