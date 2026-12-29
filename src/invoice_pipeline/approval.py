"""Human approval queue.

Nothing posts to accounting without a person. Clean invoices can be
auto-approved by policy (no errors, high confidence); anything flagged
waits here with its issues attached so the reviewer sees *why*.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .models import ValidationResult


@dataclass
class QueueEntry:
    result: ValidationResult
    status: str = "pending"     # pending | approved | rejected | auto_approved
    reviewer_note: str = ""


@dataclass
class ApprovalQueue:
    auto_approve_clean: bool = True
    entries: list[QueueEntry] = field(default_factory=list)

    def submit(self, result: ValidationResult) -> QueueEntry:
        entry = QueueEntry(result=result)
        if self.auto_approve_clean and result.ok and not result.issues:
            entry.status = "auto_approved"
        self.entries.append(entry)
        return entry

    def pending(self) -> list[QueueEntry]:
        return [e for e in self.entries if e.status == "pending"]

    def approved(self) -> list[QueueEntry]:
        return [e for e in self.entries
                if e.status in ("approved", "auto_approved")]

    def _decide(self, invoice_number: str, status: str, note: str) -> QueueEntry:
        for entry in self.entries:
            if (entry.result.invoice.invoice_number == invoice_number
                    and entry.status == "pending"):
                entry.status = status
                entry.reviewer_note = note
                return entry
        raise KeyError(f"no pending invoice {invoice_number!r}")

    def approve(self, invoice_number: str, note: str = "") -> QueueEntry:
        return self._decide(invoice_number, "approved", note)

    def reject(self, invoice_number: str, note: str = "") -> QueueEntry:
        return self._decide(invoice_number, "rejected", note)
