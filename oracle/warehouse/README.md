# M4 / warehouse

SQL client and a development schema with test staging rows. Build dimensions, product history, sales and inventory facts, reports and tuning plans.

- [ ] 1. Agree on keys with M2 and M3. Define product dates, unknown customer key 0 and fact grain.
- [ ] 2. Build dimensions with synthetic rows. Prepare the two product versions and the revenue query.
- [ ] 3. Load the two accepted sales. Confirm the category changes at midnight and revenue totals 280.00.
- [ ] 4. Load product history and facts. Compare accepted sales with fact totals. Run all ten reports.
- [ ] 5. Give M5 the committed sales count and net amount. Save the query tuning evidence.
- [ ] 6. Compare fact totals before and after retry. Show both historical versions of one product.

See the [handoff contract](../../shared/contract.md) and [sample targets](../../tests/README.md).
