"""Deterministic financial, currency (including INR lakh/crore), pricing, GST, and ROI calculators."""

from __future__ import annotations

from datetime import date, timedelta

from app.schemas import ROIInputs
from app.tools.document_generator.schemas import (
    DocumentROIInputs,
    DocumentROISummary,
    PaymentMilestone,
    PricingBreakdown,
    PricingInput,
    PricingLineCalculated,
)
from app.tools.roi.calculator import ROICalculator

_CURRENCY_SYMBOLS = {
    "INR": "INR ",
    "USD": "$",
    "EUR": "EUR ",
    "GBP": "GBP ",
}


def format_indian_number(value: float, decimals: int = 2) -> str:
    """Format a number using Indian lakh/crore grouping (3-2-2)."""
    sign = "-" if value < 0 else ""
    abs_val = abs(value)
    rounded = f"{abs_val:.{decimals}f}"
    if "." in rounded:
        int_part, dec_part = rounded.split(".", 1)
        dec_suffix = f".{dec_part}"
    else:
        int_part = rounded
        dec_suffix = ""

    if len(int_part) <= 3:
        grouped = int_part
    else:
        last_three = int_part[-3:]
        rest = int_part[:-3]
        groups: list[str] = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        grouped = ",".join(groups) + "," + last_three
    return f"{sign}{grouped}{dec_suffix}"


def format_currency(amount: float, currency: str = "INR", decimals: int = 2) -> str:
    """Format monetary values consistently; INR uses Indian lakh/crore grouping."""
    cur = (currency or "INR").strip().upper()
    if cur == "INR":
        return f"INR {format_indian_number(amount, decimals=decimals)}"
    prefix = _CURRENCY_SYMBOLS.get(cur, f"{cur} ")
    if prefix in {"$"}:
        sign = "-" if amount < 0 else ""
        return f"{sign}{prefix}{abs(amount):,.{decimals}f}"
    sign = "-" if amount < 0 else ""
    return f"{sign}{prefix}{abs(amount):,.{decimals}f}"


def calculate_pricing(pricing_input: PricingInput) -> PricingBreakdown:
    """Deterministically calculate line totals, discount, GST, grand total, and payment schedule."""
    currency = pricing_input.currency.upper()
    calculated_items: list[PricingLineCalculated] = []
    subtotal_raw = 0.0

    for item in pricing_input.line_items:
        line_total = round(float(item.qty) * float(item.unit_price), 2)
        subtotal_raw += line_total
        calculated_items.append(
            PricingLineCalculated(
                name=item.name,
                qty=item.qty,
                unit=item.unit,
                unit_price=round(float(item.unit_price), 2),
                line_total=line_total,
                unit_price_formatted=format_currency(item.unit_price, currency),
                line_total_formatted=format_currency(line_total, currency),
            )
        )

    subtotal = round(subtotal_raw, 2)
    discount_pct = round(float(pricing_input.discount_percent), 2)
    discount_amount = round(subtotal * (discount_pct / 100.0), 2)
    taxable_amount = round(subtotal - discount_amount, 2)
    gst_pct = round(float(pricing_input.gst_percent), 2)
    gst_amount = round(taxable_amount * (gst_pct / 100.0), 2)
    grand_total = round(taxable_amount + gst_amount, 2)

    # 40% / 30% / 30% milestone schedule; absorb rounding delta on final milestone so sum == grand_total
    p1 = round(grand_total * 0.40, 2)
    p2 = round(grand_total * 0.30, 2)
    p3 = round(grand_total - p1 - p2, 2)

    schedule = [
        PaymentMilestone(
            milestone="Milestone 1: Kickoff & Provisioning",
            trigger="Upon proposal acceptance and agreement execution",
            percentage=40.0,
            amount=p1,
            amount_formatted=format_currency(p1, currency),
        ),
        PaymentMilestone(
            milestone="Milestone 2: Integration & UAT Sign-Off",
            trigger="Upon completion of CRM/data integration and UAT validation",
            percentage=30.0,
            amount=p2,
            amount_formatted=format_currency(p2, currency),
        ),
        PaymentMilestone(
            milestone="Milestone 3: Production Go-Live",
            trigger="Upon team enablement and production launch sign-off",
            percentage=30.0,
            amount=p3,
            amount_formatted=format_currency(p3, currency),
        ),
    ]

    return PricingBreakdown(
        currency=currency,
        line_items=calculated_items,
        subtotal=subtotal,
        discount_percent=discount_pct,
        discount_amount=discount_amount,
        taxable_amount=taxable_amount,
        gst_percent=gst_pct,
        gst_amount=gst_amount,
        grand_total=grand_total,
        subtotal_formatted=format_currency(subtotal, currency),
        discount_amount_formatted=format_currency(discount_amount, currency),
        taxable_amount_formatted=format_currency(taxable_amount, currency),
        gst_amount_formatted=format_currency(gst_amount, currency),
        grand_total_formatted=format_currency(grand_total, currency),
        payment_schedule=schedule,
    )


def calculate_roi(
    roi_inputs: DocumentROIInputs,
    pricing: PricingBreakdown,
) -> DocumentROISummary:
    """Compute deterministic ROI and 12/24/36-month cashflow using ROICalculator conventions."""
    currency = pricing.currency
    current_cost = round(float(roi_inputs.current_cost), 2)
    annual_savings = round(float(roi_inputs.expected_savings), 2)
    investment = round(float(roi_inputs.investment), 2)
    ongoing = round(float(roi_inputs.ongoing_annual_cost), 2)
    period_months = int(roi_inputs.period_months)

    # Validate via core ROICalculator for consistent platform semantics
    savings_pct = min(0.99, max(0.0001, annual_savings / current_cost))
    years = max(1, round(period_months / 12))
    core_roi = ROICalculator.calculate(
        ROIInputs(
            current_cost=current_cost,
            expected_savings_pct=savings_pct,
            implementation_cost=investment,
            time_period_years=years,
            ongoing_cost=ongoing,
        )
    )
    _ = core_roi

    monthly_savings = round(annual_savings / 12.0, 2)
    monthly_ongoing = ongoing / 12.0
    net_monthly_cashflow = monthly_savings - monthly_ongoing

    if net_monthly_cashflow > 0:
        payback_months: float | None = round(investment / net_monthly_cashflow, 1)
    else:
        payback_months = None

    b12_gross = round(annual_savings * 1.0, 2)
    b24_gross = round(annual_savings * 2.0, 2)
    b36_gross = round(annual_savings * 3.0, 2)

    b12_net = round(b12_gross - investment - (ongoing * 1.0), 2)
    b24_net = round(b24_gross - investment - (ongoing * 2.0), 2)
    b36_net = round(b36_gross - investment - (ongoing * 3.0), 2)

    period_years = period_months / 12.0
    total_period_cost = investment + (ongoing * period_years)
    total_period_savings = annual_savings * period_years
    net_period_benefit = total_period_savings - total_period_cost
    roi_pct = (
        round((net_period_benefit / total_period_cost) * 100.0, 1) if total_period_cost > 0 else 0.0
    )

    payback_display = (
        f"{payback_months:.1f} months" if payback_months is not None else "Beyond analysis horizon"
    )
    formula_note = (
        "Payback (months) = Initial Investment / ((Expected Annual Savings - Ongoing Annual Cost) / 12); "
        f"Net Benefit over {period_months} months = (Annual Savings x {period_years:.1f} yrs) - "
        "(Initial Investment + Ongoing Cost x Years); ROI % = (Net Benefit / Total Cost) x 100."
    )

    return DocumentROISummary(
        currency=currency,
        current_cost=current_cost,
        expected_annual_savings=annual_savings,
        investment=investment,
        ongoing_annual_cost=ongoing,
        period_months=period_months,
        monthly_savings=monthly_savings,
        payback_months=payback_months,
        benefit_12m_gross=b12_gross,
        benefit_24m_gross=b24_gross,
        benefit_36m_gross=b36_gross,
        benefit_12m_net=b12_net,
        benefit_24m_net=b24_net,
        benefit_36m_net=b36_net,
        roi_percentage=roi_pct,
        formula_note=formula_note,
        current_cost_formatted=format_currency(current_cost, currency),
        expected_annual_savings_formatted=format_currency(annual_savings, currency),
        investment_formatted=format_currency(investment, currency),
        payback_display=payback_display,
        benefit_12m_net_formatted=format_currency(b12_net, currency),
        benefit_24m_net_formatted=format_currency(b24_net, currency),
        benefit_36m_net_formatted=format_currency(b36_net, currency),
    )


def calculate_valid_until(proposal_date: date, validity_days: int) -> date:
    """Compute proposal expiration date deterministically."""
    return proposal_date + timedelta(days=validity_days)
