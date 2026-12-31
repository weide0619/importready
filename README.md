# ImportReady

[![CI](https://github.com/weide0619/importready/actions/workflows/ci.yml/badge.svg)](https://github.com/weide0619/importready/actions/workflows/ci.yml)

An Excel and CSV review desk for warehouse transfers. It keeps complete transfers together when one line fails validation. Operators can inspect the source row, compare proposed edits and download separate files for import and correction.

[Desktop view](docs/desktop.png) · [Phone view](docs/mobile.png) · [Change review](docs/changes.png) · [Engineering decisions](docs/engineering-decisions.md)

![Stock transfer audit from source line to three export files](docs/demo.gif)

## Run the local app

Use Python 3.12, uv and Node 22. Run these commands from the repository root.

```sh
uv sync --frozen
npm --prefix frontend ci
npm --prefix frontend run build
uv run uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8427
```

Open [ImportReady](http://127.0.0.1:8427). A new browser can use **Try 60-row demo**. Returning users can select **New import → Load demo**. The browser remembers the last review ID. The server stores reports and audit entries in `data/importready.db`, or the file selected by `IMPORTREADY_DB`.

## A one-minute interview walkthrough

1. Search for `ST-2404`. Row 12 has a zero quantity. Rows 11 and 13 pass individually yet all three move to the return file. Select row 11 and follow the link to row 12.
2. Select **Check** to inspect an ambiguous date. The entire document stays out of the ready file until the source is corrected and uploaded again.
3. Open **Review 8 changes**. Inspect zero-width characters, date changes and the CSV encoding proposal. Confirm with a reviewer name, then reload to see the saved history.
4. Open **Exports**. Compare 39 ready lines and 21 returned lines. Find SKU `001` in Excel and inspect its cell format.

## Input contract

Choose two UTF-8 CSV files or single-sheet XLSX workbooks. Each file can be up to 8 MB and 10,000 data rows. Column names are lowercase. Use text cells for identifiers. Sample files are in [demo-data](demo-data/).

| File | Required columns | Optional |
|---|---|---|
| Transfers | doc, source, destination, sku, uom, qty | date |
| Item master | sku, uom | — |

A full header starts a transfer. Continuations leave the first three fields empty. Item codes and units match the supplied master exactly. Codes are never padded. Duplicate document checks apply within the current upload. A partial header clears the active document immediately. Completely empty lines are ignored without changing the original line numbers.

## Output files

| Download | Contents |
|---|---|
| clean_ready.xlsx | Accepted transfers with text-formatted codes and intact continuation rows |
| clean_ready_utf8bom.csv | Same rows encoded as UTF-8 with BOM |
| rejected_rows.xlsx | Original values, physical row number, line status, document decision and root cause or linked return |

Use the spreadsheet for Excel review. CSV carries text but cannot declare Excel cell formats. Template scope is stock transfer preflight. Commercial ERP integration has not been tested.

## Verification

```sh
uv run ruff check backend tests scripts
uv run pytest --cov=backend/app --cov-report=term-missing --cov-fail-under=85
npm --prefix frontend run build
cd frontend
npx playwright install --with-deps chromium
uv run --project .. npm test
```

On Windows the E2E tests use local Chrome. The Playwright server runs on port 8428 with an isolated SQLite file. CI uses Chromium and uploads screenshots and the three exported artifacts. The reference answers live exclusively in the test fixture. The production parser receives transfer rows and a supplied item master only.

Local verification passed 64 Python tests with 100% statement coverage and 2 browser workflows. To correct ST-2404, set the zero quantity on row 12 to a positive valid quantity in the original transfer file, then resubmit the complete transfer with its item master. [Architecture](docs/architecture.md) · [Decisions](docs/engineering-decisions.md)
