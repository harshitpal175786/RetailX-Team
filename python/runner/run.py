"""RetailX Phase 3. One serial writer per schema. No AWS calls."""

import argparse
import csv
import datetime as dt
import getpass
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for folder in (
    "python/profiling",
    "python/ingestion",
    "aws/glue/pyspark",
    "reconciliation",
):
    sys.path.append(str(ROOT / folder))
from profile_inputs import inputs, inventory
from load_raw import KEYS, load
from balance import reconcile, quality
from export import export_sales


def log(status, **fields):
    print(json.dumps(dict(status=status, **fields)), flush=True)


def rx_date(value, kind):
    if not value:
        return None
    try:
        if kind in ("sales", "customer_activity"):
            return (
                dt.datetime.fromisoformat(value).isoformat(" ")
                if re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", value)
                else None
            )
        return dt.date.fromisoformat(value).isoformat() if len(value) == 10 else None
    except ValueError:
        return None


def connect(oracle, work):
    if oracle:
        import oracledb

        db = oracledb.connect(
            user=os.environ["ORACLE_USER"],
            dsn=os.environ["ORACLE_DSN"],
            password=getpass.getpass("Oracle password: "),
        )
        db.cursor().execute("ALTER SESSION SET NLS_NUMERIC_CHARACTERS='.,'")
        return db
    db = sqlite3.connect(work / "offline.db")
    db.execute("PRAGMA foreign_keys=ON")
    db.create_function("rx_day_string", 1, lambda s: s[:10] if s else None)
    db.create_function("rx_date", 2, rx_date)
    db.create_function(
        "rx_number",
        1,
        lambda v: float(v) if v and re.fullmatch(r"-?\d+(?:\.\d+)?", v) else None,
    )
    return db


def sql(path):
    return (ROOT / "oracle" / path).read_text().strip()


def statements(path):
    return [s.strip() for s in sql(path).split(";") if s.strip()]


def install(db, oracle, wp2=False):
    cur = db.cursor()
    for path in (
        "raw/01_tables.sql",
        "staging/02_tables.sql",
        "rejects/03_outcomes.sql",
    ):
        for stmt in statements(path):
            cur.execute(stmt)
    if oracle:
        for stmt in sql("plsql/04_validate.sql").split("\n/"):
            if stmt.strip():
                cur.execute(stmt.strip())
        cur.execute("SELECT name,line,text FROM user_errors WHERE name LIKE 'RX_%'")
        errors = cur.fetchall()
        if errors:
            raise RuntimeError(errors)
    else:
        for table in ("rx_raw", "rx_files"):
            for action in ("UPDATE", "DELETE"):
                cur.execute(f"""CREATE TRIGGER {table}_{action}_immutable BEFORE {action} ON {table}
                            BEGIN SELECT RAISE(ABORT, 'Landing data is append-only'); END""")
    if wp2:
        db.commit()
        return
    install_warehouse(db, oracle)


def install_warehouse(db, oracle):
    cur = db.cursor()
    for statement in statements("warehouse/dimensions/05_dimensions.sql"):
        cur.execute(statement)
    dates = [dt.date(2026, 10, d) for d in range(1, 32)]
    cur.executemany(
        "INSERT INTO dim_date VALUES " + ("(:1,:2,:3)" if oracle else "(?,?,?)"),
        [(d if oracle else d.isoformat(), "2026-10", "2026-Q4") for d in dates],
    )
    db.commit()


def load_warehouse(cur, batch):
    for path in (
        "warehouse/scd2/06_products.sql",
        "warehouse/facts/07_facts.sql",
        "warehouse/activity/08_activity.sql",
    ):
        for stmt in statements(path):
            cur.execute(stmt, dict(batch=batch))


def run(
    folder,
    work,
    batch,
    events="arrow",
    oracle=False,
    init=False,
    wp2=False,
    connection=None,
):
    if not re.fullmatch("[A-Za-z0-9_-]{1,64}", batch):
        raise ValueError("Use a short alphanumeric batch ID")
    folder, work = Path(folder).resolve(), Path(work).resolve()
    out = work / batch
    out.mkdir(parents=True, exist_ok=True)
    fresh = not oracle and not (work / "offline.db").exists()
    db = connect(oracle, work) if connection is None else connection
    try:
        if fresh or (oracle and init):
            install(db, oracle, wp2)
        cur = db.cursor()
        cur.execute("SELECT dataset,file_id,batch_id FROM rx_files")
        seen = {(k, h): b for k, h, b in cur.fetchall()}
        incoming = {(k, h) for p, k, h in inputs(folder)}
        existing = {key for key, b in seen.items() if b == batch}
        if existing and existing != incoming:
            raise ValueError("Changed delivery under existing batch ID. Use a new ID.")
        if incoming.issubset(seen):
            result = dict(
                status="replay",
                batch=batch,
                added=0,
                original_batches=sorted({seen[k] for k in incoming}),
            )
            log(**result)
            return result
        if incoming.intersection(seen):
            raise ValueError(
                "Mixed replay and new files. Isolate the new files in a separate delivery."
            )
        files = list(inventory(folder))
        if len(incoming) != len(files):
            raise ValueError(
                "Repeated file content within delivery. Separate the duplicate."
            )
        (out / "profile.json").write_text(json.dumps(files, indent=2))
        log(
            "profiled",
            batch=batch,
            files=len(files),
            rows=sum(f["source_count"] for f in files),
        )
        if not oracle:
            db.execute("BEGIN IMMEDIATE")
        for meta in files:
            load(db.cursor(), batch, folder, meta, out, events, oracle)
            log(
                "landed",
                batch=batch,
                dataset=meta["dataset"],
                file_id=meta["file_id"],
                rows=meta["source_count"],
            )
        if incoming != {(k, h) for p, k, h in inputs(folder)}:
            raise ValueError("Source changed during load")
        cur.execute(sql("staging/convert.sql"), dict(batch=batch))
        ordered = list(KEYS) + sorted({k for k, h in incoming} - set(KEYS))
        for kind in ordered:
            cur.execute(sql("validation/classify.sql"), dict(batch=batch, kind=kind))
        if oracle:
            cur.callproc("rx_assert_batch", [batch])
        if wp2:
            from wp2_balance import audit

            result = audit(cur, batch, out)
            quality(cur, batch, out)
            db.commit()
            result.update(
                status="committed",
                batch=batch,
                engine="oracle" if oracle else "sqlite",
                events=events,
            )
            (out / "wp2.json").write_text(json.dumps(result, indent=2))
            log(**result)
            return result
        load_warehouse(cur, batch)
        result = reconcile(cur, batch, out)
        for n, stmt in enumerate(statements("analytics/analytical_queries.sql"), 1):
            cur.execute(stmt)
            with (out / f"report_{n:02}.csv").open("w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([col[0] for col in cur.description])
                writer.writerows(cur)
        quality(cur, batch, out)
        manifest = export_sales(cur, batch, out, result)
        db.commit()
        (out / "release.json").write_text(json.dumps(manifest, indent=2))
        result.update(
            status="committed",
            batch=batch,
            engine="oracle" if oracle else "sqlite",
            events=events,
        )
        (out / "result.json").write_text(json.dumps(result, indent=2))
        log(**result)
        return result
    except Exception as e:
        db.rollback()
        log("failed", batch=batch, error=type(e).__name__)
        raise
    finally:
        if connection is None:
            db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--events", choices=["arrow", "spark"], default="arrow")
    parser.add_argument("--oracle", action="store_true")
    parser.add_argument(
        "--wp2",
        action="store_true",
        help="Stop at staging and reconciliation in a dedicated schema",
    )
    parser.add_argument(
        "--init",
        action="store_true",
        help="One-time Oracle setup in a new empty schema",
    )
    run(**vars(parser.parse_args()))
