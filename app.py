"""Unified API - ETL pipeline (trillionaire-pos-etl-pipeline).

Extract:   pulls items and orders from the Fake Trillionaire ECommerce API.
Transform: maps both into one unified record shape, tags each with source_type,
           and converts the integer sku_id to a string prefixed with the site
           code "SPTBG-" (e.g. 1 -> "SPTBG-1").
Load:      writes the records to the unified SQLite table, where sku_id is TEXT.

Run:  python3 app.py   (listens on http://127.0.0.1:5002)
"""
import os
import sqlite3
from datetime import datetime

import requests
from flask import Flask, abort, g, jsonify, request

SOURCE_API = os.environ.get("SOURCE_API", "http://127.0.0.1:5001/api")
SITE_CODE = "SPTBG-"
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "unified.db")
SOURCES = ("items", "orders")
app = Flask(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_type TEXT NOT NULL,          -- 'items' or 'orders'
    sku_id TEXT NOT NULL,               -- e.g. 'SPTBG-1' (INTEGER in the source)
    sku_name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL,
    total_price REAL NOT NULL,
    currency TEXT NOT NULL,
    status TEXT NOT NULL,
    transaction_date TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""
FIELDS = ["source_type", "sku_id", "sku_name", "quantity", "unit_price", "total_price",
          "currency", "status", "transaction_date", "created_at"]


def ensure_schema(conn):
    """Create the table. If an older unified.db has sku_id stored as INTEGER,
    stop and say so, because SQLite can't change a column type in place."""
    cols = {r[1]: r[2] for r in conn.execute("PRAGMA table_info(transactions)")}
    if cols and cols.get("sku_id", "").upper() != "TEXT":
        raise RuntimeError(f"{DB_PATH} uses the old schema (sku_id {cols.get('sku_id')}). "
                           "Delete or rename it, then restart.")
    conn.executescript(SCHEMA)


# ---------- Extract ----------
def extract(resource):
    session = requests.Session()
    if SOURCE_API.startswith(("http://127.", "http://localhost")):
        session.trust_env = False      # don't send local calls through a proxy
    resp = session.get(f"{SOURCE_API}/{resource}", timeout=10)
    resp.raise_for_status()
    return resp.json()


# ---------- Transform ----------
def transform_sku(sku_id):
    """int 1 -> str '1' -> 'SPTBG-1'."""
    if isinstance(sku_id, bool) or not isinstance(sku_id, int):
        raise ValueError(f"Expected integer sku_id from source, got {sku_id!r}")
    return SITE_CODE + str(sku_id)


def transform(records, source_type, created_at):
    return [{
        "source_type": source_type,
        "sku_id": transform_sku(r["sku_id"]),
        "sku_name": r["sku_name"],
        "quantity": r["quantity"],
        "unit_price": r["unit_price"],
        "total_price": r["total_price"],
        "currency": r["currency"],
        "status": r["status"],
        "transaction_date": r["transaction_date"],
        "created_at": created_at,
    } for r in records]


# ---------- Load ----------
def load(records):
    """Full refresh: replace the table contents so reruns don't duplicate rows."""
    conn = sqlite3.connect(DB_PATH)
    try:
        ensure_schema(conn)
        with conn:
            conn.execute("DELETE FROM transactions")
            conn.execute("DELETE FROM sqlite_sequence WHERE name='transactions'")
            conn.executemany(
                f"INSERT INTO transactions ({','.join(FIELDS)}) "
                f"VALUES ({','.join(':' + f for f in FIELDS)})", records)
    finally:
        conn.close()


def run_pipeline():
    created_at = datetime.now().isoformat()
    records, counts = [], {}
    for source_type in SOURCES:
        rows = transform(extract(source_type), source_type, created_at)
        counts[f"{source_type}_loaded"] = len(rows)
        records.extend(rows)
    load(records)
    return counts


# ---------- Unified API ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        ensure_schema(g.db)
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _query(where="", params=()):
    sql = f"SELECT * FROM transactions {where} ORDER BY id"
    return jsonify([dict(r) for r in get_db().execute(sql, params)])


@app.post("/api/etl/run")
def etl_run():
    return jsonify({"status": "ok", **run_pipeline()})


@app.get("/api/transactions")
def list_transactions():
    """All unified records; optional ?sku_id=SPTBG-1 filter."""
    sku = request.args.get("sku_id")
    return _query("WHERE sku_id=?", (sku,)) if sku else _query()


@app.get("/api/transactions/<int:row_id>")
def get_transaction(row_id):
    row = get_db().execute("SELECT * FROM transactions WHERE id=?", (row_id,)).fetchone()
    if row is None:
        abort(404)
    return jsonify(dict(row))


@app.get("/api/items")
def list_items():
    return _query("WHERE source_type='items'")


@app.get("/api/orders")
def list_orders():
    return _query("WHERE source_type='orders'")


if __name__ == "__main__":
    with sqlite3.connect(DB_PATH) as c:
        ensure_schema(c)
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5002)))
