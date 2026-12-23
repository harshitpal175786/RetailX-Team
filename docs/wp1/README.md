# WP1 · RetailX data investigation

**38 files · 384,160 records · 300,000 distinct sales IDs.** All original file sizes and SHA-256 fingerprints matched before and after profiling.

October revenue can be reconciled for the supplied records. Treat 31 October as an unconfirmed delivery day. There are dated files for 1–30 October and a separate file named `sales_31-31-2026.csv` containing invalid timestamps. Its name does not establish that those rows belong to 31 October.

## Inventory

See [all file sizes, counts, columns and hashes](inventory.csv), [per-column types and null rates](columns.csv) and [keys, grain and field lineage](lineage.md).

| Dataset | Files | Data rows | Bytes | Fields per file |
|---|---:|---:|---:|---:|
| customer_activity | 1 | 20,000 | 4,355,298 | 8 |
| customers | 1 | 12,000 | 926,736 | 6 |
| inventory_movements | 1 | 50,000 | 2,737,759 | 7 |
| product_updates | 1 | 180 | 11,477 | 7 |
| products | 1 | 1,200 | 62,674 | 6 |
| sales | 31 | 300,500 | 27,628,691 | 12 |
| stores | 1 | 30 | 1,452 | 5 |
| suppliers | 1 | 250 | 8,382 | 4 |

Rows exclude CSV headers. Each JSONL line is one event and nested fields use dotted names. A null rate is the fraction of records with an empty or missing value, rounded to six decimal places. The text `None` is a campaign label. Dates are checked against the observed format. A date candidate with no valid values is reported as text.

## Findings and impact

Examples use one-based records after the header. Checks overlap. For instance, a discount above 1 can also cause a net mismatch. Counts below must not be added as rejects.

| Finding | Count | Traceable example | Business impact and action |
|---|---:|---|---|
| Identical extra copy | 493 | T00022577 at `sales_2026-10-01.csv` row 9837 · matches `sales_2026-10-01.csv` row 699 | Inflates bill counts and revenue. Retain one eligible copy and quarantine extras. |
| Conflicting extra copy | 7 | T00174499 at `sales_2026-10-02.csv` row 9899 · customer_id differs from `sales_2026-10-02.csv` row 5709 | One ID can imply different revenue, date or buyer. Validate each version first, then hold unresolved conflicts. |
| Invalid timestamp | 150 | T00000657 at `sales_31-31-2026.csv` row 1 · 31/31/2026 | Cannot assign a reporting date or product version. Reject without guessing a date. |
| Nonpositive quantity | 200 | T00036009 at `sales_2026-10-01.csv` row 1128 · -3 | Corrupts units sold. Reject unless a separate returns workflow applies. |
| Negative unit price | 200 | T00064840 at `sales_2026-10-01.csv` row 2093 · -4326.12 | Understates sales. Reject the transaction. |
| Discount outside 0–1 | 200 | T00061672 at `sales_2026-10-01.csv` row 2003 · 1.25 | Applies an impossible discount. Reject the transaction. |
| Unknown product | 200 | T00103265 at `sales_2026-10-01.csv` row 3380 · P99999 | No valid category or product version. Reject and investigate the master. |
| Net mismatch | 200 | T00061672 at `sales_2026-10-01.csv` row 2003 · supplied 12676.69, computed -3521.3025 | Reported revenue disagrees with the formula. Flag the disagreement and reject an invalid sale once. |
| Blank customer | 250 | T00001436 at `sales_2026-10-01.csv` row 41 · empty customer_id | Allowed by the dictionary. Use key 0 and exclude from buyer-level KPIs. |
| Positive SALE movement | 8,818 | IM0000003 at `inventory_movements.csv` row 3 · +50 | May overstate inventory. Preserve the supplied sign and confirm the convention with operations. |

## How to interpret the counts

The scan compares each repeat with the first row for that transaction ID in filename and row order. The 500 extra copies include 493 exact copies and seven changed copies. Six changed pairs have one invalid version. Both versions of T00174499 otherwise pass the rules, so both are held. A blank buyer is permitted and does not invalidate a sale.

The net check compares the supplied amount with gross × (1 − discount) using decimal arithmetic and allows up to 0.005 for half-cent rounding. The [offline reconciliation](../evidence/phase3.md) classified 300,500 sales as 299,055 accepted, 950 rejected and 495 quarantined. Those counts are mutually exclusive. The separate net mismatch indicator adds no extra rejects.

## Reproduce

From the repository root, install Pandas and run `python3 python/profiling/wp1.py`. This command checks the original snapshot against `shared/source_files.json`, reads only the supplied sources and regenerates this report and the two CSV files. No database or AWS account is needed. The [lineage document](lineage.md) maps the implemented SQL and Python paths.
