"""Unified API - ETL pipeline (trillionaire-pos-etl-pipeline).

Extract: pulls items and orders from the Fake Trillionaire ECommerce API.
Transform: converts the integer sku_id to a string and prefixes the site code
           "SPTBG-" (e.g. 1 -> "SPTBG-1") for both items and orders.
Load: writes the result to the unified SQLite database, where sku_id is TEXT.

Run:  python3 app.py   (listens on http://127.0.0.1:5002)
      POST /api/etl/run to (re)run the pipeline; GET /api/items, /api/orders to read.
"""
import os
import sqlite3

import requests
from flask import Flask, abort, jsonify, g

SOURCE_API = os.environ.get("SOURCE_API", "http://127.0.0.1:5001/api")
SITE_CODE = "SPTBG-"
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "unified.db")
app = Flask(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    sku_id TEXT PRIMARY KEY,            -- e.g. 'SPTBG-1' (was INTEGER in source)
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price REAL NOT NULL,
    quantity_in_stock INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
    order_id INTEGER PRIMARY KEY,
    sku_id TEXT NOT NULL REFERENCES items(sku_id),   -- e.g. 'SPTBG-1'
    customer_name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    total_price REAL NOT NULL,
    order_date TEXT NOT NULL
);
"""


# ---------- Extract ----------
def extract(resource):
    resp = requests.get(f"{SOURCE_API}/{resource}", timeout=10)
    resp.raise_for_status()
    return resp.json()


# ---------- Transform ----------
def transform_sku(sku_id):
    """int 1 -> str '1' -> 'SPTBG-1'."""
    if not isinstance(sku_id, int):
        raise ValueError(f"Expected integer sku_id from source, got {sku_id!r}")
    return SITE_CODE + str(sku_id)


def transform_items(items):
    return [{**item, "sku_id": transform_sku(item["sku_id"])} for item in items]


def transform_orders(orders):
    return [{**order, "sku_id": transform_sku(order["sku_id"])} for order in orders]


# ---------- Load ----------
def load(items, orders):
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executescript(SCHEMA)
        with conn:
            conn.execute("DELETE FROM orders")
            conn.execute("DELETE FROM items")
            conn.executemany(
                "INSERT INTO items (sku_id,name,category,price,quantity_in_stock) "
                "VALUES (:sku_id,:name,:category,:price,:quantity_in_stock)", items)
            conn.executemany(
                "INSERT INTO orders (order_id,sku_id,customer_name,quantity,total_price,order_date) "
                "VALUES (:order_id,:sku_id,:customer_name,:quantity,:total_price,:order_date)", orders)
    finally:
        conn.close()


def run_pipeline():
    items = transform_items(extract("items"))
    orders = transform_orders(extract("orders"))
    load(items, orders)
    return {"items_loaded": len(items), "orders_loaded": len(orders)}


# ---------- Unified API ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.executescript(SCHEMA)
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@app.post("/api/etl/run")
def etl_run():
    return jsonify({"status": "ok", **run_pipeline()})


@app.get("/api/items")
def list_items():
    return jsonify([dict(r) for r in get_db().execute("SELECT * FROM items ORDER BY rowid")])


@app.get("/api/items/<sku_id>")
def get_item(sku_id):
    row = get_db().execute("SELECT * FROM items WHERE sku_id=?", (sku_id,)).fetchone()
    if row is None:
        abort(404)
    return jsonify(dict(row))


@app.get("/api/orders")
def list_orders():
    return jsonify([dict(r) for r in get_db().execute("SELECT * FROM orders ORDER BY order_id")])


@app.get("/api/orders/<int:order_id>")
def get_order(order_id):
    row = get_db().execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()
    if row is None:
        abort(404)
    return jsonify(dict(row))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5002)))
