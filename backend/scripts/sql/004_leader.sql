ALTER TABLE incidents
    ADD COLUMN linking_status varchar(12) NOT NULL DEFAULT 'pending',
    ADD COLUMN link_reviewed_revision integer,
    ADD COLUMN link_review_reason text,
    ADD COLUMN link_reviewed_by integer REFERENCES users(id),
    ADD COLUMN link_reviewed_at timestamptz,
    ADD COLUMN reassessment_requested_by integer REFERENCES users(id),
    ADD COLUMN reassessment_requested_at timestamptz,
    ADD COLUMN reassessment_reason text,
    ADD COLUMN borough varchar(20),
    ADD COLUMN latitude double precision,
    ADD COLUMN longitude double precision,
    ADD CONSTRAINT ck_incident_coordinates CHECK (
        (latitude IS NULL AND longitude IS NULL) OR
        (latitude IS NOT NULL AND longitude IS NOT NULL
            AND latitude BETWEEN 40.45 AND 40.95 AND longitude BETWEEN -74.27 AND -73.68)
    );

UPDATE incidents AS incident SET
    linking_status = 'linked',
    link_reviewed_revision = history.revision
FROM (
    SELECT incident_id, max(evidence_revision) AS revision
    FROM incident_villains WHERE status = 'confirmed' GROUP BY incident_id
) AS history
WHERE incident.id = history.incident_id;

UPDATE incidents SET status = 'awaiting_analysis'
WHERE status = 'reviewed'
  AND (reviewed_revision IS DISTINCT FROM evidence_revision OR
       link_reviewed_revision IS DISTINCT FROM evidence_revision);

CREATE INDEX ix_incidents_observed ON incidents (observed_at DESC, id DESC);
CREATE INDEX ix_incidents_borough ON incidents (borough);
