CREATE OR REPLACE PACKAGE retailx_quality AS
  -- These functions are also called from SQL INSERT statements.
  FUNCTION txt(o JSON_OBJECT_T, k VARCHAR2, max_len PLS_INTEGER DEFAULT 255) RETURN VARCHAR2;
  FUNCTION required(o JSON_OBJECT_T, k VARCHAR2, n PLS_INTEGER) RETURN VARCHAR2;
  FUNCTION stamp(o JSON_OBJECT_T, k VARCHAR2) RETURN TIMESTAMP;
  FUNCTION day_value(o JSON_OBJECT_T, k VARCHAR2) RETURN DATE;
  -- Caller owns the transaction. Run after the complete batch has landed.
  PROCEDURE validate_batch(p_batch_id VARCHAR2);
END retailx_quality;
/
CREATE OR REPLACE PACKAGE BODY retailx_quality AS
  PROCEDURE fail(p_code VARCHAR2, p_detail VARCHAR2) IS
  BEGIN
    RAISE_APPLICATION_ERROR(-20010, p_code || ': ' || p_detail);
  END;

  FUNCTION txt(o JSON_OBJECT_T, k VARCHAR2, max_len PLS_INTEGER DEFAULT 255)
    RETURN VARCHAR2 IS
    v VARCHAR2(32767);
    el JSON_ELEMENT_T;
  BEGIN
    IF NOT o.has(k) THEN RETURN NULL; END IF;
    el := o.get(k);
    IF el.is_null THEN RETURN NULL; END IF;
    v := TRIM(o.get_string(k));
    IF LENGTH(v) > max_len THEN fail('FIELD_LENGTH', k); END IF;
    RETURN v;
  END;

  FUNCTION required(o JSON_OBJECT_T, k VARCHAR2, n PLS_INTEGER)
    RETURN VARCHAR2 IS
    v VARCHAR2(32767);
  BEGIN
    v := txt(o,k,n);
    IF v IS NULL THEN fail('REQUIRED', k); END IF;
    RETURN v;
  END;

  FUNCTION num(o JSON_OBJECT_T, k VARCHAR2) RETURN NUMBER IS
    v VARCHAR2(100);
    n NUMBER;
  BEGIN
    v := required(o,k,40);
    IF NOT REGEXP_LIKE(v, '^-?[0-9]{1,12}([.][0-9]{1,6})?$') THEN
      fail('INVALID_NUMBER',k);
    END IF;
    BEGIN
      n := TO_NUMBER(v, '999999999999D999999',
                     'NLS_NUMERIC_CHARACTERS=''.,''');
    EXCEPTION WHEN OTHERS THEN fail('INVALID_NUMBER',k);
    END;
    RETURN n;
  END;

  FUNCTION stamp(o JSON_OBJECT_T, k VARCHAR2) RETURN TIMESTAMP IS
    v VARCHAR2(40);
    t TIMESTAMP;
  BEGIN
    v := required(o,k,30);
    BEGIN
      IF REGEXP_LIKE(v,'^[0-9]{4}-[0-9]{2}-[0-9]{2}$') THEN
        t := TO_TIMESTAMP(v,'FXYYYY-MM-DD');
      ELSIF REGEXP_LIKE(v,'^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$') THEN
        t := TO_TIMESTAMP(v,'FXYYYY-MM-DD HH24:MI:SS');
      ELSE
        fail('INVALID_DATE',k);
      END IF;
    EXCEPTION WHEN OTHERS THEN fail('INVALID_DATE',k);
    END;
    RETURN t;
  END;

  FUNCTION day_value(o JSON_OBJECT_T, k VARCHAR2) RETURN DATE IS
  BEGIN
    RETURN CAST(stamp(o,k) AS DATE);
  END;

  FUNCTION amount(o JSON_OBJECT_T, k VARCHAR2, scale_value PLS_INTEGER DEFAULT 2)
    RETURN NUMBER IS
    n NUMBER;
  BEGIN
    n := num(o,k);
    IF n<>ROUND(n,scale_value) THEN fail('INVALID_PRECISION',k); END IF;
    RETURN n;
  END;

  PROCEDURE domain_value(v VARCHAR2, allowed VARCHAR2, k VARCHAR2) IS
  BEGIN
    IF v IS NULL OR INSTR('|'||allowed||'|','|'||v||'|') = 0 THEN
      fail('INVALID_DOMAIN',k);
    END IF;
  END;

  PROCEDURE reference_check(b VARCHAR2, e VARCHAR2, v VARCHAR2) IS
    n NUMBER;
  BEGIN
    IF e = 'suppliers' THEN
      SELECT COUNT(*) INTO n FROM retailx_stg_suppliers WHERE batch_id=b AND supplier_id=v;
    ELSIF e = 'stores' THEN
      SELECT COUNT(*) INTO n FROM retailx_stg_stores WHERE batch_id=b AND store_id=v;
    ELSIF e = 'customers' THEN
      SELECT COUNT(*) INTO n FROM retailx_stg_customers WHERE batch_id=b AND customer_id=v;
    ELSIF e = 'products' THEN
      SELECT COUNT(*) INTO n FROM retailx_stg_products WHERE batch_id=b AND product_id=v;
    END IF;
    IF n = 0 THEN fail('UNKNOWN_REFERENCE',e || '/' || v); END IF;
  END;

  PROCEDURE validate_batch(p_batch_id VARCHAR2) IS
    o JSON_OBJECT_T;
    k VARCHAR2(200);
    a VARCHAR2(255);
    b VARCHAR2(255);
    c VARCHAR2(255);
    q NUMBER;
    p NUMBER;
    d NUMBER;
    g NUMBER;
    n NUMBER;
    err VARCHAR2(1000);
    v1 VARCHAR2(32767); v2 VARCHAR2(32767); v3 VARCHAR2(32767);
    v4 VARCHAR2(32767); v5 VARCHAR2(32767);
    dt DATE; ts TIMESTAMP;
    loaded NUMBER;
    expected NUMBER;
  BEGIN
    SELECT COUNT(*), NVL(SUM(source_count),0) INTO loaded, expected
      FROM retailx_source_file WHERE batch_id=p_batch_id;
    IF loaded=0 THEN RAISE_APPLICATION_ERROR(-20011,'No source files for batch'); END IF;
    SELECT COUNT(*) INTO loaded FROM retailx_raw WHERE batch_id=p_batch_id;
    IF loaded<>expected THEN RAISE_APPLICATION_ERROR(-20011,'Incomplete raw batch'); END IF;
    SELECT COUNT(*) INTO loaded FROM retailx_source_file f
      WHERE f.batch_id=p_batch_id AND f.source_count<>(
        SELECT COUNT(*) FROM retailx_raw x WHERE x.batch_id=f.batch_id
          AND x.entity=f.entity AND x.file_id=f.file_id);
    IF loaded<>0 THEN RAISE_APPLICATION_ERROR(-20011,'Per-file count mismatch'); END IF;
    -- Revalidation replaces derived data only. The raw evidence is never changed.
    DELETE FROM retailx_rejects WHERE batch_id=p_batch_id;
    DELETE FROM retailx_duplicate_quarantine WHERE batch_id=p_batch_id;
    DELETE FROM retailx_outcome WHERE batch_id=p_batch_id;
    DELETE FROM retailx_stg_sales WHERE batch_id=p_batch_id;
    DELETE FROM retailx_stg_inventory WHERE batch_id=p_batch_id;
    DELETE FROM retailx_stg_activity WHERE batch_id=p_batch_id;
    DELETE FROM retailx_stg_product_updates WHERE batch_id=p_batch_id;
    DELETE FROM retailx_stg_products WHERE batch_id=p_batch_id;
    DELETE FROM retailx_stg_customers WHERE batch_id=p_batch_id;
    DELETE FROM retailx_stg_stores WHERE batch_id=p_batch_id;
    DELETE FROM retailx_stg_suppliers WHERE batch_id=p_batch_id;

    FOR e IN (SELECT column_value entity FROM TABLE(sys.odcivarchar2list(
      'suppliers','stores','customers','products','product_updates',
      'sales','inventory','customer_activity'))
      ORDER BY CASE column_value WHEN 'suppliers' THEN 1 WHEN 'stores' THEN 2
        WHEN 'customers' THEN 3 WHEN 'products' THEN 4 WHEN 'product_updates' THEN 5
        WHEN 'sales' THEN 6 WHEN 'inventory' THEN 7 ELSE 8 END) LOOP
      FOR r IN (
        SELECT x.*, f.schema_error FROM retailx_raw x JOIN retailx_source_file f
          ON f.batch_id=x.batch_id AND f.entity=x.entity AND f.file_id=x.file_id
        WHERE x.batch_id=p_batch_id AND x.entity=e.entity
        ORDER BY x.filename, x.file_id, x.row_no
      ) LOOP
        k := NULL;
        BEGIN
          IF r.schema_error IS NOT NULL THEN fail('SCHEMA_DRIFT',r.schema_error); END IF;
          IF r.parse_error IS NOT NULL THEN fail('PARSE_ERROR',r.parse_error); END IF;
          IF r.parsed_json IS NULL OR r.row_hash IS NULL THEN fail('PARSE_ERROR','Missing parsed record'); END IF;
          o := JSON_OBJECT_T.parse(r.parsed_json);
          CASE e.entity
          WHEN 'suppliers' THEN
            k := required(o,'supplier_id',20);
            a := required(o,'risk_tier',30);
            domain_value(a,'Low|Medium|High','risk_tier');
            v1 := txt(o,'supplier_name',200);
            v2 := txt(o,'supplier_city',100);
            INSERT INTO retailx_stg_suppliers VALUES
              (r.raw_id,p_batch_id,r.file_id,r.row_no,k,v1,v2,a);
          WHEN 'stores' THEN
            k := required(o,'store_id',20);
            v1 := txt(o,'store_name',200);
            v2 := txt(o,'city',100);
            v3 := txt(o,'region',50);
            dt := day_value(o,'open_date');
            INSERT INTO retailx_stg_stores VALUES
              (r.raw_id,p_batch_id,r.file_id,r.row_no,k,v1,v2,
               v3,dt);
          WHEN 'customers' THEN
            k := required(o,'customer_id',20);
            a := required(o,'segment',50);
            domain_value(a,'Consumer|Corporate|Small Business','segment');
            v1 := txt(o,'customer_name',200);
            v2 := txt(o,'city',100);
            dt := day_value(o,'signup_date');
            v3 := txt(o,'email',255);
            INSERT INTO retailx_stg_customers VALUES
              (r.raw_id,p_batch_id,r.file_id,r.row_no,k,v1,v2,
               a,dt,v3);
          WHEN 'products' THEN
            k := required(o,'product_id',20);
            a := required(o,'supplier_id',20);
            reference_check(p_batch_id,'suppliers',a);
            p := amount(o,'unit_cost'); q := amount(o,'list_price');
            IF p<=0 OR q<=0 THEN fail('INVALID_AMOUNT','Product prices must be positive'); END IF;
            v1 := txt(o,'product_name',200);
            v2 := required(o,'category',100);
            INSERT INTO retailx_stg_products VALUES
              (r.raw_id,p_batch_id,r.file_id,r.row_no,k,v1,
               v2,p,q,a);
          WHEN 'product_updates' THEN
            a := required(o,'product_id',20);
            reference_check(p_batch_id,'products',a);
            b := required(o,'supplier_id',20);
            reference_check(p_batch_id,'suppliers',b);
            k := a || ':' || TO_CHAR(day_value(o,'effective_from'),'YYYY-MM-DD');
            p := amount(o,'unit_cost'); q := amount(o,'list_price');
            IF p<=0 OR q<=0 THEN fail('INVALID_AMOUNT','Product prices must be positive'); END IF;
            v1 := txt(o,'product_name',200);
            v2 := required(o,'category',100);
            dt := day_value(o,'effective_from');
            INSERT INTO retailx_stg_product_updates VALUES
              (r.raw_id,p_batch_id,r.file_id,r.row_no,a,v1,
               v2,p,q,b,dt);
          WHEN 'sales' THEN
            k := required(o,'transaction_id',50);
            a := required(o,'store_id',20); reference_check(p_batch_id,'stores',a);
            b := txt(o,'customer_id',20);
            IF b IS NOT NULL THEN reference_check(p_batch_id,'customers',b); END IF;
            c := required(o,'product_id',20); reference_check(p_batch_id,'products',c);
            q := num(o,'quantity'); p := amount(o,'unit_price'); d := amount(o,'discount_pct',4);
            g := amount(o,'gross_amount'); n := amount(o,'net_amount');
            IF q<=0 OR q<>TRUNC(q) THEN fail('INVALID_QUANTITY','quantity must be a positive integer'); END IF;
            IF p<=0 OR d<0 OR d>1 THEN fail('INVALID_AMOUNT','Invalid price or discount'); END IF;
            IF ABS(g-ROUND(q*p,2))>0.01 OR ABS(n-ROUND(g*(1-d),2))>0.01 THEN
              fail('AMOUNT_MISMATCH','Gross or net does not match calculation');
            END IF;
            a := required(o,'payment_method',30);
            domain_value(a,'UPI|NetBanking|Cash|Card','payment_method');
            b := required(o,'channel',30);
            domain_value(b,'Store|Mobile|Web','channel');
            ts := stamp(o,'transaction_ts');
            v1 := required(o,'store_id',20);
            v2 := txt(o,'customer_id',20);
            v3 := required(o,'product_id',20);
            INSERT INTO retailx_stg_sales VALUES
              (r.raw_id,p_batch_id,r.file_id,r.row_no,k,ts,
               v1,v2,v3,
               q,p,d,a,b,g,n);
          WHEN 'inventory' THEN
            k := required(o,'movement_id',50);
            a := required(o,'store_id',20); reference_check(p_batch_id,'stores',a);
            b := required(o,'product_id',20); reference_check(p_batch_id,'products',b);
            c := required(o,'movement_type',30);
            domain_value(c,'ADJUSTMENT|SALE|RECEIPT|RETURN','movement_type');
            q := num(o,'quantity_delta');
            IF q=0 OR q<>TRUNC(q) THEN
              fail('INVALID_QUANTITY','Movement quantity must be a nonzero integer');
            END IF;
            ts := stamp(o,'movement_ts');
            v1 := txt(o,'reference_id',50);
            INSERT INTO retailx_stg_inventory VALUES
              (r.raw_id,p_batch_id,r.file_id,r.row_no,k,ts,a,b,c,q,v1);
          WHEN 'customer_activity' THEN
            k := required(o,'event_id',50);
            a := txt(o,'customer_id',20);
            IF a IS NOT NULL THEN reference_check(p_batch_id,'customers',a); END IF;
            b := required(o,'event_type',30);
            domain_value(b,'add_to_cart|view|checkout|search','event_type');
            ts := stamp(o,'event_ts');
            v1 := txt(o,'device_type',50);
            v2 := txt(o,'device_os',50);
            v3 := txt(o,'campaign',100);
            v4 := txt(o,'context_source',100);
            INSERT INTO retailx_stg_activity VALUES
              (r.raw_id,p_batch_id,r.file_id,r.row_no,k,ts,a,b,
               v1,v2,v3,v4);
          END CASE;
          INSERT INTO retailx_outcome VALUES
            (r.raw_id,p_batch_id,e.entity,r.file_id,r.row_no,k,'V',NULL,NULL);
        EXCEPTION WHEN OTHERS THEN
          IF SQLCODE<>-20010 THEN RAISE; END IF;
          err := SUBSTR(SQLERRM,12,1000);
          INSERT INTO retailx_outcome VALUES
            (r.raw_id,p_batch_id,e.entity,r.file_id,r.row_no,k,'R',
             SUBSTR(err,1,INSTR(err,':')-1),err);
        END;
      END LOOP;

      -- Compare only valid candidates. Identical copies retain the first stable row.
      MERGE INTO retailx_outcome t USING (
        SELECT v.raw_id,
          COUNT(DISTINCT x.row_hash) OVER (PARTITION BY v.business_key) variants,
          ROW_NUMBER() OVER (PARTITION BY v.business_key ORDER BY x.filename,x.file_id,x.row_no) rn
        FROM retailx_outcome v JOIN retailx_raw x ON x.raw_id=v.raw_id
        WHERE v.batch_id=p_batch_id AND v.entity=e.entity AND v.status='V'
      ) s ON (t.raw_id=s.raw_id)
      WHEN MATCHED THEN UPDATE SET t.status=CASE WHEN s.variants>1 OR s.rn>1 THEN 'Q' ELSE 'A' END,
        t.reason_code=CASE WHEN s.variants>1 THEN 'CONFLICTING_KEY' WHEN s.rn>1 THEN 'DUPLICATE_COPY' END,
        t.reason_details=CASE WHEN s.variants>1 THEN 'All valid conflicting versions quarantined'
                              WHEN s.rn>1 THEN 'Identical valid copy' END;
      DELETE FROM retailx_stg_suppliers WHERE raw_id IN (SELECT raw_id FROM retailx_outcome WHERE batch_id=p_batch_id AND status='Q');
      DELETE FROM retailx_stg_stores WHERE raw_id IN (SELECT raw_id FROM retailx_outcome WHERE batch_id=p_batch_id AND status='Q');
      DELETE FROM retailx_stg_customers WHERE raw_id IN (SELECT raw_id FROM retailx_outcome WHERE batch_id=p_batch_id AND status='Q');
      DELETE FROM retailx_stg_products WHERE raw_id IN (SELECT raw_id FROM retailx_outcome WHERE batch_id=p_batch_id AND status='Q');
      DELETE FROM retailx_stg_product_updates WHERE raw_id IN (SELECT raw_id FROM retailx_outcome WHERE batch_id=p_batch_id AND status='Q');
      DELETE FROM retailx_stg_sales WHERE raw_id IN (SELECT raw_id FROM retailx_outcome WHERE batch_id=p_batch_id AND status='Q');
      DELETE FROM retailx_stg_inventory WHERE raw_id IN (SELECT raw_id FROM retailx_outcome WHERE batch_id=p_batch_id AND status='Q');
      DELETE FROM retailx_stg_activity WHERE raw_id IN (SELECT raw_id FROM retailx_outcome WHERE batch_id=p_batch_id AND status='Q');
    END LOOP;
    INSERT INTO retailx_rejects(raw_id,batch_id,reason_code,reason_details,original_payload)
      SELECT x.raw_id,x.batch_id,v.reason_code,v.reason_details,x.raw_payload
      FROM retailx_raw x JOIN retailx_outcome v ON v.raw_id=x.raw_id
      WHERE x.batch_id=p_batch_id AND v.status='R';
    INSERT INTO retailx_duplicate_quarantine(raw_id,batch_id,reason_code,reason_details,original_payload)
      SELECT x.raw_id,x.batch_id,v.reason_code,v.reason_details,x.raw_payload
      FROM retailx_raw x JOIN retailx_outcome v ON v.raw_id=x.raw_id
      WHERE x.batch_id=p_batch_id AND v.status='Q';
    SELECT COUNT(*) INTO loaded FROM retailx_outcome WHERE batch_id=p_batch_id AND status IN ('A','R','Q');
    IF loaded<>expected THEN RAISE_APPLICATION_ERROR(-20011,'Outcome count mismatch'); END IF;
  END;
END retailx_quality;
/
