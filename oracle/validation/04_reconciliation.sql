-- Run as a script in SQL Developer (F5). Edit the batch ID below.
DEFINE batch_id = oct26_v1
SET PAGESIZE 200
SET LINESIZE 220

WITH counts AS (
  SELECT f.entity, f.filename, f.file_id, f.source_count,
         COUNT(r.raw_id) landed_count,
         COUNT(CASE WHEN o.status='A' THEN 1 END) accepted_count,
         COUNT(CASE WHEN o.status='R' THEN 1 END) rejected_count,
         COUNT(CASE WHEN o.status='Q' THEN 1 END) duplicate_quarantined_count
  FROM retailx_source_file f
  LEFT JOIN retailx_raw r ON r.batch_id=f.batch_id AND r.entity=f.entity AND r.file_id=f.file_id
  LEFT JOIN retailx_outcome o ON o.raw_id=r.raw_id
  WHERE f.batch_id='&batch_id'
  GROUP BY f.entity,f.filename,f.file_id,f.source_count
)
SELECT entity,filename,source_count,landed_count,accepted_count,rejected_count,
       duplicate_quarantined_count,
       source_count-accepted_count-rejected_count-duplicate_quarantined_count AS difference,
       CASE WHEN source_count=landed_count AND
         source_count=accepted_count+rejected_count+duplicate_quarantined_count
         THEN 'PASS' ELSE 'FAIL' END AS reconciliation
FROM counts ORDER BY entity,filename;

SELECT o.entity,o.status,o.reason_code,COUNT(*) AS records
FROM retailx_outcome o
WHERE o.batch_id='&batch_id'
GROUP BY o.entity,o.status,o.reason_code
ORDER BY o.entity,o.status,o.reason_code;

SELECT COUNT(*) AS accepted_sales,NVL(SUM(net_amount),0) AS accepted_net
FROM retailx_stg_sales WHERE batch_id='&batch_id';
