INSERT INTO fact_activity
 SELECT business_id,batch_id,file_id,row_no,occurred_at,rx_date(rx_day_string(occurred_at),'day'),
 COALESCE(customer_id,'0'),event_type,device_type,device_os,campaign,context_source
 FROM rx_accepted WHERE batch_id=:batch AND dataset='customer_activity';
