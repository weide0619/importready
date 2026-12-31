import csv
from io import BytesIO, StringIO

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from .block_parser import Row

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FORMATS = {"clean_ready.xlsx": XLSX, "clean_ready_utf8bom.csv": "text/csv", "rejected_rows.xlsx": XLSX}


def output(rows: list[Row], name: str) -> bytes:
    rejected = name == "rejected_rows.xlsx"
    columns = list(rows[0].original)
    header = columns + (["Original_Row", "Row_Status", "Doc_Decision", "Error_Reason"] if rejected else [])
    lines = [header]
    for row in rows:
        if (row.doc_decision == "REJECTED_WHOLE_DOC") != rejected:
            continue
        data = row.original if rejected else row.values
        record = [data[k] for k in columns]
        if rejected:
            reason = (
                "Root: " + "; ".join(row.reasons)
                if row.reasons
                else "Returned with row(s) " + ", ".join(map(str, row.blocked_by))
            )
            record.extend([row.source_row, row.row_status, row.doc_decision, reason])
        lines.append(record)
    if name.endswith(".csv"):
        stream = StringIO(newline="")
        csv.writer(stream).writerows(lines)
        return stream.getvalue().encode("utf-8-sig")
    book = Workbook()
    sheet = book.active
    sheet.title = "Returned" if rejected else "Ready"
    sheet.freeze_panes = "A2"
    for col, key in enumerate(header, 1):
        sheet.column_dimensions[get_column_letter(col)].width = (
            58 if key == "Error_Reason" else max(15, len(key) + 9)
        )
    for i, line in enumerate(lines, 1):
        for j, value in enumerate(line, 1):
            cell = sheet.cell(i, j, value)
            if isinstance(value, str):
                cell.data_type = "s"
                cell.number_format = "@"
            if i == 1:
                cell.font = Font(color="FFFFFF", bold=True)
                cell.fill = PatternFill("solid", fgColor="1D3546")
            elif rejected:
                cell.font = Font(color="991E2B")
                cell.fill = PatternFill("solid", fgColor="FCE1E0" if line[-3] == "FLAG" else "FFF3E6")
    sheet.auto_filter.ref = sheet.dimensions
    buf = BytesIO()
    book.save(buf)
    return buf.getvalue()
