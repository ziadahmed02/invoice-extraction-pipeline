"""Validation: the part that earns trust.

Extraction is probabilistic; arithmetic is not. Every invoice is checked
deterministically before a human ever sees it:

- line items multiply out (qty x unit price = amount)
- line items sum to the stated subtotal
- subtotal + tax = stated total
- required fields present, total positive
- duplicates (same vendor + invoice number, or same vendor + total + date)
- low extractor confidence is surfaced, not hidden

Errors block auto-approval; warnings ride along to the reviewer.
"""
from __future__ import annotations

from decimal import Decimal

from .models import Invoice, Issue, ValidationResult

TOLERANCE = Decimal("0.01")
LOW_CONFIDENCE = 0.8


def validate(invoice: Invoice, seen: list[Invoice] | None = None) -> ValidationResult:
    issues: list[Issue] = []
    inv = invoice

    for field_name in ("vendor", "invoice_number", "invoice_date"):
        if not getattr(inv, field_name):
            issues.append(Issue("MISSING_FIELD", "error",
                                f"{field_name} is missing"))
    if not inv.line_items:
        issues.append(Issue("NO_LINE_ITEMS", "error", "no line items extracted"))

    for li in inv.line_items:
        expected = (li.quantity * li.unit_price).quantize(Decimal("0.01"))
        if abs(expected - li.amount) > TOLERANCE:
            issues.append(Issue(
                "LINE_MATH_MISMATCH", "error",
                f"'{li.description}': qty {li.quantity} x unit {li.unit_price} "
                f"= {expected}, invoice says {li.amount}"))

    if inv.subtotal is not None and inv.line_items:
        if abs(inv.computed_subtotal - inv.subtotal) > TOLERANCE:
            issues.append(Issue(
                "SUBTOTAL_MISMATCH", "error",
                f"line items sum to {inv.computed_subtotal}, "
                f"invoice subtotal is {inv.subtotal}"))

    if inv.total is not None:
        if inv.total <= 0:
            issues.append(Issue("NONPOSITIVE_TOTAL", "error",
                                f"total is {inv.total}"))
        if inv.subtotal is not None:
            expected_total = inv.subtotal + (inv.tax or Decimal("0"))
            if abs(expected_total - inv.total) > TOLERANCE:
                issues.append(Issue(
                    "TOTAL_MISMATCH", "error",
                    f"subtotal {inv.subtotal} + tax {inv.tax or 0} "
                    f"= {expected_total}, invoice total is {inv.total}"))
    else:
        issues.append(Issue("MISSING_TOTAL", "error", "total is missing"))

    if inv.confidence < LOW_CONFIDENCE:
        issues.append(Issue("LOW_CONFIDENCE", "warning",
                            f"extractor confidence {inv.confidence:.2f}"))

    for other in seen or []:
        if other is inv:
            continue
        same_number = (other.vendor.lower() == inv.vendor.lower()
                       and inv.invoice_number
                       and other.invoice_number == inv.invoice_number)
        same_amount = (other.vendor.lower() == inv.vendor.lower()
                       and inv.total is not None and other.total == inv.total
                       and other.invoice_date == inv.invoice_date)
        if same_number:
            issues.append(Issue(
                "DUPLICATE_INVOICE", "error",
                f"same vendor + invoice number as {other.source or 'earlier invoice'}"))
            break
        if same_amount:
            issues.append(Issue(
                "POSSIBLE_DUPLICATE", "warning",
                f"same vendor, total and date as {other.source or 'earlier invoice'}"))
            break

    return ValidationResult(invoice=inv, issues=issues)
