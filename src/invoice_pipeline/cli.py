"""CLI: python -m invoice_pipeline.cli samples/ [--export out.csv]"""
from __future__ import annotations

import argparse
from pathlib import Path

from .pipeline import Pipeline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Invoice extraction pipeline")
    parser.add_argument("path", help="invoice .txt file or directory of them")
    parser.add_argument("--export", help="write approved invoices to this CSV")
    parser.add_argument("--export-json", help="write approved invoices to this JSON")
    parser.add_argument("--no-auto-approve", action="store_true",
                        help="send every invoice to human review")
    args = parser.parse_args(argv)

    pipeline = Pipeline(auto_approve_clean=not args.no_auto_approve)
    path = Path(args.path)
    if path.is_dir():
        pipeline.process_directory(path)
    else:
        pipeline.process_file(path)

    print(pipeline.report())
    pending = pipeline.queue.pending()
    print(f"\n{len(pipeline.queue.approved())} approved, "
          f"{len(pending)} awaiting human review")

    if args.export:
        Path(args.export).write_text(pipeline.export_csv())
        print(f"wrote {args.export}")
    if args.export_json:
        Path(args.export_json).write_text(pipeline.export_json())
        print(f"wrote {args.export_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
