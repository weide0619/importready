from datetime import datetime
from io import BytesIO

import pytest
from app.block_parser import inspect_rows, parse_date
from app.converter import output
from app.loader import COLUMNS, item_master, read_table
from openpyxl import Workbook, load_workbook

MASTER = {"001": "PCS", "002": "BOX"}


def audit(*records):
    return inspect_rows(
        [(n, dict(zip(COLUMNS, line.split(","), strict=True))) for n, line in enumerate(records, 2)], MASTER
    )[0]


def test_partial_clears_active_document():
    rows = audit("T1,JB,KL,001,PCS,4", "T2,,KL,002,BOX,5", ",,,001,PCS,1", "T3,JB,KL,001,PCS,1")
    assert [r.codes for r in rows] == [[], ["PARTIAL_HEADER"], ["ORPHAN_CONTINUATION"], []]
    assert rows[2].doc == ""
    assert rows[0].doc_decision == rows[-1].doc_decision == "CLEAN_EXPORT"


def test_atomic_roundtrip():
    rows = audit(
        "T4,JB,KL,001,PCS,1", ",,,002,BOX,-3", ",,,001,PCS,3", "007,003,004,001,PCS,1", ",,,002,BOX,3"
    )
    assert [r.row_status for r in rows[:3]] == ["PASS", "FLAG", "PASS"]
    assert all(r.doc_decision == "REJECTED_WHOLE_DOC" and r.blocked_by == [3] for r in rows[:3])
    returned = list(load_workbook(BytesIO(output(rows, "rejected_rows.xlsx"))).active.values)
    assert [r[-4] for r in returned[1:]] == [2, 3, 4]
    assert "row(s) 3" in returned[1][-1] and "Root:" in returned[2][-1]
    assert returned[3][0] is None
    clean = load_workbook(BytesIO(output(rows, "clean_ready.xlsx"))).active
    assert clean.max_row == 3 and [c.value for c in clean[2][:4]] == ["007", "003", "004", "001"]
    assert all(c.number_format == "@" and c.data_type == "s" for c in clean[2][:4])
    assert all(r[0] != "T4" for r in clean.values)
    assert clean["A3"].value is None
    csv = output(rows, "clean_ready_utf8bom.csv")
    assert csv.startswith(b"\xef\xbb\xbf") and b"007,003,004,001" in csv and b"T4" not in csv


def test_duplicate_rejects_original_and_second_occurrence():
    rows = audit("T1,JB,KL,001,PCS,1", "T2,KL,JB,001,PCS,1", "T1,KL,PG,001,PCS,1")
    assert rows[2].codes == ["DUPLICATE_DOC"]
    assert rows[0].blocked_by == [4] and not rows[1].blocked_by


@pytest.mark.parametrize(
    ("line", "code"),
    [
        (",,,001,PCS,1", "ORPHAN_CONTINUATION"),
        ("T1,JB,JB,001,PCS,1", "SAME_WAREHOUSE"),
        ("T1,JB,KL,1,PCS,3", "LEADING_ZERO_LOSS"),
        ("T1,JB,KL,002,PCS,3", "UOM_MISMATCH"),
        ("T1,JB,KL,003,BOX,3", "UNKNOWN_SKU"),
        ("=1+2,JB,KL,001,PCS,1", "UNSAFE_CELL"),
        *(("T1,JB,KL,001,PCS," + q, "INVALID_QTY") for q in ["NaN", "Infinity", "0", "-2", "x", "1_5", ""]),
    ],
)
def test_hard_errors(line, code):
    row = audit(line)[0]
    assert row.codes == [code] and row.row_status == "FLAG"
    assert row.values == row.original


@pytest.mark.parametrize(
    ("old", "expected"),
    [
        ("03/04/2026", ("03/04/2026", "AMBIGUOUS_DATE")),
        ("13/04/2026", ("2026-04-13", None)),
        ("04/13/2026", ("2026-04-13", None)),
        ("2026.3.8", ("2026-03-08", None)),
        ("2024-02-29", ("2024-02-29", None)),
        ("2026-02-29", ("2026-02-29", "INVALID_DATE")),
        ("1/2/26", ("1/2/26", "INVALID_DATE")),
        ("n/a", ("n/a", "INVALID_DATE")),
    ],
)
def test_dates(old, expected):
    assert parse_date(old) == expected


def test_check_holds_document():
    rows, changes = inspect_rows(
        read_table(
            "a.csv",
            b"doc,source,destination,sku,uom,qty,date\nT1,JB,KL,001,PCS,2,03/04/2026\n,,,002,BOX,1,\nT2,JB,KL,001,PCS,1,bad",
        ),
        MASTER,
    )
    assert not changes and rows[0].row_status == "CHECK"
    assert rows[1].row_status == "PASS" and rows[1].doc_decision == "REJECTED_WHOLE_DOC"
    assert rows[2].codes == ["INVALID_DATE"]


def test_unrepresentable_excel_cells_rejected_before_export():
    with pytest.raises(ValueError, match="cannot preserve"):
        item_master("file.csv", b"sku,uom\n001,PCS\x00")


def test_numeric_code_is_not_formatted_back_into_validity():
    book = Workbook()
    ws = book.active
    ws.append([*COLUMNS, "date"])
    ws.append(["T1", "JB", "KL", 1, "PCS", 2, datetime(2026, 6, 12)])
    ws["D2"].number_format = "000"
    ws.append([None] * 7)
    ws.append(["T2", "JB", "KL", "001", "PCS", "=1+2", None])
    f = BytesIO()
    book.save(f)
    rows, _ = inspect_rows(read_table("test.xlsx", f.getvalue()), MASTER)
    assert rows[0].codes == ["LEADING_ZERO_LOSS"] and rows[0].values["date"] == "2026-06-12"
    assert rows[1].source_row == 4 and rows[1].codes == ["INVALID_QTY"]
    rejected = load_workbook(BytesIO(output(rows, "rejected_rows.xlsx"))).active
    assert rejected["F3"].value == "=1+2" and rejected["F3"].data_type == "s"


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("a.csv", b"sku,uom\n001,PCS\n001,BOX"),
        ("a.csv", b"sku,uom\n"),
        ("a.xlsx", b"invalid"),
        ("a.txt", b""),
        ("a.csv", b"sku,qty\n001,3"),
        ("a.csv", b"sku,uom\n001,PCS,extra"),
        ("a.csv", b'sku,uom\n"unclosed'),
    ],
)
def test_bad_inputs(name, content):
    with pytest.raises(ValueError):
        item_master(name, content)


def test_date_cells_and_empty_trailing_column():
    from app.loader import cell_text

    assert cell_text(datetime(2026, 3, 1, 15, 30)) == "2026-03-01T15:30:00"
    assert item_master("items.csv", b"sku,uom,\n001,PCS,") == {"001": "PCS"}


@pytest.mark.parametrize("mode", ["width", "sheets", "unpacked"])
def test_reject_unsupported_workbooks(mode, monkeypatch):
    book = Workbook()
    book.active.append(["sku", "uom"])
    book.active.append(["001", "PCS"])
    if mode == "width":
        book.active.cell(2, 41, "extra")
    elif mode == "sheets":
        book.create_sheet()
    else:
        monkeypatch.setattr("app.loader.MAX_UNPACKED", 100)
    buf = BytesIO()
    book.save(buf)
    with pytest.raises(
        ValueError, match={"width": "width", "sheets": "single worksheet", "unpacked": "too large"}[mode]
    ):
        item_master("items.xlsx", buf.getvalue())


def test_row_limit():
    with pytest.raises(ValueError, match="10,000"):
        read_table("items.csv", b"sku,uom\n" + b"001,PCS\n" * 10001, master=True)
