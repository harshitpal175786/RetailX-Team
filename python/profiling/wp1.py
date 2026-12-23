"""Read-only RetailX investigation of the fingerprinted October source package."""

import csv
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from profile_inputs import ROOT, inputs, inventory, records

SOURCE = ROOT / "oracle/raw/source"
REPORT = ROOT / "docs/wp1"
IMPACT = {
    "Identical extra copy": "Inflates bill counts and revenue. Retain one eligible copy and quarantine extras.",
    "Conflicting extra copy": "One ID can imply different revenue, date or buyer. Validate each version first, then hold unresolved conflicts.",
    "Invalid timestamp": "Cannot assign a reporting date or product version. Reject without guessing a date.",
    "Nonpositive quantity": "Corrupts units sold. Reject unless a separate returns workflow applies.",
    "Negative unit price": "Understates sales. Reject the transaction.",
    "Discount outside 0–1": "Applies an impossible discount. Reject the transaction.",
    "Unknown product": "No valid category or product version. Reject and investigate the master.",
    "Net mismatch": "Reported revenue disagrees with the formula. Flag the disagreement and reject an invalid sale once.",
    "Blank customer": "Allowed by the dictionary. Use key 0 and exclude from buyer-level KPIs.",
    "Positive SALE movement": "May overstate inventory. Preserve the supplied sign and confirm the convention with operations.",
}


def verify():
    expected = json.loads((ROOT / "shared/source_files.json").read_text())
    actual = {
        p.name: {"sha256": h, "bytes": p.stat().st_size} for p, _, h in inputs(SOURCE)
    }
    if actual != expected:
        raise ValueError("Original package differs from shared/source_files.json")


def investigate():
    products = {row["product_id"] for _, row in records(SOURCE / "products.csv")}
    seen, counts, examples = {}, Counter(), {}
    for path, kind, _ in inputs(SOURCE):
        if kind not in {"sales", "inventory_movements"}:
            continue
        for pos, (_, r) in enumerate(records(path), 1):
            key = r.get("transaction_id") or r.get("movement_id")
            location = f"`{path.name}` row {pos}"

            def flag(name, detail):
                counts[name] += 1
                examples.setdefault(name, f"{key} at {location} · {detail}")

            if kind == "inventory_movements":
                if r["movement_type"] == "SALE" and int(r["quantity_delta"]) > 0:
                    flag("Positive SALE movement", "+" + r["quantity_delta"])
                continue
            values = tuple(r.values())
            if key in seen:
                original, where = seen[key]
                diff = [k for k, a, b in zip(r, original, values) if a != b]
                if diff:
                    flag(
                        "Conflicting extra copy",
                        f"{', '.join(diff)} differs from {where}",
                    )
                else:
                    flag("Identical extra copy", "matches " + where)
            else:
                seen[key] = values, location
            try:
                datetime.fromisoformat(r["transaction_ts"])
            except ValueError:
                flag("Invalid timestamp", r["transaction_ts"])
            if int(r["quantity"]) <= 0:
                flag("Nonpositive quantity", r["quantity"])
            if Decimal(r["unit_price"]) < 0:
                flag("Negative unit price", r["unit_price"])
            rate = Decimal(r["discount_pct"])
            if not 0 <= rate <= 1:
                flag("Discount outside 0–1", str(rate))
            if r["product_id"] not in products:
                flag("Unknown product", r["product_id"])
            expected = Decimal(r["gross_amount"]) * (1 - rate)
            if abs(expected - Decimal(r["net_amount"])) > Decimal("0.005"):
                flag("Net mismatch", f"supplied {r['net_amount']}, computed {expected}")
            if not r["customer_id"]:
                flag("Blank customer", "empty customer_id")
    return len(seen), counts, examples


def generate():
    verify()
    profiles = list(inventory(SOURCE))
    distinct, counts, examples = investigate()
    verify()
    REPORT.mkdir(parents=True, exist_ok=True)
    with (
        (REPORT / "inventory.csv").open("w", encoding="utf-8", newline="") as f,
        (REPORT / "columns.csv").open("w", encoding="utf-8", newline="") as g,
    ):
        files, columns = (
            csv.writer(f, lineterminator="\n"),
            csv.writer(g, lineterminator="\n"),
        )
        files.writerow(
            [
                "filename",
                "dataset",
                "bytes",
                "data_rows",
                "field_count",
                "fields",
                "sha256",
            ]
        )
        columns.writerow(
            [
                "filename",
                "field",
                "inferred_type",
                "null_count",
                "null_rate",
                "invalid_temporal_values",
            ]
        )
        for item in profiles:
            fields = item["columns"]
            files.writerow(
                [
                    item["filename"],
                    item["dataset"],
                    item["size"],
                    item["source_count"],
                    len(fields),
                    ";".join(fields),
                    item["file_id"],
                ]
            )
            for field, info in fields.items():
                columns.writerow(
                    [
                        item["filename"],
                        field,
                        info["type"],
                        info["null_count"],
                        info["null_rate"],
                        info.get("invalid_temporal_values", ""),
                    ]
                )
    total = sum(i["source_count"] for i in profiles)
    lines = [
        "# WP1 · RetailX data investigation",
        "",
        f"**{len(profiles)} files · {total:,} records · {distinct:,} distinct sales IDs.** All original file sizes and SHA-256 fingerprints matched before and after profiling.",
        "",
        "October revenue can be reconciled for the supplied records. Treat 31 October as an unconfirmed delivery day. There are dated files for 1–30 October and a separate file named `sales_31-31-2026.csv` containing invalid timestamps. Its name does not establish that those rows belong to 31 October.",
        "",
        "## Inventory",
        "",
        "See [all file sizes, counts, columns and hashes](inventory.csv), [per-column types and null rates](columns.csv) and [keys, grain and field lineage](lineage.md).",
        "",
        "| Dataset | Files | Data rows | Bytes | Fields per file |",
        "|---|---:|---:|---:|---:|",
    ]
    for kind in sorted({x["dataset"] for x in profiles}):
        group = [p for p in profiles if p["dataset"] == kind]
        lengths = sorted({len(p["columns"]) for p in group})
        lines.append(
            f"| {kind} | {len(group)} | {sum(p['source_count'] for p in group):,} | {sum(p['size'] for p in group):,} | {', '.join(map(str, lengths))} |"
        )
    lines += [
        "",
        "Rows exclude CSV headers. Each JSONL line is one event and nested fields use dotted names. A null rate is the fraction of records with an empty or missing value, rounded to six decimal places. The text `None` is a campaign label. Dates are checked against the observed format. A date candidate with no valid values is reported as text.",
        "",
        "## Findings and impact",
        "",
        "Examples use one-based records after the header. Checks overlap. For instance, a discount above 1 can also cause a net mismatch. Counts below must not be added as rejects.",
        "",
        "| Finding | Count | Traceable example | Business impact and action |",
        "|---|---:|---|---|",
    ]
    for name, impact in IMPACT.items():
        lines.append(
            f"| {name} | {counts[name]:,} | {examples.get(name, '—')} | {impact} |"
        )
    lines += [
        "",
        "## How to interpret the counts",
        "",
        "The scan compares each repeat with the first row for that transaction ID in filename and row order. The 500 extra copies include 493 exact copies and seven changed copies. Six changed pairs have one invalid version. Both versions of T00174499 otherwise pass the rules, so both are held. A blank buyer is permitted and does not invalidate a sale.",
        "",
        "The net check compares the supplied amount with gross × (1 − discount) using decimal arithmetic and allows up to 0.005 for half-cent rounding. The [offline reconciliation](../evidence/phase3.md) classified 300,500 sales as 299,055 accepted, 950 rejected and 495 quarantined. Those counts are mutually exclusive. The separate net mismatch indicator adds no extra rejects.",
        "",
        "## Reproduce",
        "",
        "From the repository root, install Pandas and run `python3 python/profiling/wp1.py`. This command checks the original snapshot against `shared/source_files.json`, reads only the supplied sources and regenerates this report and the two CSV files. No database or AWS account is needed. The [lineage document](lineage.md) maps the implemented SQL and Python paths.",
    ]
    (REPORT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"{len(profiles)} files, {total:,} records, {sum(len(i['columns']) for i in profiles)} field profiles"
    )


if __name__ == "__main__":
    generate()
