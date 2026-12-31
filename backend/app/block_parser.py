import re
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel

HEADER = ("doc", "source", "destination")
EDGE = re.compile(r"^[\s\u200b\u200c\u200d\ufeff]+|[\s\u200b\u200c\u200d\ufeff]+$")


class Change(BaseModel):
    source_row: int
    column_name: str
    original_value: str
    cleaned_value: str
    rule_code: str


class Row(BaseModel):
    source_row: int
    original: dict[str, str]
    values: dict[str, str]
    doc: str
    continuation: bool
    row_status: Literal["PASS", "FLAG", "CHECK"] = "PASS"
    doc_decision: Literal["CLEAN_EXPORT", "REJECTED_WHOLE_DOC"] = "CLEAN_EXPORT"
    codes: list[str] = []
    reasons: list[str] = []
    blocked_by: list[int] = []


def parse_date(value: str):
    if not value:
        return "", None
    match = re.fullmatch(r"(\d{1,4})([-/.])(\d{1,2})\2(\d{1,4})", value)
    if not match:
        return value, "INVALID_DATE"
    a, _, b, c = match.groups()
    if len(a) == 4 and len(c) <= 2:
        y, m, d = int(a), int(b), int(c)
    elif len(c) == 4 and len(a) <= 2:
        d, m, y = int(a), int(b), int(c)
        if 0 < d <= 12 and 0 < m <= 12 and d != m:
            return value, "AMBIGUOUS_DATE"
        if m > 12:
            d, m = m, d
    else:
        return value, "INVALID_DATE"
    try:
        return date(y, m, d).isoformat(), None
    except ValueError:
        return value, "INVALID_DATE"


def positive(value: str):
    try:
        qty = Decimal(value)
        return qty.is_finite() and qty > 0 and "_" not in value
    except InvalidOperation:
        return False


def inspect_rows(records, items: dict[str, str]):
    changes = []
    groups = defaultdict(list)
    results = []
    seen = set()
    active_doc = None
    by_digits = defaultdict(list)
    for sku in items:
        if sku.isdecimal():
            by_digits[sku.lstrip("0") or "0"].append(sku)
    for n, original in records:
        values = {}
        date_error = None
        for column, old in original.items():
            value = EDGE.sub("", old)
            rule = "TRIM_WHITESPACE"
            if column == "date":
                normalized, date_error = parse_date(value)
                if normalized != value:
                    rule = "NORMALIZE_ISO_DATE" if value == old else "TRIM_AND_NORMALIZE_DATE"
                    value = normalized
            if value != old:
                changes.append(
                    Change(
                        source_row=n,
                        column_name=column,
                        original_value=old,
                        cleaned_value=value,
                        rule_code=rule,
                    )
                )
            values[column] = value

        filled = sum(bool(values[k]) for k in HEADER)
        errors = []
        if filled == 3:
            active_doc = values["doc"]
            if active_doc in seen:
                errors.append(("DUPLICATE_DOC", "Document number already used"))
            seen.add(active_doc)
            if values["source"] == values["destination"]:
                errors.append(("SAME_WAREHOUSE", "Source and destination match"))
        elif filled:
            active_doc = None
            errors.append(("PARTIAL_HEADER", "Incomplete document header"))
        elif active_doc is None:
            errors.append(("ORPHAN_CONTINUATION", "Continuation without a header"))

        sku = values["sku"]
        if sku not in items:
            matches = by_digits.get(sku.lstrip("0") or "0", []) if sku.isdecimal() else []
            if matches and any(len(key) > len(sku) for key in matches):
                errors.append(("LEADING_ZERO_LOSS", f"SKU {sku} differs from " + ", ".join(matches)))
            else:
                errors.append(("UNKNOWN_SKU", "SKU absent from item master"))
        elif values["uom"] != items[sku]:
            errors.append(("UOM_MISMATCH", "Expected unit " + items[sku]))
        if not positive(values["qty"]):
            errors.append(("INVALID_QTY", "Quantity must be a positive number"))
        if any(v.startswith(("=", "+", "-", "@")) for k, v in values.items() if k != "qty"):
            errors.append(("UNSAFE_CELL", "Unexpected formula prefix"))
        if date_error == "INVALID_DATE":
            errors.append((date_error, "Invalid calendar date"))
        row = Row(
            source_row=n,
            original=original,
            values=values,
            doc=active_doc or values["doc"],
            continuation=filled == 0,
        )
        if errors:
            row.row_status = "FLAG"
        if date_error == "AMBIGUOUS_DATE":
            if not errors:
                row.row_status = "CHECK"
            errors.append((date_error, "Ambiguous date. Supply YYYY-MM-DD"))
        row.codes = [k for k, _ in errors]
        row.reasons = [v for _, v in errors]
        groups[row.doc or ("unassigned", n)].append(row)
        results.append(row)

    for group in groups.values():
        roots = [r.source_row for r in group if r.row_status != "PASS"]
        if roots:
            for row in group:
                row.doc_decision = "REJECTED_WHOLE_DOC"
                # Keep a direct link to the first cause without duplicating every error on every line.
                row.blocked_by = roots[:1]
    return results, changes
