# WP3 warehouse

The sales grain is one accepted transaction per transaction ID.

Install [01_star_schema.sql](dimensions/01_star_schema.sql) and
[02_warehouse_load.sql](scd2/02_warehouse_load.sql) once in the WP2 schema,
or run [install_wp3.sql](../install_wp3.sql) with a script runner supporting
SQL*Plus includes. DDL commits implicitly. Check that both package objects
for RETAILX_WAREHOUSE are VALID before loading.

## Sample

Run the complete block in the same Oracle worksheet connection, then commit
only if it succeeds. On failure, roll back the transaction.

```sql
BEGIN
  retailx_warehouse.load_batch('sample_v1');
  retailx_warehouse.reconcile('sample_v1');
END;
/
COMMIT;
```

Run [03_verify.sql](validation/03_verify.sql). The sample should show two
sales totaling 280.00. The first sale uses Sports at list price 100.00.
The sale at midnight on 16 October uses Electronics at list price 120.00
and has a recorded net of 100.00. Its missing customer maps to key 0.
Run the load block again and compare counts and sums to demonstrate replay.

## Full batch

After the sample passes, use the same block with `oct26_v1`. Change the
batch literals in the verification script as well. The previously observed
WP2 accepted sales count was 299,055 and net was 2,141,334,876.00.
The package checks count, exact decimal net, and per-transaction amounts
before returning. The caller owns the commit or rollback.

## History and assumptions

Product baseline records begin at 1900-01-01 because the source has no
earlier effective date. Updates use India local midnight and half-open
intervals [valid_from, valid_to). Category, name, cost, list price and
supplier changes create versions. Sales use their recorded selling price
and the version valid at the transaction timestamp. Backdated changes that
would alter committed facts are rejected for review.

Missing customer IDs use key 0. Other missing or unmapped sales dimensions
cause reconciliation to fail. The other dimensions retain their first
loaded attributes. Load batches serially in the project schema. Existing
facts are never overwritten. Cross-batch transaction ID reuse fails
reconciliation and requires review.
