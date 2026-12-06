"""Cash flow modeling engine for CapitalLens (Mode A Direct & Mode B Detailed FCF)."""

from __future__ import annotations

from app.finance.types import (
    CashFlowMode,
    CashFlowPeriodRow,
    CashFlowScheduleResult,
    CurrencyCode,
    DepreciationMethod,
    DomainValidationError,
    PriceBasis,
    ProjectAssumptions,
    YearOverride,
    ensure_finite,
    ensure_non_negative,
    ensure_rate_gt_minus_one,
    format_inr,
)


def validate_project_assumptions(
    assumptions: ProjectAssumptions,
) -> tuple[CashFlowMode, CurrencyCode, PriceBasis, DepreciationMethod, dict[int, YearOverride]]:
    """Validate project assumptions and return normalized enums and period override lookup."""
    try:
        mode = CashFlowMode(assumptions.mode)
    except ValueError as exc:
        raise DomainValidationError(
            f"Unsupported cash flow mode: {assumptions.mode}",
            field_name="assumptions.mode",
        ) from exc

    try:
        currency = CurrencyCode(assumptions.currency)
    except ValueError as exc:
        raise DomainValidationError(
            f"Unsupported currency code: {assumptions.currency}",
            field_name="assumptions.currency",
        ) from exc

    try:
        price_basis = PriceBasis(assumptions.price_basis)
    except ValueError as exc:
        raise DomainValidationError(
            f"Unsupported price basis: {assumptions.price_basis}",
            field_name="assumptions.price_basis",
        ) from exc

    try:
        dep_method = DepreciationMethod(assumptions.depreciation_method)
    except ValueError as exc:
        raise DomainValidationError(
            f"Unsupported depreciation method: {assumptions.depreciation_method}",
            field_name="assumptions.depreciation_method",
        ) from exc

    if isinstance(assumptions.horizon_years, bool) or not isinstance(
        assumptions.horizon_years, int
    ):
        raise DomainValidationError(
            "horizon_years must be an integer >= 1.",
            field_name="assumptions.horizon_years",
        )
    if assumptions.horizon_years < 1 or assumptions.horizon_years > 100:
        raise DomainValidationError(
            f"horizon_years must be between 1 and 100 (received {assumptions.horizon_years}).",
            field_name="assumptions.horizon_years",
        )

    ensure_non_negative(assumptions.initial_outlay, "assumptions.initial_outlay")
    ensure_non_negative(
        assumptions.one_time_implementation_cost_y0,
        "assumptions.one_time_implementation_cost_y0",
    )
    ensure_non_negative(assumptions.software_license_cost, "assumptions.software_license_cost")
    ensure_non_negative(assumptions.infrastructure_cost, "assumptions.infrastructure_cost")
    ensure_non_negative(assumptions.implementation_cost, "assumptions.implementation_cost")
    ensure_non_negative(assumptions.training_cost, "assumptions.training_cost")

    ensure_rate_gt_minus_one(assumptions.discount_rate, "assumptions.discount_rate")
    if assumptions.reinvestment_rate is not None:
        ensure_rate_gt_minus_one(assumptions.reinvestment_rate, "assumptions.reinvestment_rate")
    if assumptions.finance_rate is not None:
        ensure_rate_gt_minus_one(assumptions.finance_rate, "assumptions.finance_rate")

    ensure_finite(assumptions.annual_gross_savings, "assumptions.annual_gross_savings")
    ensure_finite(assumptions.annual_operating_cost, "assumptions.annual_operating_cost")
    ensure_finite(assumptions.residual_value, "assumptions.residual_value")

    if mode == CashFlowMode.MODE_B_DETAILED_FCF:
        ensure_finite(
            assumptions.additional_annual_revenue, "assumptions.additional_annual_revenue"
        )
        ensure_non_negative(
            assumptions.savings_realization_pct, "assumptions.savings_realization_pct"
        )
        if (
            isinstance(assumptions.implementation_delay_months, bool)
            or not isinstance(assumptions.implementation_delay_months, int)
            or not (0 <= assumptions.implementation_delay_months <= 24)
        ):
            raise DomainValidationError(
                "implementation_delay_months must be an integer between 0 and 24.",
                field_name="assumptions.implementation_delay_months",
            )
        if assumptions.replacement_capex_year is not None:
            if (
                isinstance(assumptions.replacement_capex_year, bool)
                or not isinstance(assumptions.replacement_capex_year, int)
                or not (1 <= assumptions.replacement_capex_year <= assumptions.horizon_years)
            ):
                raise DomainValidationError(
                    f"replacement_capex_year must be between 1 and {assumptions.horizon_years}.",
                    field_name="assumptions.replacement_capex_year",
                )
        ensure_non_negative(
            assumptions.replacement_capex_amount, "assumptions.replacement_capex_amount"
        )
        ensure_non_negative(
            assumptions.initial_working_capital, "assumptions.initial_working_capital"
        )
        ensure_rate_gt_minus_one(assumptions.inflation_rate, "assumptions.inflation_rate")
        ensure_rate_gt_minus_one(assumptions.revenue_growth_rate, "assumptions.revenue_growth_rate")
        ensure_rate_gt_minus_one(assumptions.cost_inflation_rate, "assumptions.cost_inflation_rate")

        tax_rate = ensure_finite(assumptions.tax_rate, "assumptions.tax_rate")
        if not (0.0 <= tax_rate <= 1.0):
            raise DomainValidationError(
                "tax_rate must be between 0.0 and 1.0.",
                field_name="assumptions.tax_rate",
            )
        if assumptions.depreciable_base is not None:
            ensure_non_negative(assumptions.depreciable_base, "assumptions.depreciable_base")
        if assumptions.useful_life_years is not None:
            if (
                isinstance(assumptions.useful_life_years, bool)
                or not isinstance(assumptions.useful_life_years, int)
                or assumptions.useful_life_years < 1
            ):
                raise DomainValidationError(
                    "useful_life_years must be an integer >= 1.",
                    field_name="assumptions.useful_life_years",
                )
        if dep_method == DepreciationMethod.WDV:
            wdv = ensure_finite(assumptions.wdv_rate, "assumptions.wdv_rate")
            if not (0.0 < wdv < 1.0):
                raise DomainValidationError(
                    "wdv_rate must be strictly between 0.0 and 1.0 when using WDV depreciation.",
                    field_name="assumptions.wdv_rate",
                )
        ensure_non_negative(
            assumptions.working_capital_pct_of_savings,
            "assumptions.working_capital_pct_of_savings",
        )

    override_map: dict[int, YearOverride] = {}
    for idx, ov in enumerate(assumptions.annual_overrides):
        if isinstance(ov.period, bool) or not isinstance(ov.period, int):
            raise DomainValidationError(
                f"annual_overrides[{idx}].period must be an integer.",
                field_name=f"assumptions.annual_overrides[{idx}].period",
            )
        if not (0 <= ov.period <= assumptions.horizon_years):
            raise DomainValidationError(
                f"Override period {ov.period} is outside 0..{assumptions.horizon_years}.",
                field_name=f"assumptions.annual_overrides[{idx}].period",
            )
        if ov.period in override_map:
            raise DomainValidationError(
                f"Duplicate override for period {ov.period}.",
                field_name=f"assumptions.annual_overrides[{idx}].period",
            )
        for attr in (
            "gross_benefit",
            "operating_cost",
            "capex_outflow",
            "delta_working_capital",
            "one_off_adjustment",
            "direct_net_cash_flow",
        ):
            val = getattr(ov, attr)
            if val is not None:
                ensure_finite(val, f"assumptions.annual_overrides[{idx}].{attr}")
        override_map[ov.period] = ov

    return mode, currency, price_basis, dep_method, override_map


def _check_y0_breakdown_warnings(assumptions: ProjectAssumptions, warnings: list[str]) -> float:
    """Compute Year 0 CapEx component breakdown sum and warn if it diverges from initial_outlay."""
    breakdown_total = (
        float(assumptions.software_license_cost)
        + float(assumptions.infrastructure_cost)
        + float(assumptions.implementation_cost)
        + float(assumptions.training_cost)
    )
    if breakdown_total > 0.0 and abs(breakdown_total - assumptions.initial_outlay) > 1e-2:
        warnings.append(
            "Year 0 CapEx breakdown components sum to "
            f"{format_inr(breakdown_total)}, whereas canonical initial_outlay is "
            f"{format_inr(assumptions.initial_outlay)}; canonical initial_outlay is used "
            "without double-counting."
        )
    return breakdown_total


def _build_mode_a_rows(
    assumptions: ProjectAssumptions,
    override_map: dict[int, YearOverride],
    warnings: list[str],
) -> tuple[list[CashFlowPeriodRow], float]:
    """Build Year 0..N cash flow rows for Mode A Direct (no tax, dep, inflation, or NWC)."""
    r = float(assumptions.discount_rate)
    rows: list[CashFlowPeriodRow] = []
    cum_cf = 0.0
    cum_pv = 0.0

    for period in range(assumptions.horizon_years + 1):
        ov = override_map.get(period)
        if period == 0:
            gross_benefit = ov.gross_benefit if ov and ov.gross_benefit is not None else 0.0
            operating_cost = ov.operating_cost if ov and ov.operating_cost is not None else 0.0
            default_capex = float(assumptions.initial_outlay) + float(
                assumptions.one_time_implementation_cost_y0
            )
            capex_outflow = (
                ov.capex_outflow if ov and ov.capex_outflow is not None else default_capex
            )
            delta_wc = (
                ov.delta_working_capital if ov and ov.delta_working_capital is not None else 0.0
            )
            terminal_value = 0.0
        else:
            gross_benefit = (
                ov.gross_benefit
                if ov and ov.gross_benefit is not None
                else float(assumptions.annual_gross_savings)
            )
            operating_cost = (
                ov.operating_cost
                if ov and ov.operating_cost is not None
                else float(assumptions.annual_operating_cost)
            )
            capex_outflow = ov.capex_outflow if ov and ov.capex_outflow is not None else 0.0
            delta_wc = (
                ov.delta_working_capital if ov and ov.delta_working_capital is not None else 0.0
            )
            terminal_value = (
                float(assumptions.residual_value) if period == assumptions.horizon_years else 0.0
            )

        ebitda = float(gross_benefit) - float(operating_cost)
        ebit = ebitda
        nopat = ebit
        one_off = ov.one_off_adjustment if ov and ov.one_off_adjustment is not None else 0.0

        net_cf = (
            float(gross_benefit)
            - float(operating_cost)
            - float(capex_outflow)
            - float(delta_wc)
            + float(terminal_value)
            + float(one_off)
        )
        if ov and ov.direct_net_cash_flow is not None:
            net_cf = float(ov.direct_net_cash_flow)
            if (
                ov.gross_benefit is None
                and ov.operating_cost is None
                and ov.capex_outflow is None
                and period > 0
            ):
                gross_benefit = 0.0
                operating_cost = 0.0
                ebitda = 0.0
                ebit = 0.0
                nopat = 0.0
                terminal_value = 0.0

        discount_factor = 1.0 / ((1.0 + r) ** period)
        pv = net_cf * discount_factor
        cum_cf += net_cf
        cum_pv += pv

        rows.append(
            CashFlowPeriodRow(
                period=period,
                label=f"Year {period}",
                gross_benefit=float(gross_benefit),
                operating_cost=float(operating_cost),
                ebitda=float(ebitda),
                depreciation=0.0,
                ebit=float(ebit),
                tax=0.0,
                nopat=float(nopat),
                capex_outflow=float(capex_outflow),
                delta_working_capital=float(delta_wc),
                terminal_value=float(terminal_value),
                net_cash_flow=float(net_cf),
                discount_factor=float(discount_factor),
                present_value=float(pv),
                cumulative_cash_flow=float(cum_cf),
                cumulative_present_value=float(cum_pv),
            )
        )

    if any(row.period > 0 and row.capex_outflow > 0.0 for row in rows):
        warnings.append("Mode A schedule includes CapEx outflows beyond Year 0.")

    return rows, r


def _build_mode_b_rows(
    assumptions: ProjectAssumptions,
    price_basis: PriceBasis,
    dep_method: DepreciationMethod,
    override_map: dict[int, YearOverride],
    warnings: list[str],
) -> tuple[list[CashFlowPeriodRow], float, float]:
    """Build Year 0..N incremental unlevered FCF rows for Mode B Detailed FCF."""
    if price_basis == PriceBasis.REAL:
        eff_r = (1.0 + float(assumptions.discount_rate)) / (
            1.0 + float(assumptions.inflation_rate)
        ) - 1.0
        if eff_r <= -1.0:
            raise DomainValidationError(
                "Fisher real discount rate ((1 + discount_rate) / (1 + inflation_rate) - 1) "
                "must be greater than -1.0.",
                field_name="assumptions.discount_rate",
            )
        if (
            abs(assumptions.revenue_growth_rate) > 1e-12
            or abs(assumptions.cost_inflation_rate) > 1e-12
        ):
            warnings.append(
                "price_basis is 'real': nominal escalation rates (revenue_growth_rate / "
                "cost_inflation_rate) are not applied so constant-price cash flows align with "
                "Fisher real discounting."
            )
        if abs(assumptions.inflation_rate) <= 1e-12:
            warnings.append(
                "price_basis is 'real' with inflation_rate = 0%; Fisher real discount rate "
                "equals nominal discount_rate."
            )
    else:
        eff_r = float(assumptions.discount_rate)
        if (
            assumptions.inflation_rate > 1e-12
            and abs(assumptions.revenue_growth_rate) <= 1e-12
            and abs(assumptions.cost_inflation_rate) <= 1e-12
        ):
            warnings.append(
                "price_basis is 'nominal' with inflation_rate > 0%, while revenue_growth_rate "
                "and cost_inflation_rate are 0%; verify nominal cash flows are not unadjusted "
                "real figures."
            )

    if assumptions.implementation_delay_months > 0:
        y1_frac = max(0.0, min(12.0, 12.0 - assumptions.implementation_delay_months)) / 12.0
        y2_frac = max(0.0, min(12.0, 24.0 - assumptions.implementation_delay_months)) / 12.0
        warnings.append(
            f"Implementation delay of {assumptions.implementation_delay_months} month(s) prorates "
            f"gross benefits (Year 1: {y1_frac:.1%}, Year 2: {y2_frac:.1%}) while fixed "
            "annual operating expenses continue full-year."
        )

    dep_base = (
        float(assumptions.depreciable_base)
        if assumptions.depreciable_base is not None
        else float(assumptions.initial_outlay)
    )
    useful_life = (
        int(assumptions.useful_life_years)
        if assumptions.useful_life_years is not None
        else int(assumptions.horizon_years)
    )

    book_value = dep_base
    repl_sl_annual = 0.0
    repl_book_value = 0.0
    cumulative_nwc = 0.0
    rows: list[CashFlowPeriodRow] = []
    cum_cf = 0.0
    cum_pv = 0.0

    for period in range(assumptions.horizon_years + 1):
        ov = override_map.get(period)
        if period == 0:
            gross_benefit = ov.gross_benefit if ov and ov.gross_benefit is not None else 0.0
            operating_cost = ov.operating_cost if ov and ov.operating_cost is not None else 0.0
            ebitda = float(gross_benefit) - float(operating_cost)
            depreciation = 0.0
            ebit = ebitda
            tax = (
                ebit * float(assumptions.tax_rate)
                if assumptions.allow_negative_tax_shield
                else max(0.0, ebit * float(assumptions.tax_rate))
            )
            nopat = ebit - tax
            default_capex = float(assumptions.initial_outlay) + float(
                assumptions.one_time_implementation_cost_y0
            )
            capex_outflow = (
                ov.capex_outflow if ov and ov.capex_outflow is not None else default_capex
            )
            if ov and ov.delta_working_capital is not None:
                delta_wc = float(ov.delta_working_capital)
            else:
                delta_wc = float(assumptions.initial_working_capital)
            cumulative_nwc += delta_wc
            terminal_value = 0.0
            one_off = ov.one_off_adjustment if ov and ov.one_off_adjustment is not None else 0.0
            net_cf = (
                (nopat + depreciation)
                - float(capex_outflow)
                - float(delta_wc)
                + terminal_value
                + float(one_off)
            )
        else:
            if price_basis == PriceBasis.REAL:
                benefit_esc = 1.0
                cost_esc = 1.0
            else:
                benefit_esc = (1.0 + float(assumptions.revenue_growth_rate)) ** (period - 1)
                cost_esc = (1.0 + float(assumptions.cost_inflation_rate)) ** (period - 1)

            active_fraction = (
                max(0.0, min(12.0, 12.0 * period - assumptions.implementation_delay_months)) / 12.0
            )
            default_benefit = (
                (
                    float(assumptions.annual_gross_savings)
                    * float(assumptions.savings_realization_pct)
                    + float(assumptions.additional_annual_revenue)
                )
                * benefit_esc
                * active_fraction
            )
            default_opex = float(assumptions.annual_operating_cost) * cost_esc

            gross_benefit = (
                ov.gross_benefit if ov and ov.gross_benefit is not None else default_benefit
            )
            operating_cost = (
                ov.operating_cost if ov and ov.operating_cost is not None else default_opex
            )

            default_repl_capex = (
                float(assumptions.replacement_capex_amount)
                if assumptions.replacement_capex_year == period
                else 0.0
            )
            capex_outflow = (
                ov.capex_outflow if ov and ov.capex_outflow is not None else default_repl_capex
            )

            # Depreciation on initial depreciable base + replacement CapEx placed in service
            if (
                assumptions.replacement_capex_year == period
                and assumptions.replacement_capex_amount > 0.0
            ):
                repl_amt = float(assumptions.replacement_capex_amount)
                repl_book_value += repl_amt
                if dep_method == DepreciationMethod.STRAIGHT_LINE:
                    remaining_periods = max(1, assumptions.horizon_years - period + 1)
                    repl_sl_annual = repl_amt / remaining_periods

            if dep_method == DepreciationMethod.STRAIGHT_LINE:
                base_dep = (dep_base / useful_life) if period <= useful_life else 0.0
                base_dep = min(base_dep, book_value)
                book_value -= base_dep
                repl_dep = min(repl_sl_annual, repl_book_value) if repl_book_value > 0.0 else 0.0
                repl_book_value -= repl_dep
                depreciation = base_dep + repl_dep
            else:
                base_dep = (
                    (book_value * float(assumptions.wdv_rate)) if period <= useful_life else 0.0
                )
                book_value -= base_dep
                repl_dep = repl_book_value * float(assumptions.wdv_rate)
                repl_book_value -= repl_dep
                depreciation = base_dep + repl_dep

            ebitda = float(gross_benefit) - float(operating_cost)
            ebit = ebitda - float(depreciation)
            tax = (
                ebit * float(assumptions.tax_rate)
                if assumptions.allow_negative_tax_shield
                else max(0.0, ebit * float(assumptions.tax_rate))
            )
            nopat = ebit - tax

            if ov and ov.delta_working_capital is not None:
                delta_wc = float(ov.delta_working_capital)
                cumulative_nwc += delta_wc
            elif period == assumptions.horizon_years and assumptions.recover_working_capital_at_end:
                delta_wc = -cumulative_nwc
                cumulative_nwc = 0.0
            else:
                target_nwc = float(assumptions.initial_working_capital) + float(
                    assumptions.working_capital_pct_of_savings
                ) * float(gross_benefit)
                delta_wc = target_nwc - cumulative_nwc
                cumulative_nwc = target_nwc

            if period == assumptions.horizon_years:
                ending_bv = book_value + repl_book_value
                gain_or_loss = float(assumptions.residual_value) - ending_bv
                salvage_tax = gain_or_loss * float(assumptions.tax_rate)
                terminal_value = float(assumptions.residual_value) - salvage_tax
            else:
                terminal_value = 0.0

            one_off = ov.one_off_adjustment if ov and ov.one_off_adjustment is not None else 0.0
            ocf = nopat + float(depreciation)
            net_cf = ocf - float(capex_outflow) - float(delta_wc) + terminal_value + float(one_off)

        if ov and ov.direct_net_cash_flow is not None:
            net_cf = float(ov.direct_net_cash_flow)
            warnings.append(
                f"Year {period} direct_net_cash_flow override replaced computed Mode B FCF."
            )

        discount_factor = 1.0 / ((1.0 + eff_r) ** period)
        pv = net_cf * discount_factor
        cum_cf += net_cf
        cum_pv += pv

        rows.append(
            CashFlowPeriodRow(
                period=period,
                label=f"Year {period}",
                gross_benefit=float(gross_benefit),
                operating_cost=float(operating_cost),
                ebitda=float(ebitda),
                depreciation=float(depreciation),
                ebit=float(ebit),
                tax=float(tax),
                nopat=float(nopat),
                capex_outflow=float(capex_outflow),
                delta_working_capital=float(delta_wc),
                terminal_value=float(terminal_value),
                net_cash_flow=float(net_cf),
                discount_factor=float(discount_factor),
                present_value=float(pv),
                cumulative_cash_flow=float(cum_cf),
                cumulative_present_value=float(cum_pv),
            )
        )

    ending_bv_total = book_value + repl_book_value
    return rows, eff_r, ending_bv_total


def build_cash_flow_schedule(assumptions: ProjectAssumptions) -> CashFlowScheduleResult:
    """Construct Year 0..N cash flow schedule according to Mode A or Mode B rules."""
    mode, currency, price_basis, dep_method, override_map = validate_project_assumptions(
        assumptions
    )
    warnings: list[str] = []
    breakdown_total = _check_y0_breakdown_warnings(assumptions, warnings)

    if mode == CashFlowMode.MODE_A_DIRECT:
        rows, eff_r = _build_mode_a_rows(assumptions, override_map, warnings)
        ending_bv = 0.0
    else:
        rows, eff_r, ending_bv = _build_mode_b_rows(
            assumptions,
            price_basis,
            dep_method,
            override_map,
            warnings,
        )

    return CashFlowScheduleResult(
        mode=mode,
        currency=currency,
        nominal_discount_rate=float(assumptions.discount_rate),
        effective_discount_rate=float(eff_r),
        price_basis=price_basis,
        rows=rows,
        warnings=warnings,
        ending_book_value=float(ending_bv),
        breakdown_total=float(breakdown_total),
    )
