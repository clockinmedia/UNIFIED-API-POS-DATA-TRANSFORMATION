# Fake Trillionaire API + trillionaire-pos-etl-pipeline

Requires Python 3 with `flask` and `requests`.

## Run
```bash
cd fake_trillionaire_api && python3 app.py            # source API on :5001 (seeds source.db)
cd trillionaire-pos-etl-pipeline && python3 app.py    # unified API on :5002
```

## Source API (sku_id is an integer — unchanged)
```bash
curl http://127.0.0.1:5001/api/items
curl http://127.0.0.1:5001/api/items/1
curl http://127.0.0.1:5001/api/orders
curl http://127.0.0.1:5001/api/orders/1
```

## ETL + Unified API (sku_id is TEXT, e.g. "SPTBG-1")
```bash
curl -X POST http://127.0.0.1:5002/api/etl/run   # extract -> transform -> load
curl http://127.0.0.1:5002/api/items
curl http://127.0.0.1:5002/api/items/SPTBG-1
curl http://127.0.0.1:5002/api/orders
curl http://127.0.0.1:5002/api/orders/1
```

## The change
In `trillionaire-pos-etl-pipeline/app.py`, `transform_sku()` runs during the transform step for
both items and orders: `"SPTBG-" + str(sku_id)`. The unified `items.sku_id` and `orders.sku_id`
columns are `TEXT`. The source API still sends integers.

`transcript.txt` holds the output of the test run.
