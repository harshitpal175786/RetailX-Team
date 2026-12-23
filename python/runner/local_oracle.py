"""Use the dedicated local RetailX container. No remote account is needed."""
import os
import secrets
import subprocess
from contextlib import closing
import oracledb
from native_wp2 import execute_batch, ROOT


def main():
    os.umask(0o077)
    private = ROOT / "work" / "wp2-local"
    private.mkdir(parents=True, exist_ok=True)
    for mode in ("pilot", "october"):
        user = "RX_" + mode.upper()
        key = private / (mode + ".secret")
        if not key.exists():
            with key.open("x") as stream:
                stream.write("Rx9" + secrets.token_hex(12))
        password = key.read_text()
        if not password.isalnum() or not password.isascii():
            raise ValueError("Invalid local secret file")
        statement = f"""
WHENEVER SQLERROR EXIT FAILURE
ALTER SESSION SET CONTAINER=FREEPDB1;
DECLARE
  n INTEGER;
BEGIN
  SELECT COUNT(*) INTO n FROM dba_users WHERE username='{user}';
  IF n=0 THEN
    EXECUTE IMMEDIATE 'CREATE USER {user} IDENTIFIED BY "{password}" QUOTA 3G ON USERS';
    EXECUTE IMMEDIATE 'GRANT CREATE SESSION, CREATE TABLE, CREATE VIEW, CREATE PROCEDURE, CREATE TRIGGER TO {user}';
  END IF;
END;
/
EXIT
"""
        subprocess.run(["docker","exec","-i","retailx-wp2-db","sqlplus","-s","/ as sysdba"],
                       input=statement,text=True,check=True,stdout=subprocess.DEVNULL)
        with closing(oracledb.connect(user=user, password=password, dsn="127.0.0.1:11521/FREEPDB1")) as db:
            db.cursor().execute("ALTER SESSION SET NLS_NUMERIC_CHARACTERS='.,'")
            execute_batch(db, mode)


if __name__ == "__main__":
    main()
