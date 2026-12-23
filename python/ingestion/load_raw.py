"""Bound array inserts. Preserve all inputs, including invalid rows."""

import hashlib
import json
import pyarrow.parquet as pq
from profile_inputs import records
from flatten_events import flatten

KEYS = dict(
    suppliers="supplier_id",
    customers="customer_id",
    stores="store_id",
    products="product_id",
    product_updates="product_id",
    sales="transaction_id",
    inventory_movements="movement_id",
    customer_activity="event_id",
)


def first(row, *keys):
    return next((row[k] for k in keys if k in row), None)


def load(cursor, batch, folder, meta, work, engine, oracle):
    kind, file_id = meta["dataset"], meta["file_id"]
    path = folder / meta["filename"]
    binds = ",".join(":" + str(i + 1) if oracle else "?" for i in range(6))
    cursor.execute(
        f"""INSERT INTO rx_files(dataset,file_id,filename,batch_id,source_count,schema_ok)
                       VALUES({binds})""",
        (kind, file_id, path.name, batch, meta["source_count"], int(meta["schema_ok"])),
    )
    events = None
    if kind == "customer_activity":
        parquet = work / "events.parquet"
        flatten(path, parquet, engine)
        events = {x["row_no"]: x for x in pq.read_table(parquet).to_pylist()}
        if len(events) != meta["source_count"]:
            raise ValueError("Event line count mismatch")
    rows = []
    statement = (
        "INSERT INTO rx_raw VALUES ("
        + ",".join(":" + str(n) if oracle else "?" for n in range(1, 29))
        + ")"
    )
    if oracle:
        import oracledb

        cursor.setinputsizes(64, 64, 64, int, oracledb.DB_TYPE_CLOB, *([4000] * 23))
    for index, (payload, original) in enumerate(records(path), 1):
        fingerprint = hashlib.sha256(
            json.dumps(original, sort_keys=True).encode()
        ).hexdigest()
        r = events[index] if events is not None else original
        error = (
            "SCHEMA_DRIFT"
            if not meta["schema_ok"]
            else r.get("parse_error")
            if r
            else "FIELD_COUNT"
        )
        if error:
            r = {}
        values = [
            r.get(KEYS.get(kind)),
            r.get("store_id"),
            r.get("customer_id"),
            r.get("product_id"),
            r.get("supplier_id"),
            first(r, "customer_name", "product_name", "supplier_name", "store_name"),
            first(r, "city", "supplier_city"),
            r.get("category"),
            first(
                r,
                "transaction_ts",
                "movement_ts",
                "event_ts",
                "signup_date",
                "open_date",
                "effective_from",
            ),
            first(r, "quantity", "quantity_delta"),
            first(r, "unit_price", "list_price"),
            r.get("discount_pct"),
            r.get("gross_amount"),
            r.get("net_amount"),
            r.get("payment_method"),
            r.get("channel"),
            first(r, "event_type", "movement_type"),
            r.get("device_type"),
            r.get("device_os"),
            r.get("campaign"),
            r.get("context_source"),
        ]
        rows.append(
            (
                batch,
                kind,
                file_id,
                index,
                payload,
                error,
                *(v or None for v in values),
                fingerprint,
            )
        )
        if len(rows) == 500:
            cursor.executemany(statement, rows)
            rows.clear()
    if rows:
        cursor.executemany(statement, rows)
