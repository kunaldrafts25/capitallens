"""Security helpers for CSV/Excel formula neutralization and safe cash flow uploads."""

from __future__ import annotations

import csv
import math
import re
import zipfile
from dataclasses import dataclass
from io import BytesIO, StringIO
from pathlib import Path
from typing import Any, Literal

import openpyxl
from fastapi import UploadFile

from app.core.exceptions import (
    PayloadTooLargeError,
    UnsupportedMediaError,
    ValidationDomainError,
)

MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_UPLOAD_ROWS = 200
MAX_XLSX_ZIP_ENTRIES = 500
MAX_XLSX_UNCOMPRESSED_BYTES = 20 * 1024 * 1024  # 20 MB zip-bomb guard

FORMULA_TRIGGER_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_STRICT_NUMBER_RE = re.compile(r"^-?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?$")
_STRICT_INT_RE = re.compile(r"^-?\d+$")

ALLOWED_CSV_CONTENT_TYPES = {
    "",
    "text/csv",
    "application/csv",
    "application/vnd.ms-excel",
    "text/plain",
    "application/octet-stream",
}
ALLOWED_XLSX_CONTENT_TYPES = {
    "",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/zip",
    "application/x-zip-compressed",
    "application/octet-stream",
}

CASHFLOW_NUMERIC_COLUMNS = (
    "gross_benefit",
    "operating_cost",
    "capex_outflow",
    "delta_working_capital",
    "one_off_adjustment",
    "direct_net_cash_flow",
)
CASHFLOW_TEXT_COLUMNS = ("label", "notes")
CASHFLOW_ALL_COLUMNS = ("period", *CASHFLOW_TEXT_COLUMNS, *CASHFLOW_NUMERIC_COLUMNS)


@dataclass(slots=True)
class ParsedCashflowImport:
    """Result of parsing and sanitizing an uploaded CSV/XLSX cash flow file."""

    overrides: list[dict[str, Any]]
    sanitized_cells: int
    sanitized_text_samples: list[dict[str, Any]]
    warnings: list[str]
    rows_parsed: int


def is_formula_like(value: str) -> bool:
    """Return True if a string starts with spreadsheet formula trigger characters."""
    if not value:
        return False
    stripped = value.lstrip(" ")
    return value.startswith(FORMULA_TRIGGER_PREFIXES) or stripped.startswith(
        FORMULA_TRIGGER_PREFIXES
    )


def neutralize_formula_injection(value: str) -> str:
    """Prefix an apostrophe when a string begins with formula trigger characters."""
    if not value or value.startswith("'"):
        return value
    if is_formula_like(value):
        return f"'{value}"
    return value


def sanitize_csv_cell(value: Any) -> Any:
    """Sanitize a cell before CSV serialization (neutralizing string formula payloads)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Non-finite float cannot be exported to CSV.")
        return value
    if isinstance(value, str):
        return neutralize_formula_injection(value)
    return neutralize_formula_injection(str(value))


def sanitize_excel_text(value: str | None) -> str:
    """Sanitize text written to OpenPyXL cells so user strings cannot execute as formulas."""
    if value is None:
        return ""
    return neutralize_formula_injection(value)


def validate_upload_metadata(
    filename: str | None,
    content_type: str | None,
) -> Literal["csv", "xlsx"]:
    """Validate uploaded filename extension and MIME content type."""
    if not filename or "\x00" in filename:
        raise UnsupportedMediaError("Missing or invalid filename.")

    suffix = Path(filename).suffix.lower()
    normalized_mime = (content_type or "").split(";")[0].strip().lower()

    if suffix == ".csv":
        if normalized_mime not in ALLOWED_CSV_CONTENT_TYPES:
            raise UnsupportedMediaError(
                f"Unsupported MIME type '{normalized_mime}' for .csv upload.",
                details=[{"field": "file", "reason": f"Unexpected content-type {normalized_mime}"}],
            )
        return "csv"

    if suffix == ".xlsx":
        if normalized_mime not in ALLOWED_XLSX_CONTENT_TYPES:
            raise UnsupportedMediaError(
                f"Unsupported MIME type '{normalized_mime}' for .xlsx upload.",
                details=[{"field": "file", "reason": f"Unexpected content-type {normalized_mime}"}],
            )
        return "xlsx"

    raise UnsupportedMediaError(
        "Only .csv and .xlsx cash flow files are supported.",
        details=[{"field": "file", "reason": f"Unsupported extension '{suffix or '(none)'}'"}],
    )


async def read_upload_bytes_limited(
    upload_file: UploadFile,
    max_bytes: int = MAX_UPLOAD_BYTES,
) -> bytes:
    """Read an uploaded file incrementally while enforcing the strict byte limit."""
    chunks: list[bytes] = []
    total = 0
    chunk_size = 64 * 1024

    while True:
        chunk = await upload_file.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise PayloadTooLargeError(
                f"Uploaded file exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
                details=[{"field": "file", "reason": f"File size exceeds {max_bytes} bytes"}],
            )
        chunks.append(chunk)

    data = b"".join(chunks)
    if not data:
        raise ValidationDomainError(
            "Uploaded file is empty.",
            code="EMPTY_FILE",
            details=[{"field": "file", "reason": "File contains 0 bytes"}],
        )
    return data


def _parse_strict_finite_float(raw: Any, field: str, row_num: int) -> float | None:
    """Parse a cell strictly as a finite float; reject formulas, NaN/Inf, and invalid text."""
    if raw is None:
        return None
    if isinstance(raw, bool):
        raise ValidationDomainError(
            f"Row {row_num} field '{field}' must be numeric, not boolean.",
            details=[{"field": f"row[{row_num}].{field}", "reason": "Boolean not permitted"}],
        )
    if isinstance(raw, (int, float)):
        val = float(raw)
        if not math.isfinite(val):
            raise ValidationDomainError(
                f"Row {row_num} field '{field}' must be a finite number.",
                details=[{"field": f"row[{row_num}].{field}", "reason": "Non-finite value"}],
            )
        return val

    if isinstance(raw, str):
        if raw.startswith(("\t", "\r")):
            raise ValidationDomainError(
                f"Row {row_num} field '{field}' contains disallowed leading control character.",
                code="FORMULA_INJECTION_DETECTED",
                details=[
                    {
                        "field": f"row[{row_num}].{field}",
                        "reason": "Disallowed formula/control prefix in numeric cell",
                    }
                ],
            )
        text = raw.strip()
        if text == "":
            return None
        if text.startswith(("=", "@", "+")):
            raise ValidationDomainError(
                f"Row {row_num} field '{field}' cannot start with '{text[0]}'.",
                code="FORMULA_INJECTION_DETECTED",
                details=[
                    {
                        "field": f"row[{row_num}].{field}",
                        "reason": "Formula prefix rejected in numeric cell",
                    }
                ],
            )
        if not _STRICT_NUMBER_RE.match(text):
            raise ValidationDomainError(
                f"Row {row_num} field '{field}' has invalid numeric value '{text}'.",
                details=[
                    {
                        "field": f"row[{row_num}].{field}",
                        "reason": f"Expected finite decimal number, got '{text}'",
                    }
                ],
            )
        val = float(text)
        if not math.isfinite(val):
            raise ValidationDomainError(
                f"Row {row_num} field '{field}' must be finite.",
                details=[{"field": f"row[{row_num}].{field}", "reason": "Value overflows to Inf"}],
            )
        return val

    raise ValidationDomainError(
        f"Row {row_num} field '{field}' has unsupported type {type(raw).__name__}.",
        details=[{"field": f"row[{row_num}].{field}", "reason": "Unsupported cell type"}],
    )


def _parse_strict_period(raw: Any, horizon_years: int, row_num: int) -> int:
    """Parse period column as an integer within 0..horizon_years."""
    if raw is None or (isinstance(raw, str) and raw.strip() == ""):
        raise ValidationDomainError(
            f"Row {row_num} is missing required 'period' value.",
            details=[{"field": f"row[{row_num}].period", "reason": "Period is required"}],
        )
    if isinstance(raw, bool):
        raise ValidationDomainError(
            f"Row {row_num} 'period' must be an integer.",
            details=[{"field": f"row[{row_num}].period", "reason": "Boolean not permitted"}],
        )

    period_int: int
    if isinstance(raw, int):
        period_int = raw
    elif isinstance(raw, float):
        if not math.isfinite(raw) or not raw.is_integer():
            raise ValidationDomainError(
                f"Row {row_num} 'period' must be a whole integer.",
                details=[{"field": f"row[{row_num}].period", "reason": f"Got {raw}"}],
            )
        period_int = int(raw)
    elif isinstance(raw, str):
        text = raw.strip()
        if is_formula_like(raw) and not _STRICT_INT_RE.match(text):
            raise ValidationDomainError(
                f"Row {row_num} 'period' contains invalid or formula-like input.",
                code="FORMULA_INJECTION_DETECTED",
                details=[{"field": f"row[{row_num}].period", "reason": "Invalid period token"}],
            )
        if not _STRICT_INT_RE.match(text):
            raise ValidationDomainError(
                f"Row {row_num} 'period' must be an integer, got '{text}'.",
                details=[{"field": f"row[{row_num}].period", "reason": f"Got '{text}'"}],
            )
        period_int = int(text)
    else:
        raise ValidationDomainError(
            f"Row {row_num} 'period' has unsupported type.",
            details=[{"field": f"row[{row_num}].period", "reason": "Unsupported cell type"}],
        )

    if period_int < 0 or period_int > horizon_years:
        raise ValidationDomainError(
            f"Row {row_num} period {period_int} is out of range [0, {horizon_years}].",
            details=[
                {
                    "field": f"row[{row_num}].period",
                    "reason": f"Must be between 0 and {horizon_years}",
                }
            ],
        )
    return period_int


def _normalize_header_name(header: Any) -> str:
    if header is None:
        return ""
    return str(header).strip().lower().replace(" ", "_")


def _rows_to_parsed_import(
    headers_raw: list[Any],
    data_rows: list[tuple[int, list[Any]]],
    horizon_years: int,
) -> ParsedCashflowImport:
    headers = [_normalize_header_name(h) for h in headers_raw]
    if "period" not in headers:
        raise ValidationDomainError(
            "Uploaded file must include a 'period' column.",
            details=[{"field": "period", "reason": "Missing required 'period' header"}],
        )

    present_numeric = [col for col in CASHFLOW_NUMERIC_COLUMNS if col in headers]
    if not present_numeric:
        raise ValidationDomainError(
            "Uploaded file must include at least one cash flow column "
            f"({', '.join(CASHFLOW_NUMERIC_COLUMNS)}).",
            details=[{"field": "headers", "reason": "No cash flow value columns found"}],
        )

    duplicate_headers = [h for h in headers if h and headers.count(h) > 1]
    if duplicate_headers:
        raise ValidationDomainError(
            f"Duplicate column headers found: {', '.join(sorted(set(duplicate_headers)))}.",
            details=[{"field": "headers", "reason": "Duplicate column names"}],
        )

    warnings: list[str] = []
    unknown_cols = [h for h in headers if h and h not in CASHFLOW_ALL_COLUMNS]
    if unknown_cols:
        safe_cols = [neutralize_formula_injection(c) for c in unknown_cols]
        warnings.append(f"Ignored unrecognized columns: {', '.join(safe_cols)}")

    seen_periods: set[int] = set()
    overrides: list[dict[str, Any]] = []
    sanitized_cells = 0
    sanitized_text_samples: list[dict[str, Any]] = []

    for row_num, values in data_rows:
        # Skip completely empty trailing lines
        if all(v is None or (isinstance(v, str) and v.strip() == "") for v in values):
            continue

        row_map: dict[str, Any] = {}
        for idx, col in enumerate(headers):
            if not col:
                continue
            row_map[col] = values[idx] if idx < len(values) else None

        period = _parse_strict_period(row_map.get("period"), horizon_years, row_num)
        if period in seen_periods:
            raise ValidationDomainError(
                f"Duplicate period {period} at row {row_num}.",
                details=[
                    {
                        "field": f"row[{row_num}].period",
                        "reason": f"Period {period} appears more than once",
                    }
                ],
            )
        seen_periods.add(period)

        # Neutralize any text cells (including optional label / notes / ignored text)
        for text_col in (*CASHFLOW_TEXT_COLUMNS, *unknown_cols):
            raw_text = row_map.get(text_col)
            if isinstance(raw_text, str) and raw_text.strip() != "" and is_formula_like(raw_text):
                neutralized = neutralize_formula_injection(raw_text)
                sanitized_cells += 1
                if len(sanitized_text_samples) < 10:
                    sanitized_text_samples.append(
                        {"row": row_num, "column": text_col, "sanitized_value": neutralized}
                    )

        override_entry: dict[str, Any] = {"period": period}
        for num_col in CASHFLOW_NUMERIC_COLUMNS:
            if num_col in row_map:
                override_entry[num_col] = _parse_strict_finite_float(
                    row_map[num_col], num_col, row_num
                )
            else:
                override_entry[num_col] = None

        overrides.append(override_entry)

    if not overrides:
        raise ValidationDomainError(
            "Uploaded file contains no data rows.",
            details=[{"field": "file", "reason": "No cash flow rows found"}],
        )

    if sanitized_cells > 0:
        warnings.append(
            f"Neutralized {sanitized_cells} spreadsheet formula-like text cell(s) "
            "with leading apostrophe."
        )

    overrides.sort(key=lambda item: item["period"])
    return ParsedCashflowImport(
        overrides=overrides,
        sanitized_cells=sanitized_cells,
        sanitized_text_samples=sanitized_text_samples,
        warnings=warnings,
        rows_parsed=len(overrides),
    )


def _parse_csv_bytes(data: bytes, horizon_years: int) -> ParsedCashflowImport:
    if b"\x00" in data:
        raise ValidationDomainError(
            "CSV file contains invalid binary null bytes.",
            details=[{"field": "file", "reason": "Binary bytes detected in CSV"}],
        )
    try:
        decoded = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationDomainError(
            "CSV file must be valid UTF-8 text.",
            details=[{"field": "file", "reason": str(exc)}],
        ) from exc

    reader = csv.reader(StringIO(decoded))
    rows = list(reader)
    if not rows:
        raise ValidationDomainError(
            "CSV file is empty.",
            details=[{"field": "file", "reason": "Missing CSV header row"}],
        )
    if len(rows) - 1 > MAX_UPLOAD_ROWS:
        raise ValidationDomainError(
            f"CSV contains too many rows (max {MAX_UPLOAD_ROWS}).",
            details=[{"field": "file", "reason": f"Row count exceeds {MAX_UPLOAD_ROWS}"}],
        )

    headers = rows[0]
    data_rows = [(idx + 2, row) for idx, row in enumerate(rows[1:])]
    return _rows_to_parsed_import(headers, data_rows, horizon_years)


def _parse_xlsx_bytes(data: bytes, horizon_years: int) -> ParsedCashflowImport:
    if not data.startswith(b"PK\x03\x04"):
        raise ValidationDomainError(
            "Invalid or corrupted .xlsx file signature.",
            details=[{"field": "file", "reason": "Missing ZIP/XLSX magic header"}],
        )

    try:
        with zipfile.ZipFile(BytesIO(data), "r") as zf:
            infos = zf.infolist()
            if len(infos) > MAX_XLSX_ZIP_ENTRIES:
                raise ValidationDomainError(
                    "XLSX archive exceeds allowed internal entry limit.",
                    details=[{"field": "file", "reason": "Too many archive entries"}],
                )
            total_uncompressed = sum(info.file_size for info in infos)
            if total_uncompressed > MAX_XLSX_UNCOMPRESSED_BYTES:
                raise PayloadTooLargeError(
                    "XLSX uncompressed payload exceeds safe safety threshold.",
                    details=[{"field": "file", "reason": "Potential ZIP bomb detected"}],
                )
            for info in infos:
                if info.filename.lower().endswith("vbaproject.bin"):
                    raise ValidationDomainError(
                        "Macro-enabled workbooks (vbaProject.bin) are rejected for security.",
                        code="UNSAFE_WORKBOOK",
                        details=[{"field": "file", "reason": "Embedded VBA macros rejected"}],
                    )
    except zipfile.BadZipFile as exc:
        raise ValidationDomainError(
            "Corrupted or unreadable .xlsx workbook.",
            details=[{"field": "file", "reason": str(exc)}],
        ) from exc

    wb = None
    try:
        wb = openpyxl.load_workbook(BytesIO(data), read_only=True, data_only=True)
        ws = wb.active
        if ws is None:
            raise ValidationDomainError(
                "XLSX workbook has no active worksheet.",
                details=[{"field": "file", "reason": "Missing worksheet"}],
            )
        row_iter = ws.iter_rows(values_only=True)
        try:
            header_tuple = next(row_iter)
        except StopIteration as exc:
            raise ValidationDomainError(
                "XLSX worksheet is empty.",
                details=[{"field": "file", "reason": "Missing header row"}],
            ) from exc

        data_rows: list[tuple[int, list[Any]]] = []
        for idx, row_tuple in enumerate(row_iter, start=2):
            if idx - 1 > MAX_UPLOAD_ROWS:
                raise ValidationDomainError(
                    f"XLSX worksheet exceeds maximum {MAX_UPLOAD_ROWS} data rows.",
                    details=[{"field": "file", "reason": f"Row count exceeds {MAX_UPLOAD_ROWS}"}],
                )
            data_rows.append((idx, list(row_tuple)))

        return _rows_to_parsed_import(list(header_tuple), data_rows, horizon_years)
    except ValidationDomainError:
        raise
    except PayloadTooLargeError:
        raise
    except Exception as exc:
        raise ValidationDomainError(
            "Failed to parse .xlsx workbook safely.",
            details=[{"field": "file", "reason": str(exc)}],
        ) from exc
    finally:
        if wb is not None:
            wb.close()


def parse_cashflows_upload(
    data: bytes,
    file_kind: Literal["csv", "xlsx"],
    horizon_years: int,
) -> ParsedCashflowImport:
    """Safely parse and validate CSV or XLSX cash flow overrides."""
    if file_kind == "csv":
        return _parse_csv_bytes(data, horizon_years)
    return _parse_xlsx_bytes(data, horizon_years)
