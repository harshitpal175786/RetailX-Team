# WP4 analytics

Run [01_reports.sql](01_reports.sql) in the same Oracle schema as WP3.
The ten numbered SELECT statements use the full batch `oct26_v1`.
Run statements individually if your VS Code worksheet only executes a selection.
Report 8 uses the supplied inclusive range 1–30 October 2026 and considers
stores in the selected batch open on each date. Change the range for a
different calendar.

Report 9 requires [00_inventory_opening.sql](00_inventory_opening.sql) once.
Populate it only with authoritative opening balances for the same batch and
store/product pairs. The movement data alone cannot establish absolute stock.
Pairs without a balance return NULL and OPENING REQUIRED. Negative calculated
balances are flagged. The opening is immediately before movements on opening_date.

City in sales reports is the store city, while report 4 uses the customer's
home city and the mean spend of known purchasing customers in that city.
Report 2 breaks revenue ties by product ID. Report 10 returns all products
tied at the second distinct revenue amount. Report 7 lists the six source
store cities explicitly.

Run [05_validate.sql](05_validate.sql) and compare the report totals and
zero-exception checks. Inspect reports 4, 5 and 8 against their stated
criteria. Save the query outputs for submission.

## Tuning evidence

1. Run [02_tune_before.sql](02_tune_before.sql) and save the plan and revenue.
2. Run [03_tune_index.sql](03_tune_index.sql) once.
3. Run [04_tune_after.sql](04_tune_after.sql) and save the plan and revenue.
4. Compare plan operations, estimated cost and the two revenue values.

These are estimated plans. Oracle may choose a full scan for a small batch
or a different data distribution. Record the observed plan and any lack of
improvement. For runtime evidence, measure repeated executions under comparable
conditions in your Oracle environment.
