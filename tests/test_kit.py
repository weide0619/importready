import csv
from pathlib import Path
from random import Random

import pytest
from app.block_parser import inspect_rows
from app.loader import item_master, read_table

KIT = Path(__file__).parent / "fixtures/level1_kit/04_Transfer"


def reason(row):
    if not row.codes:
        return f"{row.doc}合法续行" if row.continuation else "首行合法"
    return {
        "SAME_WAREHOUSE": "源目标仓相同",
        "UOM_MISMATCH": "单位应为" + row.reasons[0].split()[-1],
        "LEADING_ZERO_LOSS": f"商品{row.values['sku']}不等于{row.reasons[0].split()[-1]}",
    }[row.codes[0]]


@pytest.mark.parametrize("seed", [None, *range(20)])
def test_level_one(seed):
    data = read_table("transfer.csv", (KIT / "transfer.csv").read_bytes())
    master = item_master("items.csv", (KIT / "items.csv").read_bytes())
    blocks = [data[:2], data[2:3], data[3:]]
    if seed is not None:
        Random(seed).shuffle(blocks)
    order = [r for block in blocks for r in block]
    rows, _ = inspect_rows([(n, record) for n, (_, record) in enumerate(order, 2)], master)
    assert [r.source_row for r in rows] == list(range(2, 7))
    actual = {f"row{old}": (r.row_status, reason(r)) for (old, _), r in zip(order, rows, strict=True)}
    with (KIT / "expected.csv").open(encoding="utf-8-sig", newline="") as f:
        expected = {r["key"]: (r["status"], r["reason"]) for r in csv.DictReader(f)}
    assert actual == expected
    assert {old: r.codes for (old, _), r in zip(order, rows, strict=True) if r.codes} == {
        4: ["SAME_WAREHOUSE"],
        5: ["UOM_MISMATCH"],
        6: ["LEADING_ZERO_LOSS"],
    }
