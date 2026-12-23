-- Run after a WP2 load. Each file must show a zero difference.
SELECT batch_id,filename,source_count,raw_count,staged_count,accepted_count,rejected_count,
       quarantined_count,source_count-accepted_count-rejected_count-quarantined_count AS difference
FROM rx_file_balance ORDER BY batch_id,filename;

SELECT batch_id,dataset,outcome,reason,COUNT(*) AS records
FROM rx_outcome GROUP BY batch_id,dataset,outcome,reason ORDER BY 1,2,3,4;

-- Check the existence of the original without printing private records.
SELECT batch_id,reason,COUNT(*) AS excluded,
       SUM(CASE WHEN payload IS NULL THEN 1 ELSE 0 END) AS missing_payload
FROM rx_rejects GROUP BY batch_id,reason ORDER BY 1,2;

SELECT object_name,object_type,status FROM user_objects
WHERE object_name IN ('RX_RAW_IMMUTABLE','RX_FILES_IMMUTABLE','RX_DATE','RX_NUMBER','RX_ASSERT_BATCH');

SELECT trigger_name,status FROM user_triggers
WHERE trigger_name IN ('RX_RAW_IMMUTABLE','RX_FILES_IMMUTABLE');
