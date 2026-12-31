import csv
from datetime import date, datetime, time
from io import BytesIO, StringIO
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from openpyxl import load_workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.utils.exceptions import InvalidFileException

COLUMNS = ("doc", "source", "destination", "sku", "uom", "qty")
MASTER = ("sku", "uom")
MAX_ROWS = 10000
MAX_UNPACKED = 60_000_000


def cell_text(v):
    if v is None:
        return ""
    if isinstance(v, datetime) and v.time() == time.min:
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    return str(v)


def raw_rows(name: str, data: bytes):
    ext = Path(name).suffix.lower()
    if ext == ".csv":
        reader = csv.reader(StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        line = 1
        try:
            for row in reader:
                yield line, row
                line = reader.line_num + 1
        except csv.Error as e:
            raise ValueError("Malformed CSV") from e
    elif ext == ".xlsx":
        try:
            with ZipFile(BytesIO(data)) as arc:
                if sum(m.file_size for m in arc.infolist()) > MAX_UNPACKED:
                    raise ValueError("Workbook too large")
            book = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
            try:
                if len(book.worksheets) != 1:
                    raise ValueError("Use a single worksheet")
                sheet = book.worksheets[0]
                if (sheet.max_column or 0) > 40:
                    raise ValueError("Unexpected worksheet width")
                for n, row in enumerate(sheet.values, 1):
                    yield n, [cell_text(v) for v in row]
            finally:
                book.close()
        except (BadZipFile, InvalidFileException, KeyError, ParseError, OSError) as e:
            raise ValueError("Invalid workbook") from e
    else:
        raise ValueError("Use an XLSX or UTF-8 CSV file")


def read_table(name: str, data: bytes, master=False):
    rows = raw_rows(name, data)
    _, header = next(rows, (0, []))
    while header and not header[-1]:
        header.pop()
    required = MASTER if master else COLUMNS
    allowed = set(required) if master else {*required, "date"}
    if not set(required) <= set(header) <= allowed or len(header) != len(set(header)):
        raise ValueError(
            "Expected unique columns: " + ", ".join(required) + ("" if master else " and optional date")
        )
    result = []
    for n, values in rows:
        if n > MAX_ROWS + 1:
            raise ValueError("Maximum 10,000 data rows")
        if not any(values):
            continue
        if any(len(v) > 32767 or ILLEGAL_CHARACTERS_RE.search(v) for v in values):
            raise ValueError(f"Row {n} contains data that Excel cannot preserve")
        if any(values[len(header) :]):
            raise ValueError(f"Extra data in row {n}")
        result.append((n, dict(zip(header, values + [""] * len(header), strict=False))))
    if not result:
        raise ValueError("No data rows found")
    return result


def item_master(name: str, data: bytes):
    items = {}
    for n, row in read_table(name, data, master=True):
        sku, uom = row["sku"], row["uom"]
        if not sku or not uom or sku in items or sku != sku.strip() or uom != uom.strip():
            raise ValueError(f"Incomplete or duplicate item at row {n}")
        items[sku] = uom
    return items
