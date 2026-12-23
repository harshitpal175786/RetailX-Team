"""Promote one complete WP2 October snapshot. Replays re-audit committed facts."""
import argparse
import json
from contextlib import closing
from decimal import Decimal
from pathlib import Path

from run import connect, install_warehouse, load_warehouse, statements


def audit(cur,batch):
    def one(stmt):
        if ":batch" in stmt:
            cur.execute(stmt,dict(batch=batch))
        else:
            cur.execute(stmt)
        return cur.fetchone()[0]

    names = ["timeline_errors","source_version_errors","sales_errors","movement_errors","activity_errors"]
    checks = {k:one(q) for k,q in zip(names,statements("warehouse/verify.sql"),strict=True)}
    if any(checks.values()):
        raise ValueError(f"Historical or row-level mismatch: {checks}")
    counts={}
    for dataset,table in (("sales","fact_sales"),("inventory_movements","fact_inventory"),("customer_activity","fact_activity")):
        n=one(f"SELECT COUNT(*) FROM {table} WHERE batch_id=:batch")
        if n!=one(f"SELECT COUNT(*) FROM rx_accepted WHERE dataset='{dataset}' AND batch_id=:batch"):
            raise ValueError(f"{dataset} count mismatch")
        counts[table]=n
    versions=one("SELECT COUNT(*) FROM dim_product")
    if versions!=one("SELECT COUNT(*) FROM rx_accepted WHERE dataset IN ('products','product_updates') AND batch_id=:batch"):
        raise ValueError("Unexpected product versions")
    if one("SELECT COUNT(*) FROM dim_customer WHERE customer_key='0' AND customer_name='Unknown'")!=1:
        raise ValueError("Missing unknown customer")
    def amount(col,source):
        value=one(f"SELECT COALESCE(SUM(ROUND({col}*100)),0) FROM {source} WHERE batch_id=:batch")
        return Decimal(int(value)).scaleb(-2)
    net=amount("net","(SELECT * FROM rx_accepted WHERE dataset='sales')")
    facts=amount("net_amount","fact_sales")
    if net!=facts:
        raise ValueError("Revenue mismatch")
    return dict(batch=batch,**counts,product_versions=versions,
        current_products=one("SELECT COUNT(*) FROM dim_product WHERE valid_to=rx_date('9999-12-31','day')"),
        unknown_sales=one("SELECT COUNT(*) FROM fact_sales WHERE batch_id=:batch AND customer_key='0'"),
        accepted_net=str(net),fact_net=str(facts),difference=str(net-facts),**checks)


def promote(db,batch,oracle=False):
    cur=db.cursor()
    cur.execute("SELECT DISTINCT batch_id FROM rx_files")
    if cur.fetchall()!=[(batch,)]:
        raise ValueError("Use a dedicated WP2 database containing only the selected batch")
    cur.execute("""SELECT COUNT(*) FROM rx_file_balance WHERE source_count<>raw_count OR
        raw_count<>staged_count OR staged_count<>accepted_count+rejected_count+quarantined_count""")
    if cur.fetchone()[0]:
        raise ValueError("WP2 reconciliation failed")
    cur.execute("SELECT COUNT(*) FROM user_tables WHERE table_name='DIM_DATE'" if oracle else
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='dim_date'")
    if not cur.fetchone()[0]:
        install_warehouse(db,oracle)
    try:
        if not oracle:
            cur.execute("BEGIN IMMEDIATE")
        cur.execute("SELECT COUNT(*) FROM dim_product")
        replay=bool(cur.fetchone()[0])
        if not replay:
            load_warehouse(cur,batch)
        report=audit(cur,batch)
        db.commit()
        return dict(engine="oracle" if oracle else "sqlite",status="verified replay" if replay else "loaded",**report)
    except Exception:
        db.rollback()
        raise


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work",type=Path,required=True)
    parser.add_argument("--batch",choices=["oct26_v1","sample_v1"],required=True)
    parser.add_argument("--oracle",action="store_true")
    args=parser.parse_args()
    if not args.oracle and not (args.work/"offline.db").is_file():
        parser.error("Run WP2 first or point --work at a copy of its database")
    with closing(connect(args.oracle,args.work)) as db:
        report=promote(db,args.batch,args.oracle)
    args.work.mkdir(parents=True,exist_ok=True)
    output=json.dumps(report,indent=2)
    (args.work/("wp3-replay.json" if report["status"]=="verified replay" else "wp3.json")).write_text(output+"\n")
    print(output)
