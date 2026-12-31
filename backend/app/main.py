import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from time import time
from uuid import uuid4

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from .block_parser import Change, Row, inspect_rows
from .converter import FORMATS, output
from .loader import item_master, read_table

ROOT = Path(__file__).resolve().parents[2]
app = FastAPI(title="ImportReady")
ROWS = TypeAdapter(list[Row])


class Approval(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    confirmed_by: str = Field(min_length=1, max_length=80)


@contextmanager
def connection():
    path = Path(os.environ.get("IMPORTREADY_DB", ROOT / "data/importready.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    try:
        con.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE IF NOT EXISTS sessions(
                id TEXT PRIMARY KEY, filename TEXT NOT NULL, created_at INTEGER NOT NULL,
                preview_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS cleaning_changes(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL REFERENCES sessions(id),
                source_row INTEGER NOT NULL, column_name TEXT NOT NULL,
                original_value TEXT NOT NULL, cleaned_value TEXT NOT NULL,
                rule_code TEXT NOT NULL, confirmed_by TEXT, confirmed_at INTEGER,
                UNIQUE(session_id,source_row,column_name)
            );
        """)
        with con:
            yield con
    finally:
        con.close()


def preview(filename, content, master_name, master_bytes):
    try:
        items = item_master(master_name, master_bytes)
        rows, changes = inspect_rows(read_table(filename, content), items)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if filename.lower().endswith(".csv") and not content.startswith(b"\xef\xbb\xbf"):
        changes.insert(
            0,
            Change(
                source_row=1,
                column_name="File encoding",
                original_value="UTF-8",
                cleaned_value="UTF-8 BOM",
                rule_code="UTF8_BOM",
            ),
        )
    sid = uuid4().hex
    with connection() as con:
        con.execute(
            "INSERT INTO sessions VALUES(?,?,?,?)",
            (sid, filename, int(time()), ROWS.dump_json(rows).decode()),
        )
        con.executemany(
            """INSERT INTO cleaning_changes
            (session_id,source_row,column_name,original_value,cleaned_value,rule_code)
            VALUES (:sid,:source_row,:column_name,:original_value,:cleaned_value,:rule_code)""",
            [c.model_dump() | {"sid": sid} for c in changes],
        )
    return session(sid)


@app.post("/api/demo")
def demo():
    folder = ROOT / "demo-data"
    return preview(
        "stock-transfers.csv",
        (folder / "stock-transfers.csv").read_bytes(),
        "items.csv",
        (folder / "items.csv").read_bytes(),
    )


@app.post("/api/sessions")
def upload(transfer: UploadFile, master: UploadFile):
    if max(transfer.size or 0, master.size or 0) > 8_000_000:
        raise HTTPException(413, "Limit each input to 8 MB")
    return preview(transfer.filename or "", transfer.file.read(), master.filename or "", master.file.read())


@app.get("/api/sessions/{sid}")
def session(sid: str):
    with connection() as con:
        row = con.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
        if not row:
            raise HTTPException(404, "Review not found")
        changes = [
            dict(c)
            for c in con.execute("SELECT * FROM cleaning_changes WHERE session_id=? ORDER BY id", (sid,))
        ]
    return {
        "id": sid,
        "filename": row["filename"],
        "created_at": row["created_at"],
        "rows": json.loads(row["preview_json"]),
        "changes": changes,
        "pending": any(c["confirmed_at"] is None for c in changes),
    }


@app.post("/api/sessions/{sid}/confirm")
def confirm(sid: str, approval: Approval):
    with connection() as con:
        cursor = con.execute(
            """UPDATE cleaning_changes SET confirmed_by=?,confirmed_at=?
        WHERE session_id=? AND confirmed_at IS NULL""",
            (approval.confirmed_by, int(time()), sid),
        )
        if cursor.rowcount == 0:
            raise HTTPException(409, "No outstanding proposals")
    return session(sid)


@app.get("/api/sessions/{sid}/files/{filename}")
def download(sid: str, filename: str):
    if filename not in FORMATS:
        raise HTTPException(404, "Unknown export")
    review = session(sid)
    if review["pending"] and filename != "rejected_rows.xlsx":
        raise HTTPException(409, "Confirm the proposed changes first")
    content = output(ROWS.validate_python(review["rows"]), filename)
    return Response(
        content,
        media_type=FORMATS[filename],
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


if (ROOT / "frontend/dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "frontend/dist", html=True))
