"""Build an immutable input inventory. Counts exclude the header, never the data."""

import csv
import hashlib
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "tests/sample"


def dataset(name):
    if name.startswith("sales_"):
        return "sales"
    if name.startswith("products_update_"):
        return "product_updates"
    return Path(name).stem


def inputs(folder):
    files = sorted(p for p in Path(folder).iterdir() if p.suffix in (".csv", ".jsonl"))
    if not files:
        raise ValueError("Empty input directory")
    for p in files:
        kind = dataset(p.name)
        yield p, kind, hashlib.sha256(p.read_bytes()).hexdigest()


def records(p):
    with p.open(encoding="utf-8-sig", newline="") as stream:
        if p.suffix == ".jsonl":
            for line in stream:
                try:
                    obj = json.loads(line)
                except ValueError:
                    obj = None
                yield line, obj if isinstance(obj, dict) else {}
        else:
            # csv.reader can consume multiple physical lines for a quoted record.
            raw = []

            def lines():
                for line in stream:
                    raw.append(line)
                    yield line

            reader = csv.reader(lines())
            header = next(reader)
            raw.clear()
            for values in reader:
                yield (
                    "".join(raw),
                    dict(zip(header, values)) if len(header) == len(values) else {},
                )
                raw.clear()


def inventory(folder):
    expected = {}
    for sample in SAMPLE.glob("*.csv"):
        with sample.open() as f:
            expected[dataset(sample.name)] = next(csv.reader(f))
    for p, kind, digest in inputs(folder):
        if p.suffix == ".csv":
            with p.open(encoding="utf-8-sig", newline="") as f:
                header = next(csv.reader(f), [])
            valid = kind in expected and header == expected[kind]
        else:
            header = [
                "event_id",
                "event_ts",
                "customer_id",
                "event_type",
                "device",
                "context",
            ]
            valid = p.name == "customer_activity.jsonl"
        rows = [r for _, r in records(p)]
        df = (
            pd.json_normalize(rows)
            if p.suffix == ".jsonl"
            else pd.DataFrame(rows, columns=header)
        )
        df = df.replace("", None)
        columns = {}
        for k in df:
            col = df[k]
            values = col.dropna()
            typ = "text"
            extra = {}
            if k.endswith(("_ts", "_date", "_from")):
                timed = k in ("event_ts", "transaction_ts")
                fmt = "%Y-%m-%d %H:%M:%S" if timed else "%Y-%m-%d"
                parsed = pd.to_datetime(values, format=fmt, errors="coerce")
                extra["invalid_temporal_values"] = int(parsed.isna().sum())
                if parsed.notna().any():
                    typ = "timestamp" if timed else "date"
            elif len(values) and pd.to_numeric(values, errors="coerce").notna().all():
                typ = (
                    "integer"
                    if values.astype(str).str.fullmatch(r"[+-]?\d+").all()
                    else "decimal"
                )
            columns[k] = dict(
                type=typ,
                null_count=int(col.isna().sum()),
                **extra,
                null_rate=round(float(col.isna().mean()), 6) if rows else None,
            )
        yield dict(
            filename=p.name,
            dataset=kind,
            file_id=digest,
            size=p.stat().st_size,
            source_count=len(rows),
            columns=columns,
            schema_ok=valid,
            repeated_ids=int(df[header[0]].duplicated().sum())
            if header and header[0] in df
            else 0,
        )


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser()
    cli.add_argument("folder")
    print(json.dumps(list(inventory(cli.parse_args().folder)), indent=2))
