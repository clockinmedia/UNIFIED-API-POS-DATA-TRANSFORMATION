# Fake Trillionaire API + trillionaire-pos-etl-pipeline

Requires Python 3 with `flask` and `requests`.

## Run
```bash
cd fake_trillionaire_api && python3 app.py            # source API on :5001 (reseeds source.db)
cd trillionaire-pos-etl-pipeline && python3 app.py    # unified API on :5002
```

> **Upgrading from an earlier version:** delete or rename `trillionaire-pos-etl-pipeline/unified.db`
> first. The old database stores `sku_id` as an INTEGER, and SQLite can't change a column type in
> place. The app refuses to start against the old database and tells you this.

## Source API (sku_id is an integer, unchanged)
```bash
curl http://127.0.0.1:5001/api/items
curl http://127.0.0.1:5001/api/items/1
curl http://127.0.0.1:5001/api/orders
curl http://127.0.0.1:5001/api/orders/1
```

## ETL + Unified API (sku_id is TEXT, e.g. "SPTBG-1")
```bash
curl -X POST http://127.0.0.1:5002/api/etl/run                 # extract -> transform -> load
curl http://127.0.0.1:5002/api/transactions                    # all unified rows
curl http://127.0.0.1:5002/api/transactions/1                  # first item row
curl http://127.0.0.1:5002/api/transactions/101                # first order row
curl "http://127.0.0.1:5002/api/transactions?sku_id=SPTBG-1"   # filter by SKU
curl http://127.0.0.1:5002/api/items                           # source_type = items
curl http://127.0.0.1:5002/api/orders                          # source_type = orders
```

Example unified record:
```json
{"created_at":"2026-12-01T09:22:02.326203","currency":"USD","id":1,"quantity":31,
 "sku_id":"SPTBG-1","sku_name":"Market Well","source_type":"items","status":"available",
 "total_price":7418089.49,"transaction_date":"2026-11-27T05:38:06.546053","unit_price":7418089.49}
```

## The change
In `trillionaire-pos-etl-pipeline/app.py`, `transform_sku()` runs during the transform step for
both items and orders: `"SPTBG-" + str(sku_id)`. The unified `transactions.sku_id` column is
`TEXT`. The source API still sends integers.

Each ETL run fully refreshes the unified table, so rerunning it doesn't create duplicate rows.
`transcript.txt` holds the output of the test run.
