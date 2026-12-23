# WP4 | Analytics verification

All ten [queries](../../oracle/analytics/analytical_queries.sql) ran on the October SQLite warehouse. [The independent checker](../../python/runner/wp4.py) reconstructs the expected row sets from the facts and dimensions using integer cents and compares the rows, including duplicates. [Validation counts](validation.json) cover all 299,055 sales and 2,141,334,875.63 net.

| Report | Result |
|---|---|
| 01 City and month | Six cities. Varanasi leads with 500,944,900.06. |
| 02 Store leaders | 90 rows across 30 stores. Group all product versions together and break ties by product ID. |
| 03 Daily trend | 31 calendar days. An uncovered date has null revenue. The running sum carries forward. |
| 04 Above city average | 5,665 identified buyers above the mean spend of buyers in their home city. |
| 05 Repeat buyers | 12,000 known customers with more than five accepted transactions. |
| 06 Quarter totals | Six city rows, one quarter subtotal and one grand total. |
| 07 Pivot | Six historical categories by store city. Pune is retained for the synthetic pilot. |
| 08 Missing sales | All 30 exceptions are on 31 October, a missing source file. No confirmed store closure follows from this. |
| 09 Inventory | 27,061 store/product combinations with movements. 5,478 negative net changes under the zero-opening assumption. Confirm opening stock and movement signs before interpreting these as shortages. |
| 10 Second place | P00995 with 3,845,722.15. DENSE_RANK includes all ties. |

## Tuning report 8

The controlled [baseline](../../oracle/analytics/before_no_sales.sql) disables index access to fact_sales in SQLite. The normal plan uses the existing composite index rx_sales_daily on (store_id, date_key). This enables a direct lookup per store and date. After one warmup the checker alternates execution order over three timed pairs, including fetching all rows. Each pair returned identical results. Median times were 15,988.658 ms for the forced scan and 1.824 ms for the covering lookup. These compare two access paths on this computer. They are not Oracle timings or a new index deployment. See [plans and measurements](plans.json).

## Reproduce

From the repository root with the local dependencies installed, use the first command only for a new checkout. Use a dedicated clean work folder.

```sh
python3 python/runner/run.py --folder oracle/raw/source --work work/full --batch oct26_v1
python3 python/runner/wp4.py --work work/full
```

For the existing WP3 database, use work/wp3full instead of work/full. Results appear in the wp4 subfolder. The unindexed comparison can take several minutes.

After WP3 is loaded on Oracle, set ORACLE_USER and ORACLE_DSN and run `python3 python/runner/wp4.py --oracle --work work/oracle-reports`. Capture native access plans with [the Oracle worksheet](../../oracle/analytics/tune_no_sales.sql). This step remains pending.
