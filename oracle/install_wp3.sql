-- Run once using a script runner in the same project schema as WP2.
WHENEVER SQLERROR EXIT SQL.SQLCODE ROLLBACK
@@warehouse/dimensions/01_star_schema.sql
@@warehouse/scd2/02_warehouse_load.sql
DECLARE
  n NUMBER;
BEGIN
  SELECT COUNT(*) INTO n FROM user_errors WHERE name='RETAILX_WAREHOUSE' AND attribute='ERROR';
  IF n>0 THEN RAISE_APPLICATION_ERROR(-20104,'Warehouse package compilation failed'); END IF;
END;
/
