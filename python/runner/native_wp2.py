"""Interactive WP2 native load. Use a dedicated development schema."""
import json
import os
from contextlib import closing

from run import ROOT, connect, run, statements

PILOT = ("tests/sample", "sample_v1", (9, 12, 10, 1, 1))
OCTOBER = ("oracle/raw/source", "oct26_v1", (38, 384160, 382715, 950, 495))


def validate(results, batch, expected):
    balances, outcomes, rejects, objects, triggers = results
    if len(balances) != expected[0] or any(
        row[0] != batch or row[2] != row[3] or row[3] != row[4] or row[8] != 0
        for row in balances
    ):
        raise ValueError("Batch or per-file balance mismatch")
    totals = tuple(sum(row[i] for row in balances) for i in (2, 5, 6, 7))
    if totals != expected[1:] or sum(row[4] for row in outcomes) != expected[1]:
        raise ValueError("Unexpected totals")
    if any(row[3] for row in rejects) or sum(row[2] for row in rejects) != sum(expected[-2:]):
        raise ValueError("Missing reject records or payloads")
    if len(objects) != 5 or any(row[2] != "VALID" for row in objects):
        raise ValueError("Invalid or missing PL/SQL objects")
    if len(triggers) != 2 or any(row[1] != "ENABLED" for row in triggers):
        raise ValueError("Missing landing protection")


def main():
    mode = input("Enter pilot or october [pilot]: ").strip().lower() or "pilot"
    if mode not in ("pilot", "october"):
        raise SystemExit("Choose pilot or october.")
    work = ROOT / "work" / ("wp2-native-" + mode)
    os.environ["ORACLE_DSN"] = input("Oracle host:port/service_name: ").strip()
    os.environ["ORACLE_USER"] = input("Dedicated Oracle test schema: ").strip()
    if not os.environ["ORACLE_DSN"] or not os.environ["ORACLE_USER"]:
        raise SystemExit("Server and username required.")
    with closing(connect(True, work)) as db:
        execute_batch(db, mode)


def execute_batch(db, mode):
    folder, batch, expected = PILOT if mode == "pilot" else OCTOBER
    work = ROOT / "work" / ("wp2-native-" + mode)
    cur = db.cursor()
    cur.execute("SELECT COUNT(*) FROM user_objects")
    initialize = cur.fetchone()[0] == 0
    if not initialize:
        cur.execute("SELECT COUNT(*) FROM user_tables WHERE table_name='RX_FILES'")
        if not cur.fetchone()[0]:
            raise SystemExit("Choose an empty test schema. No changes made.")
        cur.execute("SELECT DISTINCT batch_id FROM rx_files")
        if any(row[0] != batch for row in cur):
            raise SystemExit("Another batch exists. Use a separate schema.")
    print("Oracle version", db.version, "Batch", batch, "Initialize", initialize)
    args = dict(folder=ROOT / folder, work=work, batch=batch, oracle=True,
                wp2=True, connection=db)
    run(**args, init=initialize)
    replay = run(**args)
    if replay.get("added") != 0:
        raise ValueError("Replay failed")
    results = []
    for statement in statements("validation/wp2_evidence.sql"):
        cur.execute(statement)
        results.append(cur.fetchall())
    validate(results, batch, expected)
    path = work / batch / "native-evidence.json"
    path.write_text(json.dumps(dict(oracle_version=db.version, batch=batch,
                        replay=replay, checks=results), indent=2))
    print("Native Oracle WP2 checks passed. Evidence saved to", path)


if __name__ == "__main__":
    main()
