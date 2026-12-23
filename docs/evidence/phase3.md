# Phase 3 | Offline verification

The local test used SQLite and PyArrow. It ran the shared staging, validation, warehouse and analytics SQL. It did not run Oracle PL/SQL or the Spark JVM. The Spark gateway was denied a local socket and no Oracle endpoint was configured. AWS was not used.

| Check | Synthetic pilot | October delivery |
|---|---:|---:|
| Source files | 9 | 38 |
| Input records | 12 | 384,160 |
| Sales input | 4 | 300,500 |
| Accepted sales | 2 | 299,055 |
| Rejected sales | 1 | 950 |
| Quarantined sales | 1 | 495 |
| Sales net | 280.00 | 2,141,334,875.63 |
| Inventory movements | 2 | 50,000 |
| Activity events | 1 | 20,000 |
| Additional facts on replay | 0 | 0 |

The October quarantine consists of 493 duplicate copies and both rows of one unresolved valid conflict. Across all datasets 382,715 records were accepted. File balances match. Both Parquet exports were read back to confirm unique transaction IDs, counts and decimal net totals. SQLite reported no foreign key violations or sales joined to product versions outside their validity range.

The warehouse has 1,380 product versions. Report 8 flags missing 31 October coverage. Report 9 sums signed changes assuming zero opening stock. Review the 8,818 positive SALE deltas with the source owner before treating that result as physical stock.

Tests cover a malformed JSON line, conflicting copies, validation boundaries, replay after a rename, schema variation, a forced reconciliation failure with rollback and successful retry, and a mocked cloud contract check. See [the test file](../../tests/test_phase3.py) and [the run instructions](../phase3.md).
