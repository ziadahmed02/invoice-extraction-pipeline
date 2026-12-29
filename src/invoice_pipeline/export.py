"""Export approved invoices to CSV / JSON for accounting import
(QuickBooks/Xero-style flat files). Only approved entries export — the
approval queue is the gate, this module just formats."""
from __future__ import annotations

import csv
import io
import json

from .approval import QueueEntry

_COLUMNS = ["vendor", "invoice_number", "invoice_date", "currency",
            "description", "quantity", "unit_price", "amount",
            "subtotal", "tax", "total", "status", "source"]


def _rows(entries: list[QueueEntry]) -> list[dict]:
    rows = []
    for entry in entries:
        inv = entry.result.invoice
        for li in inv.line_items:
            rows.append({
                "vendor": inv.vendor,
                "invoice_number": inv.invoice_number,
                "invoice_date": inv.invoice_date,
                "currency": inv.currency,
                "description": li.description,
                "quantity": str(li.quantity),
                "unit_price": str(li.unit_price),
                "amount": str(li.amount),
                "subtotal": str(inv.subtotal or ""),
                "tax": str(inv.tax or ""),
                "total": str(inv.total or ""),
                "status": entry.status,
                "source": inv.source,
            })
    return rows


def to_csv(entries: list[QueueEntry]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=_COLUMNS)
    writer.writeheader()
    writer.writerows(_rows(entries))
    return buffer.getvalue()


def to_json(entries: list[QueueEntry]) -> str:
    payload = [{
        "vendor": e.result.invoice.vendor,
        "invoice_number": e.result.invoice.invoice_number,
        "invoice_date": e.result.invoice.invoice_date,
        "currency": e.result.invoice.currency,
        "line_items": [
            {"description": li.description, "quantity": str(li.quantity),
             "unit_price": str(li.unit_price), "amount": str(li.amount)}
            for li in e.result.invoice.line_items
        ],
        "subtotal": str(e.result.invoice.subtotal or ""),
        "tax": str(e.result.invoice.tax or ""),
        "total": str(e.result.invoice.total or ""),
        "status": e.status,
        "source": e.result.invoice.source,
    } for e in entries]
    return json.dumps(payload, indent=2)
