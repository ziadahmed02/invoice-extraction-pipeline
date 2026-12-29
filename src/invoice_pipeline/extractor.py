"""Extraction interface.

Production extraction is an LLM call with a strict output schema
(Foodventory used the Claude API to pull supplier-invoice line items).
Agents downstream only depend on the ``Extractor`` protocol, so this repo
ships a deterministic parser for the sample format — tests stay offline and
reproducible, and swapping in a real LLM extractor changes one class.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Protocol

from .models import Invoice, LineItem


class Extractor(Protocol):
    def extract(self, text: str, source: str = "") -> Invoice: ...


def _money(raw: str) -> Decimal:
    return Decimal(raw.replace(",", "").replace("$", "").strip())


class MockExtractor:
    """Deterministic extractor for the sample invoice format:

        VENDOR: Fresh Farms Wholesale
        INVOICE: FF-1042
        DATE: 2026-12-20
        ITEM: Roma tomatoes 40lb | qty 10 | unit 32.50 | amount 325.00
        SUBTOTAL: 325.00
        TAX: 0.00
        TOTAL: 325.00

    Confidence drops when expected fields are missing, mirroring how a real
    extractor reports uncertainty for the approval queue to triage on.
    """

    _FIELD = re.compile(r"^([A-Z]+):\s*(.+)$", re.MULTILINE)
    _ITEM = re.compile(
        r"^ITEM:\s*(.+?)\s*\|\s*qty\s*([\d.]+)\s*\|\s*unit\s*([\d.,]+)\s*"
        r"\|\s*amount\s*([\d.,]+)\s*$", re.MULTILINE)

    def extract(self, text: str, source: str = "") -> Invoice:
        fields = {k: v.strip() for k, v in self._FIELD.findall(text)}
        items = []
        for desc, qty, unit, amount in self._ITEM.findall(text):
            try:
                items.append(LineItem(desc.strip(), Decimal(qty),
                                      _money(unit), _money(amount)))
            except InvalidOperation:
                continue

        def opt_money(key):
            try:
                return _money(fields[key]) if key in fields else None
            except InvalidOperation:
                return None

        expected = ["VENDOR", "INVOICE", "DATE", "SUBTOTAL", "TOTAL"]
        present = sum(1 for k in expected if k in fields)
        confidence = present / len(expected)
        if not items:
            confidence *= 0.5

        return Invoice(
            vendor=fields.get("VENDOR", ""),
            invoice_number=fields.get("INVOICE", ""),
            invoice_date=fields.get("DATE", ""),
            currency=fields.get("CURRENCY", "USD"),
            line_items=items,
            subtotal=opt_money("SUBTOTAL"),
            tax=opt_money("TAX"),
            total=opt_money("TOTAL"),
            source=source,
            confidence=round(confidence, 2),
        )
