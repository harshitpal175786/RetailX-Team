CREATE TABLE rx_outcome (
 batch_id VARCHAR2(64), dataset VARCHAR2(64), file_id VARCHAR2(64), row_no INTEGER,
 business_id VARCHAR2(128), outcome VARCHAR2(12) NOT NULL, reason VARCHAR2(64),
 PRIMARY KEY(dataset,file_id,row_no),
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
