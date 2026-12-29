# Invoice Extraction Pipeline

Extract supplier invoices into structured data, validate them
deterministically, route anything questionable to a human approval queue,
and export approved invoices to CSV/JSON for accounting.

> **About this repo.** This is a clean-room rebuild of the core of
> Foodventory, a system I built that used an LLM pipeline (Claude API) to
> extract supplier-invoice line items for a six-location restaurant chain
> and benchmark prices against wholesale data, surfacing roughly 7% cost
> savings. The original code and client data are private. Here the LLM
> extractor is replaced by a deterministic parser behind the same interface,
> so the repo runs offline with no API keys — the validation, approval, and
> export layers, which are where the trust is earned, are the real thing.

## How it works

```mermaid
flowchart LR
    D[Invoice documents] --> E[Extractor<br/>LLM in production,<br/>deterministic parser here]
    E --> V[Validation<br/>arithmetic, duplicates,<br/>missing fields, confidence]
    V -->|clean + confident| A[Auto-approved]
    V -->|any issue| Q[Human approval queue<br/>issues attached]
    Q -->|approve| A
    Q -->|reject| X[Rejected with note]
    A --> EX[Export CSV / JSON<br/>for QuickBooks / Xero]
```

The design principle: **extraction is probabilistic, arithmetic is not.**
An LLM reads the document; deterministic code then checks everything that
can be checked exactly, and a human approves anything that doesn't pass.
Nobody has to trust the model — they trust the checks around it.

### Validation checks

- Line items multiply out (`qty × unit price = amount`)
- Line items sum to the stated subtotal
- `subtotal + tax = stated total`
- Required fields present, total positive
- Duplicates: same vendor + invoice number (error), or same vendor + total
  + date (warning)
- Low extractor confidence is surfaced as a warning, never hidden

Money is `Decimal` end to end. Floats and invoices don't mix.

### Approval policy

Clean, high-confidence invoices auto-approve. Anything with an error *or* a
warning waits in the queue with its issues spelled out, so the reviewer sees
why it was flagged and can approve or reject with a note. Only approved
invoices export. (`--no-auto-approve` sends everything to a human.)

## Run it

No runtime dependencies — standard library only.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt   # just pytest

# tests (9 tests: extraction, each validation rule, duplicates,
# approval queue, export gating, sample directory end-to-end)
python -m pytest tests -q

# run the pipeline over the sample invoices
PYTHONPATH=src python -m invoice_pipeline.cli samples/ --export approved.csv
```

The five samples include two clean invoices and three planted problems — a
total that doesn't add up, a duplicate submission, and a line-item math
error — so the output shows the queue doing its job:

```
FF-1042      Fresh Farms Wholesale        total=601.00  status=auto_approved
HS-7781      Harbor Seafood Co            total=656.40  status=pending
    [error] TOTAL_MISMATCH: subtotal 580.00 + tax 46.40 = 626.40, invoice total is 656.40
FF-1042      Fresh Farms Wholesale        total=601.00  status=pending
    [error] DUPLICATE_INVOICE: same vendor + invoice number as 01-fresh-farms-clean.txt
MD-3310      Meadowbrook Dairy            total=603.20  status=pending
    [error] LINE_MATH_MISMATCH: 'Heavy cream quart': qty 24 x unit 4.10 = 98.40, invoice says 108.40
SR-0927      Spice Route Imports          total=797.04  status=auto_approved

2 approved, 3 awaiting human review
```

## Using a real LLM extractor

Implement one method against the `Extractor` protocol and pass it to
`Pipeline` — nothing downstream changes:

```python
class ClaudeExtractor:
    def extract(self, text: str, source: str = "") -> Invoice:
        # call the model with a strict JSON schema, parse into Invoice,
        # set confidence from the model's reported certainty / field coverage
        ...

pipeline = Pipeline(extractor=ClaudeExtractor())
```

In production this is where PDF/image handling, per-vendor format hints,
and price benchmarking against wholesale indices (USDA AMS, Hunts Point)
attach — the validation and approval layers stay exactly as they are.

## Layout

```
src/invoice_pipeline/
  models.py      Invoice / LineItem / Issue dataclasses (Decimal money)
  extractor.py   Extractor protocol + deterministic MockExtractor
  validation.py  arithmetic, duplicate, and confidence checks
  approval.py    human approval queue with auto-approve policy
  export.py      CSV / JSON export of approved invoices only
  pipeline.py    extract -> validate -> queue -> export
  cli.py         command-line entry point
samples/         five sample invoices, three with planted errors
tests/           pytest suite
```

## Author

Ziad Ahmed — AI/LLM Engineer. [LinkedIn](https://www.linkedin.com/in/ziadahmed02) ·
[GitHub](https://github.com/ziadahmed02)
