# Oracle and AWS exchange

M2 and M5 test the route before M1 runs the combined batch. Record the selected method, test time, batch ID and result in the run notes.

## Default route through private S3

1. M3 writes flattened event records and failed parse records to a restricted exchange prefix using Glue and PySpark. Retain source line identity. Keep raw lines out of the analytics export.
2. M1 reads the completed exchange manifest from a machine with authorized Oracle access. Bind rows into M2's raw tables using the available Oracle client. If the environment only allows manual SQL uploads, test that supported import route on the pilot and document the manual boundary.
3. After the Oracle transaction commits, M1 sends approved-for-checking Parquet and aggregate control totals to the candidate prefix. M5 compares Athena results and publishes only verified batches.

## Optional JDBC route

Do not assume that Oracle FreeSQL exposes an external endpoint. Verify that Glue can reach the assigned database with an authorized connection and read the synthetic sample. Test a staging write and a replay in an isolated schema. If these checks fail, keep the S3 route. Use only one transport for each dataset and batch.
