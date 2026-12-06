"""Shared Indian numbering, currency, percentage, and filename formatting helpers."""

from __future__ import annotations

import math
import re

CURRENCY_SYMBOLS: dict[str, str] = {
    "INR": "₹",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
}


def format_indian_number(value: float, decimals: int = 2) -> str:
    """Format a finite non-negative or signed number using Indian lakh/crore grouping."""
    if not math.isfinite(value):
        return "N/A"
    sign = "-" if value < 0 else ""
    abs_val = abs(value)
    fixed = f"{abs_val:.{decimals}f}"
    if "." in fixed:
        integer_part, decimal_part = fixed.split(".", 1)
    else:
        integer_part, decimal_part = fixed, ""

    if len(integer_part) <= 3:
        grouped = integer_part
    else:
        last_three = integer_part[-3:]
        rest = integer_part[:-3]
        groups: list[str] = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        grouped = ",".join(reversed(groups)) + "," + last_three

    if decimals > 0:
        return f"{sign}{grouped}.{decimal_part}"
    return f"{sign}{grouped}"


def format_currency(value: float | None, currency: str = "INR", decimals: int = 2) -> str:
    """Format a monetary amount with minus sign before the currency symbol."""
    if value is None or not math.isfinite(value):
        return "N/A"
    symbol = CURRENCY_SYMBOLS.get(currency, f"{currency} ")
    sign = "-" if value < 0 else ""
    abs_val = abs(value)
    if currency == "INR":
        formatted_num = format_indian_number(abs_val, decimals=decimals)
    else:
        formatted_num = f"{abs_val:,.{decimals}f}"
    return f"{sign}{symbol}{formatted_num}"


def format_pct(value: float | None, decimals: int = 2) -> str:
    """Format a decimal rate (e.g. 0.15238237) as a percentage string ('15.24%')."""
    if value is None or not math.isfinite(value):
        return "N/A"
    return f"{value * 100.0:.{decimals}f}%"


def format_years(value: float | None, decimals: int = 2) -> str:
    """Format payback years cleanly."""
    if value is None or not math.isfinite(value):
        return "Unrecovered"
    return f"{value:.{decimals}f} yrs"


def safe_filename(name: str, fallback: str = "capitallens_export") -> str:
    """Return an ASCII-safe slug suitable for Content-Disposition filenames."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name.strip()).strip("._-")
    return (cleaned[:80] if cleaned else fallback) or fallback


def excel_currency_format(currency: str) -> str:
    """Return an Excel custom number format string for the project's currency."""
    if currency == "INR":
        return "₹#,##,##0.00;-₹#,##,##0.00;₹0.00"
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return f"{symbol}#,##0.00;-{symbol}#,##0.00;{symbol}0.00"
