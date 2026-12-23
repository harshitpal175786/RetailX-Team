-- Replace the batch literal with the committed batch being checked.
-- Capture before and after an incident checkpoint or retry.
WITH counts AS (
 SELECT f.entity,f.filename,f.file_id,f.source_count,
        COUNT(r.raw_id) AS landed,
        COUNT(CASE WHEN o.status='A' THEN 1 END) AS accepted,
        COUNT(CASE WHEN o.status='R' THEN 1 END) AS rejected,
        COUNT(CASE WHEN o.status='Q' THEN 1 END) AS quarantined
 FROM retailx_source_file f LEFT JOIN retailx_raw r
   ON r.batch_id=f.batch_id AND r.entity=f.entity AND r.file_id=f.file_id
 LEFT JOIN retailx_outcome o ON o.raw_id=r.raw_id
 WHERE f.batch_id='oct26_v1'
 GROUP BY f.entity,f.filename,f.file_id,f.source_count
)
SELECT entity,filename,source_count,landed,accepted,rejected,quarantined,
       source_count-accepted-rejected-quarantined AS difference,
       CASE WHEN source_count=landed AND source_count=accepted+rejected+quarantined
            THEN 'PASS' ELSE 'FAIL' END AS reconciliation
FROM counts ORDER BY entity,filename;

SELECT 'STAGING' AS source,COUNT(*) AS sales,NVL(SUM(net_amount),0) AS net
FROM retailx_stg_sales WHERE batch_id='oct26_v1'
UNION ALL
SELECT 'FACT',COUNT(*),NVL(SUM(net_amount),0)
FROM fact_sales WHERE batch_id='oct26_v1';

SELECT entity,status,reason_code,COUNT(*) AS records
FROM retailx_outcome WHERE batch_id='oct26_v1' AND status IN ('R','Q')
GROUP BY entity,status,reason_code ORDER BY entity,status,reason_code;
