# Decisions and acceptance evidence

## Keep the row result separate from the routing decision

A PASS line can be unfit for import if a sibling fails. The first pass walks source order, keeps physical row numbers and records each row's own diagnostics. The second pass groups by document ID and returns every line when any member is FLAG or CHECK. Continuation fields stay blank in the output. The inspector shows their inherited route and the header's line number.

Duplicate headers quarantine every occurrence of the ID. A partial header clears the active document. The next blank header has no parent and becomes an orphan. Rows with no document ID receive independent error groups. A linked line points to the first cause, avoiding a quadratic list of references in a large invalid transfer. Each failing line keeps its own detailed diagnostics.

## Keep proposed edits separate from approval

The API validates a preview while retaining original values. Edge spaces and zero-width characters can be removed. A year-first date or an unambiguous day/month pair can be converted to ISO. An ambiguous date stays unchanged and blocks the document until corrected. The reviewer cannot turn a hard error into an accepted row. A UTF-8 CSV without a BOM receives one file-level encoding proposal anchored to the header row.

A named confirmation approves the complete proposal set for the session. SQLite updates only unconfirmed records, preserving the first reviewer and time. The server refuses clean downloads until confirmation. The correction workbook always uses original values. Reviewer names are self-entered in this local workflow.

## Preserve business identifiers

The reader keeps CSV strings and converts spreadsheet values to text without applying numeric display masks. Numeric 1 with an Excel display format of 000 still fails against SKU 001. The exporter writes text cells and explicitly sets their number format to @. Formula-looking raw cells are returned as literal text. Oversized inputs, multiple sheets, unexpected columns and cells Excel cannot preserve are rejected before processing.

## Regression evidence

The fixture adapter compares all five original keys and reasons. Twenty deterministic shuffles move whole documents and preserve each block's internal order. Physical row numbers are checked separately from the original fixture keys. The reference CSV is read after validation and never used by the app.

| Local check | Observation |
|---|---|
| Python 3.12.14 | 64 pytest cases passed, 329 of 329 backend statements executed |
| Static checks | Ruff lint, Ruff format, strict TypeScript and Vite build |
| Desktop Chrome | Two E2E flows passed, including invalid headers, second upload, approval and download |
| Responsive checks | No page-level horizontal overflow at 320, 390 or 820 px, desktop capture at 1440 px |
| Demo routing | 39 ready + 8 flagged + 1 ambiguous + 12 linked = 60 |
| Download verification | Reopened XLSX files with openpyxl, confirmed text codes and equality with the BOM CSV. Rows 11–13 appear only in the rejected file. |

The 100% figure measures statement coverage in this backend. Hosted CI and live ERP imports have not been executed.
