SELECT event_type,device_os,COUNT(*) AS events
FROM retailx_analytics.curated_activity WHERE batch_id='oct26_v1'
GROUP BY event_type,device_os ORDER BY events DESC,event_type,device_os;
