CREATE INDEX IF NOT EXISTS ix_chunks_embedding ON document_chunks
    USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
CREATE INDEX IF NOT EXISTS ix_chunks_tsv        ON document_chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS ix_villains_name_trg ON villains USING gin (name gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_villains_loc_trg  ON villains USING gin (last_location gin_trgm_ops);
CREATE INDEX IF NOT EXISTS ix_villains_abil     ON villains USING gin (abilities);
CREATE INDEX IF NOT EXISTS ix_incidents_time    ON incidents (event_time);
CREATE INDEX IF NOT EXISTS ix_incidents_level   ON incidents (threat_level);
CREATE INDEX IF NOT EXISTS ix_reports_incident  ON reports (incident_id);
CREATE INDEX IF NOT EXISTS ix_reports_villain   ON reports (villain_id);
CREATE INDEX IF NOT EXISTS ix_links_villain     ON incident_villains (villain_id);
CREATE INDEX IF NOT EXISTS ix_audit_time        ON audit_logs ("timestamp" DESC);
