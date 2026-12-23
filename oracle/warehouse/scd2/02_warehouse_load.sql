CREATE OR REPLACE PACKAGE retailx_warehouse AS
  PROCEDURE load_batch(p_batch_id VARCHAR2);
  PROCEDURE reconcile(p_batch_id VARCHAR2);
END retailx_warehouse;
/
CREATE OR REPLACE PACKAGE BODY retailx_warehouse AS
  PROCEDURE reconcile(p_batch_id VARCHAR2) IS
    sc NUMBER; fc NUMBER; sn NUMBER; fn NUMBER; bad NUMBER;
  BEGIN
    SELECT COUNT(*),NVL(SUM(net_amount),0) INTO sc,sn
      FROM retailx_stg_sales WHERE batch_id=p_batch_id;
    SELECT COUNT(*),NVL(SUM(net_amount),0) INTO fc,fn
      FROM fact_sales WHERE batch_id=p_batch_id;
    SELECT COUNT(*) INTO bad
      FROM retailx_stg_sales s LEFT JOIN fact_sales f ON f.transaction_id=s.transaction_id
      WHERE s.batch_id=p_batch_id AND
       (f.transaction_id IS NULL OR f.batch_id<>s.batch_id OR f.raw_id<>s.raw_id
        OR f.net_amount<>s.net_amount OR f.gross_amount<>s.gross_amount
        OR f.quantity<>s.quantity OR f.unit_price<>s.unit_price OR f.discount_pct<>s.discount_pct);
    IF sc<>fc OR sn<>fn OR bad<>0 THEN
      RAISE_APPLICATION_ERROR(-20101,'Sales reconciliation failed');
    END IF;
  END;

  PROCEDURE load_batch(p_batch_id VARCHAR2) IS
    n NUMBER;
    sk NUMBER;
    pk NUMBER;
    vf DATE;
    vt DATE;
    cat VARCHAR2(100);
    pname VARCHAR2(200);
    cost NUMBER;
    price NUMBER;
    supp NUMBER;
  BEGIN
    -- Require a fully classified WP2 batch.
    SELECT COUNT(*) INTO n FROM retailx_source_file WHERE batch_id=p_batch_id;
    IF n=0 THEN RAISE_APPLICATION_ERROR(-20102,'Unknown batch'); END IF;
    SELECT COUNT(*) INTO n FROM retailx_raw r LEFT JOIN retailx_outcome o ON o.raw_id=r.raw_id
      WHERE r.batch_id=p_batch_id AND (o.raw_id IS NULL OR o.status='V');
    IF n<>0 THEN RAISE_APPLICATION_ERROR(-20102,'WP2 validation incomplete'); END IF;
    SELECT COUNT(*) INTO n FROM retailx_outcome
      WHERE batch_id=p_batch_id AND entity='sales' AND status='A';
    SELECT n-COUNT(*) INTO n FROM retailx_stg_sales WHERE batch_id=p_batch_id;
    IF n<>0 THEN RAISE_APPLICATION_ERROR(-20102,'Accepted sales staging mismatch'); END IF;

    -- Unknown members have stable key 0. Identities generate positive keys.
    MERGE INTO dim_date d USING (SELECT 0 k FROM dual) x ON (d.date_key=x.k)
      WHEN NOT MATCHED THEN INSERT (date_key) VALUES (0);
    MERGE INTO dim_customer d USING (SELECT 0 k FROM dual) x ON (d.customer_key=x.k)
      WHEN NOT MATCHED THEN INSERT (customer_key,customer_name) VALUES (0,'Unknown');
    MERGE INTO dim_store d USING (SELECT 0 k FROM dual) x ON (d.store_key=x.k)
      WHEN NOT MATCHED THEN INSERT (store_key,store_name) VALUES (0,'Unknown');
    MERGE INTO dim_supplier d USING (SELECT 0 k FROM dual) x ON (d.supplier_key=x.k)
      WHEN NOT MATCHED THEN INSERT (supplier_key,supplier_name) VALUES (0,'Unknown');
    MERGE INTO dim_channel d USING (SELECT 0 k FROM dual) x ON (d.channel_key=x.k)
      WHEN NOT MATCHED THEN INSERT (channel_key,channel_name) VALUES (0,'Unknown');
    MERGE INTO dim_payment d USING (SELECT 0 k FROM dual) x ON (d.payment_key=x.k)
      WHEN NOT MATCHED THEN INSERT (payment_key,payment_method) VALUES (0,'Unknown');
    MERGE INTO dim_product d USING (SELECT 0 k FROM dual) x ON (d.product_key=x.k)
      WHEN NOT MATCHED THEN INSERT (product_key,product_id,category,supplier_key,valid_from,valid_to)
      VALUES (0,'__UNKNOWN__','Unknown',0,DATE '1900-01-01',DATE '9999-12-31');

    MERGE INTO dim_supplier d USING
      (SELECT * FROM retailx_stg_suppliers WHERE batch_id=p_batch_id) s ON (d.supplier_id=s.supplier_id)
      WHEN NOT MATCHED THEN INSERT (supplier_id,supplier_name,supplier_city,risk_tier)
      VALUES (s.supplier_id,s.supplier_name,s.supplier_city,s.risk_tier);
    MERGE INTO dim_store d USING
      (SELECT * FROM retailx_stg_stores WHERE batch_id=p_batch_id) s ON (d.store_id=s.store_id)
      WHEN NOT MATCHED THEN INSERT (store_id,store_name,city,region,open_date)
      VALUES (s.store_id,s.store_name,s.city,s.region,s.open_date);
    MERGE INTO dim_customer d USING
      (SELECT * FROM retailx_stg_customers WHERE batch_id=p_batch_id) s ON (d.customer_id=s.customer_id)
      WHEN NOT MATCHED THEN INSERT (customer_id,customer_name,city,segment,signup_date)
      VALUES (s.customer_id,s.customer_name,s.city,s.segment,s.signup_date);
    MERGE INTO dim_channel d USING
      (SELECT DISTINCT channel FROM retailx_stg_sales WHERE batch_id=p_batch_id) s ON (d.channel_name=s.channel)
      WHEN NOT MATCHED THEN INSERT (channel_name) VALUES (s.channel);
    MERGE INTO dim_payment d USING
      (SELECT DISTINCT payment_method FROM retailx_stg_sales WHERE batch_id=p_batch_id) s ON (d.payment_method=s.payment_method)
      WHEN NOT MATCHED THEN INSERT (payment_method) VALUES (s.payment_method);
    MERGE INTO dim_date d USING (
      SELECT DISTINCT TRUNC(CAST(transaction_ts AS DATE)) dt
      FROM retailx_stg_sales WHERE batch_id=p_batch_id
    ) s ON (d.calendar_date=s.dt)
      WHEN NOT MATCHED THEN INSERT (date_key,calendar_date,calendar_year,calendar_month,day_of_month)
      VALUES (TO_NUMBER(TO_CHAR(s.dt,'YYYYMMDD')),s.dt,EXTRACT(YEAR FROM s.dt),
              EXTRACT(MONTH FROM s.dt),EXTRACT(DAY FROM s.dt));

    -- Baseline products begin at the documented historical floor.
    FOR p IN (SELECT * FROM retailx_stg_products WHERE batch_id=p_batch_id) LOOP
      SELECT COUNT(*) INTO n FROM dim_product WHERE product_id=p.product_id AND valid_from=DATE '1900-01-01';
      IF n=0 THEN
        SELECT supplier_key INTO sk FROM dim_supplier WHERE supplier_id=p.supplier_id;
        INSERT INTO dim_product(product_id,product_name,category,unit_cost,list_price,supplier_key,valid_from,valid_to)
        VALUES(p.product_id,p.product_name,p.category,p.unit_cost,p.list_price,sk,DATE '1900-01-01',DATE '9999-12-31');
      ELSE
        SELECT COUNT(*) INTO n FROM dim_product d JOIN dim_supplier s ON s.supplier_key=d.supplier_key
        WHERE d.product_id=p.product_id AND d.valid_from=DATE '1900-01-01'
          AND DECODE(d.category,p.category,1,0)=1 AND DECODE(d.product_name,p.product_name,1,0)=1
          AND d.unit_cost=p.unit_cost AND d.list_price=p.list_price AND s.supplier_id=p.supplier_id;
        IF n<>1 THEN RAISE_APPLICATION_ERROR(-20103,'Baseline product differs from history'); END IF;
      END IF;
    END LOOP;

    FOR u IN (SELECT * FROM retailx_stg_product_updates WHERE batch_id=p_batch_id
              ORDER BY product_id,effective_from) LOOP
      SELECT supplier_key INTO sk FROM dim_supplier WHERE supplier_id=u.supplier_id;
      SELECT COUNT(*) INTO n FROM dim_product WHERE product_id=u.product_id AND valid_from=u.effective_from;
      IF n=1 THEN
        SELECT COUNT(*) INTO n FROM dim_product WHERE product_id=u.product_id AND valid_from=u.effective_from
          AND DECODE(category,u.category,1,0)=1 AND DECODE(product_name,u.product_name,1,0)=1
          AND unit_cost=u.unit_cost AND list_price=u.list_price AND supplier_key=sk;
        IF n<>1 THEN RAISE_APPLICATION_ERROR(-20103,'Conflicting product version'); END IF;
      ELSE
        -- An unchanged update may have been skipped on an earlier run.
        SELECT COUNT(*) INTO n FROM dim_product
        WHERE product_id=u.product_id AND valid_from<=u.effective_from AND valid_to>u.effective_from
          AND DECODE(category,u.category,1,0)=1 AND DECODE(product_name,u.product_name,1,0)=1
          AND unit_cost=u.unit_cost AND list_price=u.list_price AND supplier_key=sk;
        IF n=1 THEN CONTINUE; END IF;
        SELECT product_key,valid_from,valid_to,category,product_name,unit_cost,list_price,supplier_key
        INTO pk,vf,vt,cat,pname,cost,price,supp FROM dim_product
        WHERE product_id=u.product_id AND valid_to=DATE '9999-12-31';
        IF u.effective_from<=vf OR u.effective_from>=vt THEN
          RAISE_APPLICATION_ERROR(-20103,'Out-of-order product change');
        END IF;
        IF NVL(cat,CHR(0))<>NVL(u.category,CHR(0))
          OR NVL(pname,CHR(0))<>NVL(u.product_name,CHR(0))
          OR cost<>u.unit_cost OR price<>u.list_price OR supp<>sk THEN
          SELECT COUNT(*) INTO n FROM fact_sales WHERE product_key=pk
            AND transaction_ts>=CAST(u.effective_from AS TIMESTAMP);
          IF n<>0 THEN RAISE_APPLICATION_ERROR(-20103,'Change would invalidate committed facts'); END IF;
          UPDATE dim_product SET valid_to=u.effective_from WHERE product_key=pk;
          INSERT INTO dim_product(product_id,product_name,category,unit_cost,list_price,supplier_key,valid_from,valid_to)
          VALUES(u.product_id,u.product_name,u.category,u.unit_cost,u.list_price,sk,u.effective_from,DATE '9999-12-31');
        END IF;
      END IF;
    END LOOP;

    -- Never overwrite an existing transaction. Reconciliation checks replays.
    INSERT INTO fact_sales(transaction_id,transaction_ts,date_key,customer_key,product_key,store_key,
      channel_key,payment_key,quantity,unit_price,discount_pct,gross_amount,net_amount,batch_id,raw_id)
    SELECT s.transaction_id,s.transaction_ts,d.date_key,NVL(c.customer_key,0),p.product_key,t.store_key,
      ch.channel_key,pm.payment_key,s.quantity,s.unit_price,s.discount_pct,s.gross_amount,s.net_amount,s.batch_id,s.raw_id
    FROM retailx_stg_sales s
    JOIN dim_date d ON d.calendar_date=TRUNC(CAST(s.transaction_ts AS DATE))
    LEFT JOIN dim_customer c ON c.customer_id=s.customer_id
    JOIN dim_product p ON p.product_id=s.product_id
      AND s.transaction_ts>=CAST(p.valid_from AS TIMESTAMP) AND s.transaction_ts<CAST(p.valid_to AS TIMESTAMP)
    JOIN dim_store t ON t.store_id=s.store_id
    JOIN dim_channel ch ON ch.channel_name=s.channel
    JOIN dim_payment pm ON pm.payment_method=s.payment_method
    WHERE s.batch_id=p_batch_id
      AND NOT EXISTS (SELECT 1 FROM fact_sales f WHERE f.transaction_id=s.transaction_id)
      AND (s.customer_id IS NULL OR c.customer_key IS NOT NULL);
    reconcile(p_batch_id);
  END;
END retailx_warehouse;
/
