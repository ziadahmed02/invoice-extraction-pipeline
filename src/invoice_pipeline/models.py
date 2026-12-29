"""Data model. Money is Decimal everywhere — floats and invoices don't mix."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from decimal import Decimal


@dataclass
class LineItem:
    description: str
    quantity: Decimal
    unit_price: Decimal
    amount: Decimal


@dataclass
class Invoice:
    vendor: str
    invoice_number: str
    invoice_date: str
    currency: str = "USD"
    line_items: list[LineItem] = field(default_factory=list)
    subtotal: Decimal | None = None
    tax: Decimal | None = None
    total: Decimal | None = None
    source: str = ""           # filename / document id it came from
    confidence: float = 1.0    # extractor confidence, 0..1

    @property
    def computed_subtotal(self) -> Decimal:
        return sum((li.amount for li in self.line_items), Decimal("0"))

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Issue:
    code: str        # machine-readable, e.g. TOTAL_MISMATCH
    severity: str    # error | warning
    message: str


@dataclass
class ValidationResult:
    invoice: Invoice
    issues: list[Issue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(i.severity == "error" for i in self.issues)
