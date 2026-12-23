-- Oracle 19c or later. Run once in the WP2 development schema.
CREATE TABLE retailx_source_file (
    batch_id VARCHAR2(100) NOT NULL,
    entity VARCHAR2(30) NOT NULL,
    file_id VARCHAR2(64) NOT NULL,
    filename VARCHAR2(255) NOT NULL,
    source_uri VARCHAR2(2000) NOT NULL,
    source_count NUMBER NOT NULL,
    schema_version VARCHAR2(30) NOT NULL,
    schema_error VARCHAR2(1000),
    loaded_at TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT rx_file_pk PRIMARY KEY (batch_id, entity, file_id),
    CONSTRAINT rx_file_name_uk UNIQUE (batch_id, entity, filename)
);

CREATE TABLE retailx_raw (
    raw_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id VARCHAR2(100) NOT NULL,
    entity VARCHAR2(30) NOT NULL,
    file_id VARCHAR2(64) NOT NULL,
    filename VARCHAR2(255) NOT NULL,
    row_no NUMBER NOT NULL,
    ingestion_ts TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    raw_payload CLOB NOT NULL,
    parsed_json CLOB,
    row_hash VARCHAR2(64),
    parse_error VARCHAR2(1000),
    CONSTRAINT rx_raw_file_fk FOREIGN KEY (batch_id, entity, file_id)
      REFERENCES retailx_source_file (batch_id, entity, file_id),
    CONSTRAINT rx_raw_row_uk UNIQUE (batch_id, entity, file_id, row_no),
    CONSTRAINT rx_raw_json_ck CHECK (parsed_json IS JSON)
);

-- Append-only for ordinary DML. Administrative DDL is outside this control.
CREATE OR REPLACE TRIGGER rx_raw_immutable
BEFORE UPDATE OR DELETE ON retailx_raw
BEGIN
    RAISE_APPLICATION_ERROR(-20001, 'Raw records are immutable');
END;
/
CREATE OR REPLACE TRIGGER rx_file_immutable
BEFORE UPDATE OR DELETE ON retailx_source_file
BEGIN
    RAISE_APPLICATION_ERROR(-20001, 'Source file records are immutable');
END;
/
