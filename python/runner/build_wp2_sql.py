"""Build a self-contained SQLcl pilot from the repository's synthetic input files."""
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from run import ROOT, KEYS, install, inventory, load, sql


def literal(value):
    if value is None:
        return 'NULL'
    if isinstance(value, int):
        return str(value)
    return "'" + value.replace("'", "''").replace("\r","'||CHR(13)||'").replace("\n","'||CHR(10)||'") + "'"


def generate():
    sample = ROOT / "tests/sample"
    db = sqlite3.connect(":memory:")
    install(db, False, wp2=True)
    with TemporaryDirectory() as temp:
        for meta in inventory(sample):
            load(db.cursor(), "sample_v1", sample, meta, Path(temp), "arrow", False)
    blocks = ["""-- Run once in a new disposable Oracle schema using SQLcl or SQL Developer Run Script.
-- Schema DDL commits implicitly. No real customer data is embedded.
WHENEVER SQLERROR EXIT FAILURE ROLLBACK
SET DEFINE OFF
SET SERVEROUTPUT ON
ALTER SESSION SET NLS_NUMERIC_CHARACTERS='.,';
DECLARE
  n INTEGER;
BEGIN
  SELECT COUNT(*) INTO n FROM user_objects;
  IF n>0 THEN RAISE_APPLICATION_ERROR(-20101,'Use an empty pilot schema'); END IF;
END;
/"""]
    for file in ["raw/01_tables.sql","staging/02_tables.sql","rejects/03_outcomes.sql","plsql/04_validate.sql"]:
        blocks.append(sql(file))
    blocks.append("""DECLARE
  PROCEDURE load_once IS
    n INTEGER;
  BEGIN
    SELECT COUNT(*) INTO n FROM rx_files WHERE batch_id='sample_v1';
    IF n>0 THEN
      rx_assert_batch('sample_v1');
      RETURN;
    END IF;""")
    for name,fields in [('rx_files','dataset,file_id,filename,batch_id,source_count,schema_ok'),('rx_raw','*')]:
        columns = '' if fields=='*' else '('+fields+')'
        for row in db.execute(f"SELECT {fields} FROM {name}"):
            blocks.append(f"INSERT INTO {name}{columns} VALUES (" + ",".join(map(literal,row))+");")
    db.close()
    blocks.append(sql("staging/convert.sql").replace(":batch","'sample_v1'")+";")
    order = " UNION ALL ".join(f"SELECT {i} seq_no, {literal(key)} kind FROM dual" for i,key in enumerate(KEYS))
    blocks.append(f"FOR item IN (SELECT kind FROM ({order}) ORDER BY seq_no) LOOP")
    blocks.append(sql("validation/classify.sql").replace(":batch","'sample_v1'").replace(":kind","item.kind")+";")
    blocks.append("""END LOOP;
    rx_assert_batch('sample_v1');
  END;
  n INTEGER;
BEGIN
  load_once;
  load_once;
  SELECT COUNT(*) INTO n FROM rx_file_balance;
  IF n<>9 THEN RAISE_APPLICATION_ERROR(-20102,'Expected nine files'); END IF;
  SELECT COUNT(*) INTO n FROM (
    SELECT batch_id FROM rx_file_balance GROUP BY batch_id
    HAVING SUM(source_count)=12 AND SUM(accepted_count)=10
    AND SUM(rejected_count)=1 AND SUM(quarantined_count)=1
  );
  IF n<>1 THEN RAISE_APPLICATION_ERROR(-20103,'Unexpected pilot balance'); END IF;
  SELECT COUNT(*) INTO n FROM rx_rejects WHERE payload IS NOT NULL
    AND reason IN ('BAD_QUANTITY','DUPLICATE');
  IF n<>2 THEN RAISE_APPLICATION_ERROR(-20104,'Check reject details'); END IF;
  SELECT COUNT(*) INTO n FROM user_triggers WHERE trigger_name IN
    ('RX_FILES_IMMUTABLE','RX_RAW_IMMUTABLE') AND status='ENABLED';
  IF n<>2 THEN RAISE_APPLICATION_ERROR(-20105,'Missing trigger'); END IF;
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('Oracle pilot passed. 12 inputs, 10 accepted, 1 rejected, 1 quarantined.');
EXCEPTION WHEN OTHERS THEN ROLLBACK; RAISE;
END;
/""")
    blocks.append(sql("validation/wp2_evidence.sql"))
    return "\n".join(blocks)+"\n"


if __name__ == "__main__":
    print(generate(),end="")
