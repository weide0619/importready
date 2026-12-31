import sqlite3
from io import BytesIO

import pytest
from app.main import app
from fastapi.testclient import TestClient
from openpyxl import load_workbook


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("IMPORTREADY_DB", str(tmp_path / "test.db"))
    with TestClient(app) as client:
        yield client


def upload(api, content):
    return api.post(
        "/api/sessions", files={"transfer": ("t.csv", content), "master": ("m.csv", b"sku,uom\n001,PCS")}
    )


def test_approval_is_audited_and_cannot_be_overwritten(api, tmp_path):
    content = "doc,source,destination,sku,uom,qty,date\nT01,JB,KL,\u200b001 ,PCS,2,28/05/2026"
    response = upload(api, content.encode())
    assert response.status_code == 200
    data = response.json()
    assert data["rows"][0]["original"]["sku"] == "\u200b001 "
    assert data["pending"] and all(c["confirmed_by"] is None for c in data["changes"])
    url = "/api/sessions/" + data["id"]
    assert api.get(url + "/files/clean_ready.xlsx").status_code == 409
    assert api.get(url + "/files/clean_ready_utf8bom.csv").status_code == 409
    assert api.get(url + "/files/rejected_rows.xlsx").status_code == 200
    assert api.post(url + "/confirm", json={"confirmed_by": " "}).status_code == 422
    assert not api.post(url + "/confirm", json={"confirmed_by": "  A. Tan  "}).json()["pending"]
    assert api.post(url + "/confirm", json={"confirmed_by": "B. Tan"}).status_code == 409
    assert api.get(url).json()["changes"][1]["confirmed_by"] == "A. Tan"
    with sqlite3.connect(tmp_path / "test.db") as con:
        changes = con.execute(
            "SELECT source_row,column_name,original_value,cleaned_value,rule_code,confirmed_by,confirmed_at FROM cleaning_changes WHERE session_id=? ORDER BY id",
            (data["id"],),
        ).fetchall()
    assert [c[:5] for c in changes] == [
        (1, "File encoding", "UTF-8", "UTF-8 BOM", "UTF8_BOM"),
        (2, "sku", "\u200b001 ", "001", "TRIM_WHITESPACE"),
        (2, "date", "28/05/2026", "2026-05-28", "NORMALIZE_ISO_DATE"),
    ]
    assert all(c[5] == "A. Tan" and c[6] for c in changes)
    assert (
        api.get(url + "/files/clean_ready_utf8bom.csv").content.decode("utf-8-sig").splitlines()[1]
        == "T01,JB,KL,001,PCS,2,2026-05-28"
    )


def test_demo_split(api):
    data = api.post("/api/demo").json()
    assert len(data["rows"]) == 60
    url = "/api/sessions/" + data["id"]
    api.post(url + "/confirm", json={"confirmed_by": "QA"})
    sets = []
    for name in ["clean_ready.xlsx", "rejected_rows.xlsx"]:
        sheet = load_workbook(BytesIO(api.get(url + "/files/" + name).content)).active
        sets.append(list(sheet.values)[1:])
    assert sum(map(len, sets)) == 60
    assert not ({r[0] for r in sets[0] if r[0]} & {r[0] for r in sets[1] if r[0]})


def test_unmodified_and_invalid_files(api):
    res = upload(api, "doc,source,destination,sku,uom,qty\nT1,JB,KL,001,PCS,1".encode("utf-8-sig")).json()
    assert not res["pending"]
    assert api.get("/api/sessions/" + res["id"] + "/files/clean_ready.xlsx").status_code == 200
    assert api.get("/api/sessions/missing").status_code == 404
    assert api.get("/api/sessions/not-found/files/not.xlsx").status_code == 404
    assert upload(api, b"invalid").status_code == 422


def test_upload_size(api):
    assert upload(api, b"a" * 8_000_001).status_code == 413
