"""Create a minimal local sales candidate, without customer information."""

from decimal import Decimal
import pyarrow as pa
import pyarrow.parquet as pq


def export_sales(cur, batch, out, result):
    target = out / "sales.parquet"
    schema = pa.schema(
        [("transaction_id", pa.string()), ("net_amount", pa.decimal128(18, 2))]
    )
    cur.execute(
        "SELECT transaction_id,net_amount FROM fact_sales WHERE batch_id=:batch",
        dict(batch=batch),
    )
    n = 0
    total = Decimal(0)
    with pq.ParquetWriter(target, schema) as writer:
        while True:
            rows = cur.fetchmany(5000)
            if not rows:
                break
            amounts = [
                Decimal(str(value)).quantize(Decimal("0.01")) for _, value in rows
            ]
            writer.write_table(
                pa.Table.from_arrays([[row[0] for row in rows], amounts], schema=schema)
            )
            n += len(rows)
            total += sum(amounts)
    if n != result["sales"] or total != Decimal(result["net_amount"]):
        raise ValueError("Parquet export differs from accepted sales")
    return dict(
        batch_id=batch,
        expected_count=n,
        expected_net=result["net_amount"],
        partition_key=f"processed/sales/batch_id={batch}/sales.parquet",
    )
