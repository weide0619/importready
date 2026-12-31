# ImportReady architecture

The React workspace submits stock transfers and an item master to FastAPI. The CSV and XLSX readers preserve original row numbers. The row parser carries a document identity only across valid continuations. A partial header clears it before the next row.

A second pass assigns a document decision to each row. A bad quantity rejects the entire transfer, while companion rows retain their individual results and point to the root cause. The review and audit entries live in SQLite. The accepted spreadsheet and CSV share the same partition. The rejected spreadsheet preserves the input values for correction.

For a reproducible incident, load the demo and trace ST-2404 from row 11 to row 12. [Decision record](engineering-decisions.md)
