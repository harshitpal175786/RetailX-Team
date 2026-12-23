CREATE TABLE rx_outcome (
 batch_id VARCHAR2(64), dataset VARCHAR2(64), file_id VARCHAR2(64), row_no INTEGER,
 business_id VARCHAR2(128), outcome VARCHAR2(12) NOT NULL, reason VARCHAR2(64),
 PRIMARY KEY(dataset,file_id,row_no),
 FOREIGN KEY(dataset,file_id,row_no) REFERENCES rx_stage(dataset,file_id,row_no),
 CHECK((outcome='ACCEPTED' AND reason IS NULL) OR (outcome<>'ACCEPTED' AND reason IS NOT NULL)),
 CHECK(outcome IN ('ACCEPTED','REJECTED','QUARANTINED'))
);
CREATE INDEX rx_key_lookup ON rx_outcome(dataset,business_id,outcome);
CREATE INDEX rx_outcome_batch ON rx_outcome(batch_id,outcome);
CREATE VIEW rx_rejects AS
 SELECT o.*,r.payload FROM rx_outcome o JOIN rx_raw r
 ON r.dataset=o.dataset AND r.file_id=o.file_id AND r.row_no=o.row_no
 WHERE o.outcome <> 'ACCEPTED';
CREATE VIEW rx_accepted AS
 SELECT s.* FROM rx_stage s JOIN rx_outcome o
 ON s.dataset=o.dataset AND s.file_id=o.file_id AND s.row_no=o.row_no
 WHERE o.outcome='ACCEPTED';
CREATE VIEW rx_file_balance AS
 SELECT f.batch_id,f.dataset,f.file_id,f.filename,f.source_count,
 COUNT(r.row_no) raw_count,COUNT(s.row_no) staged_count,
 SUM(CASE WHEN o.outcome='ACCEPTED' THEN 1 ELSE 0 END) accepted_count,
 SUM(CASE WHEN o.outcome='REJECTED' THEN 1 ELSE 0 END) rejected_count,
 SUM(CASE WHEN o.outcome='QUARANTINED' THEN 1 ELSE 0 END) quarantined_count
 FROM rx_files f
 LEFT JOIN rx_raw r ON r.dataset=f.dataset AND r.file_id=f.file_id AND r.batch_id=f.batch_id
 LEFT JOIN rx_stage s ON s.dataset=r.dataset AND s.file_id=r.file_id AND s.row_no=r.row_no AND s.batch_id=r.batch_id
 LEFT JOIN rx_outcome o ON o.dataset=s.dataset AND o.file_id=s.file_id AND o.row_no=s.row_no AND o.batch_id=s.batch_id
 GROUP BY f.batch_id,f.dataset,f.file_id,f.filename,f.source_count;
