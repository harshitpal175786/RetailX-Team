from decimal import Decimal
import json


def reconcile(cur, batch, out):
    def rows(query):
        cur.execute(query, dict(batch=batch))
        return cur.fetchall()

    files = rows("""SELECT f.filename, f.source_count,
       SUM(CASE WHEN outcome='ACCEPTED' THEN 1 ELSE 0 END),
       SUM(CASE WHEN outcome='REJECTED' THEN 1 ELSE 0 END),
       SUM(CASE WHEN outcome='QUARANTINED' THEN 1 ELSE 0 END)
       FROM rx_files f LEFT JOIN rx_outcome o ON o.dataset=f.dataset AND o.file_id=f.file_id
       WHERE f.batch_id=:batch GROUP BY f.filename,f.source_count ORDER BY f.filename""")
    if any(n != a + r + q for _, n, a, r, q in files):
        raise ValueError("File reconciliation failed")
    (out / "balance.json").write_text(
        json.dumps(
            [
                dict(filename=f, source=n, accepted=a, rejected=r, quarantined=q)
                for f, n, a, r, q in files
            ],
            indent=2,
        )
    )
    issues = rows("""SELECT dataset,reason,COUNT(*),MIN(business_id) FROM rx_outcome
                   WHERE batch_id=:batch AND reason IS NOT NULL GROUP BY dataset,reason ORDER BY dataset,reason""")
    (out / "issues.json").write_text(
        json.dumps(
            [dict(dataset=d, reason=r, count=n, example_id=k) for d, r, n, k in issues],
            indent=2,
        )
    )
    totals = {}
    for kind, table in (
        ("sales", "fact_sales"),
        ("inventory_movements", "fact_inventory"),
        ("customer_activity", "fact_activity"),
    ):
        target = rows(f"SELECT COUNT(*) FROM {table} WHERE batch_id=:batch")[0][0]
        expected = rows(
            f"SELECT COUNT(*) FROM rx_accepted WHERE batch_id=:batch AND dataset='{kind}'"
        )[0][0]
        if expected != target:
            raise ValueError("Missing dimension or fact for " + kind)
        totals[kind] = target
    source = rows(
        "SELECT COALESCE(SUM(ROUND(net*100)),0) FROM rx_accepted WHERE dataset='sales' AND batch_id=:batch"
    )[0][0]
    target = rows(
        "SELECT COALESCE(SUM(ROUND(net_amount*100)),0) FROM fact_sales WHERE batch_id=:batch"
    )[0][0]
    if source != target:
        raise ValueError("Net revenue does not reconcile")
    totals["net_amount"] = str(Decimal(int(target)).scaleb(-2))
    return totals


def quality(cur, batch, out):
    """Independent indicators may overlap. Outcome counts remain exclusive."""
    cur.execute(
        """SELECT dataset,reason,COUNT(*),MIN(business_id) FROM rx_outcome
                WHERE batch_id=:batch AND reason IS NOT NULL GROUP BY dataset,reason
                ORDER BY dataset,reason""",
        dict(batch=batch),
    )
    issues = cur.fetchall()
    for dataset, reason, condition in (
        ("sales", "BLANK_CUSTOMER", "customer_id IS NULL"),
        ("sales", "NET_MISMATCH", "ROUND(ABS(net-gross*(1-discount_rate)),9)>0.005"),
        ("inventory_movements", "POSITIVE_SALE_DELTA", "event_type='SALE' AND qty>0"),
    ):
        cur.execute(
            f"""SELECT COUNT(*),MIN(business_id) FROM rx_stage
                     WHERE batch_id=:batch AND dataset=:kind AND {condition}""",
            dict(batch=batch, kind=dataset),
        )
        count, example = cur.fetchone()
        if count:
            issues.append((dataset, reason, count, example))
    impacts = {
        "BAD_DATE": "Exclude invalid dates from trends.",
        "BAD_PRICE": "Negative or malformed selling prices distort revenue.",
        "BAD_DISCOUNT": "A discount outside 0 to 1 makes the net unreliable.",
        "BAD_QUANTITY": "Reject nonpositive or fractional units.",
        "UNKNOWN_PRODUCT": "No product version can be assigned.",
        "DUPLICATE": "Keep one valid copy to prevent double counting.",
        "KEY_CONFLICT": "Hold all competing valid versions for review.",
        "BLANK_CUSTOMER": "Keep otherwise valid sales under customer 0.",
        "NET_MISMATCH": "Reconcile against the source net only after validation.",
        "POSITIVE_SALE_DELTA": "Verify sign convention before treating movement as stock. Keep the supplied signs.",
    }
    lines = [
        "# Batch quality checks",
        "",
        "The first reason per excluded row is followed by overlapping diagnostics. Use balance.json for totals.",
        "",
        "| Dataset | Indicator | Rows | Example ID | Impact or action |",
        "|---|---|---:|---|---|",
    ]
    for dataset, reason, n, key in issues:
        safe_key = str(key or "missing").replace("|", "").replace("\n", " ")
        lines.append(
            f"| {dataset} | {reason} | {n} | {safe_key} | {impacts.get(reason, 'Inspect the original row in rx_rejects.')} |"
        )
    (out / "quality.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
