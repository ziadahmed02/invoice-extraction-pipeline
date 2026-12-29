"""End-to-end pipeline: extract -> validate -> approval queue -> export."""
from __future__ import annotations

from pathlib import Path

from .approval import ApprovalQueue, QueueEntry
from .export import to_csv, to_json
from .extractor import Extractor, MockExtractor
from .models import Invoice
from .validation import validate


class Pipeline:
    def __init__(self, extractor: Extractor | None = None,
                 auto_approve_clean: bool = True):
        self.extractor = extractor or MockExtractor()
        self.queue = ApprovalQueue(auto_approve_clean=auto_approve_clean)
        self._seen: list[Invoice] = []

    def process_text(self, text: str, source: str = "") -> QueueEntry:
        invoice = self.extractor.extract(text, source=source)
        result = validate(invoice, seen=self._seen)
        self._seen.append(invoice)
        return self.queue.submit(result)

    def process_file(self, path: str | Path) -> QueueEntry:
        path = Path(path)
        return self.process_text(path.read_text(), source=path.name)

    def process_directory(self, directory: str | Path) -> list[QueueEntry]:
        return [self.process_file(p)
                for p in sorted(Path(directory).glob("*.txt"))]

    def export_csv(self) -> str:
        return to_csv(self.queue.approved())

    def export_json(self) -> str:
        return to_json(self.queue.approved())

    def report(self) -> str:
        lines = []
        for entry in self.queue.entries:
            inv = entry.result.invoice
            lines.append(
                f"{inv.invoice_number or '(no number)':<12} {inv.vendor:<28} "
                f"total={inv.total}  status={entry.status}")
            for issue in entry.result.issues:
                lines.append(f"    [{issue.severity}] {issue.code}: {issue.message}")
        return "\n".join(lines)
