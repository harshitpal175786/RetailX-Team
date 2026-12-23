"""Parameterized local/S3 -> Oracle runner. Invoke with python -m python.runner.run_pipeline."""
import argparse
import getpass
import hashlib
import json
import logging
import os
from pathlib import Path
import sys
from datetime import datetime, timezone

from python.ingestion.load_raw import entity_for, load_file, parse_records, sources
from python.runner.batch_checkpoint import evaluate, write_new


class JsonFormatter(logging.Formatter):
    def format(self, record):
        data = {"timestamp": datetime.now(timezone.utc).isoformat(),
                "level": record.levelname, "event": record.getMessage()}
        for key in ("batch_id", "entity", "records", "files", "error_type", "error_code"):
            if hasattr(record, key):
                data[key] = getattr(record, key)
        return json.dumps(data, separators=(",", ":"))


def error_code(exc):
    return getattr(exc.args[0], "full_code", None) if exc.args else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--root")
    source.add_argument("--bucket")
    parser.add_argument("--prefix", default="raw/")
    parser.add_argument("--batch", required=True)
    parser.add_argument("--manifest", help="Write or verify a private manifest at this path")
    parser.add_argument("--execute", action="store_true", help="Load and validate in Oracle")
    parser.add_argument("--warehouse", action="store_true", help="Also load and reconcile warehouse")
    parser.add_argument("--checkpoint-baseline", help="Closed-batch snapshot for the WP7 gate")
    parser.add_argument("--checkpoint-report", help="New JSON report path for the WP7 gate")
    args = parser.parse_args()
    if args.root and not Path(args.root).is_dir():
        parser.error("--root must be an existing directory")
    if args.warehouse and not args.execute:
        parser.error("--warehouse requires --execute")
    if bool(args.checkpoint_baseline) != bool(args.checkpoint_report):
        parser.error("Supply both checkpoint arguments")
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    log = logging.getLogger("retailx")
    ctx = {"batch_id": args.batch}
    try:
        inputs = list(sources(args.root, args.bucket, args.prefix))
        if not inputs:
            raise ValueError("No inputs")
        entries = []
        checkpoint_entries = []
        for name, uri, raw in inputs:
            entity = entity_for(name)
            schema_error, rows = parse_records(entity, raw)
            entries.append({"batch_id": args.batch, "dataset": entity,
                            "file_id": hashlib.sha256(raw).hexdigest(), "filename": name,
                            "raw_uri": uri, "source_count": len(rows), "schema_version": "v1"})
            checkpoint_entries.append({"entity": entity, "filename": name,
                                       "file_id": hashlib.sha256(raw).hexdigest(),
                                       "source_count": len(rows),
                                       "schema_error": "SCHEMA_DRIFT" if schema_error else
                                       ("PARSE_ERROR" if any(r[3] for r in rows) else None)})
        entries.sort(key=lambda e: (e["dataset"], e["filename"], e["file_id"]))
        if len({(e["dataset"], e["filename"]) for e in entries}) != len(entries):
            raise ValueError("Repeated filename")
        if args.manifest:
            path = Path(args.manifest)
            if path.exists():
                if json.loads(path.read_text(encoding="utf-8")) != entries:
                    raise ValueError("Manifest mismatch")
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
        log.info("manifest_ready", extra={**ctx, "files": len(entries),
                 "records": sum(e["source_count"] for e in entries)})
        if args.checkpoint_baseline:
            baseline = json.loads(Path(args.checkpoint_baseline).read_text(encoding="utf-8"))
            report = evaluate(baseline, args.batch, sorted(
                checkpoint_entries, key=lambda e: (e["entity"], e["filename"], e["file_id"])))
            write_new(args.checkpoint_report, report)
            if report["status"] == "HOLD":
                log.warning("checkpoint_held", extra={**ctx, "records": report["quarantined_count"] or 0})
                return 2
            log.info("checkpoint_ready", extra=ctx)
        if not args.execute:
            return 0
        import oracledb
        password = os.getenv("ORACLE_PASSWORD") or getpass.getpass("Oracle password: ")
        with oracledb.connect(user=os.environ["ORACLE_USER"], password=password,
                              dsn=os.environ["ORACLE_DSN"]) as conn:
            try:
                with conn.cursor() as cur:
                    cur.execute("SELECT entity,filename,file_id FROM retailx_source_file WHERE batch_id=:b",
                                b=args.batch)
                    existing = set(cur.fetchall())
                expected = {(e["dataset"], e["filename"], e["file_id"]) for e in entries}
                if existing and existing != expected:
                    raise ValueError("Existing batch manifest differs")
                for name, uri, raw in inputs:
                    load_file(conn, args.batch, name, uri, raw)
                conn.commit()
                log.info("raw_committed", extra=ctx)
                with conn.cursor() as cur:
                    cur.callproc("retailx_quality.validate_batch", [args.batch])
                    if args.warehouse:
                        cur.callproc("retailx_warehouse.load_batch", [args.batch])
                    cur.execute("""SELECT status,COUNT(*) FROM retailx_outcome
                                   WHERE batch_id=:b GROUP BY status""", b=args.batch)
                    counts = dict(cur.fetchall())
                    if set(counts) - {"A", "R", "Q"} or sum(counts.values()) != sum(e["source_count"] for e in entries):
                        raise ValueError("Outcome reconciliation failed")
                conn.commit()
                for status, count in sorted(counts.items()):
                    log.info("outcome_" + status, extra={**ctx, "records": count})
                log.info("validation_committed", extra=ctx)
            except Exception:
                conn.rollback()
                raise
        return 0
    except Exception as exc:
        log.error("pipeline_failed", extra={**ctx, "error_type": type(exc).__name__,
                                          "error_code": error_code(exc)})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
