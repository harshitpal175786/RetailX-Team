-- Run once in the target Oracle schema using SQL Developer F5.
WHENEVER SQLERROR EXIT SQL.SQLCODE ROLLBACK
@@raw/01_landing.sql
@@staging/02_tables.sql
@@plsql/03_quality.sql
-- CREATE PACKAGE can finish with compilation errors. Fail installation if so.
DECLARE
  n NUMBER;
BEGIN
  SELECT COUNT(*) INTO n FROM user_errors
  WHERE name IN ('RETAILX_QUALITY','RX_RAW_IMMUTABLE','RX_FILE_IMMUTABLE')
    AND attribute='ERROR';
  IF n>0 THEN
    RAISE_APPLICATION_ERROR(-20012,'WP2 compilation failed; inspect USER_ERRORS');
  END IF;
END;
/
