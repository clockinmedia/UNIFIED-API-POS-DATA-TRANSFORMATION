# Reflection: Trillionaire ETL Pipeline

**Steps.** First, I built the Fake Trillionaire API, which serves items and orders with integer `sku_id`s. Next, I built the ETL pipeline. It extracts records from that API and transforms them by converting each `sku_id` to a string and adding the "SPTBG-" prefix. It then loads them into a unified SQLite table where `sku_id` is TEXT. Finally, I checked the results with curl:

```
$ curl -s http://127.0.0.1:5001/api/items/1      ->  "sku_id":1
$ curl -s -X POST http://127.0.0.1:5002/api/etl/run
{"items_loaded":100,"orders_loaded":100,"status":"ok"}
$ curl -s http://127.0.0.1:5002/api/transactions/1    ->  "sku_id":"SPTBG-1","source_type":"items"
$ curl -s http://127.0.0.1:5002/api/transactions/101  ->  "sku_id":"SPTBG-63","source_type":"orders"
```

All 200 unified rows had the prefix, and the source API still sent integers.

**Surprises.** The old database broke the new version. SQLite can't change a column's type in place, so the file had to be deleted and recreated.

**Evolution.** My first version kept separate items and orders tables. The second combined them into one table, with `source_type` marking where each row came from. It also refreshes the table on every run, so rerunning the ETL doesn't duplicate rows.

**Next.** I now understand ETL better: transform data at one point and leave the source unchanged. I'd like to learn how real systems handle schema migrations and incremental loads.
