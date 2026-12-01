-- Source of truth for the database. Safe to run repeatedly.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    email         TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'analyst' CHECK (role IN ('analyst','admin')),
    clearance     SMALLINT NOT NULL DEFAULT 1 CHECK (clearance BETWEEN 1 AND 4),
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_users_email ON users (lower(email));

CREATE TABLE IF NOT EXISTS villains (
    id             SERIAL PRIMARY KEY,
    name           TEXT NOT NULL CHECK (length(btrim(name)) > 0),
    aliases        TEXT[] NOT NULL DEFAULT '{}',
    abilities      TEXT[] NOT NULL DEFAULT '{}',
    affiliations   TEXT[] NOT NULL DEFAULT '{}',
    last_location  TEXT,
    last_lat       DOUBLE PRECISION CHECK (last_lat BETWEEN -90 AND 90),
    last_lng       DOUBLE PRECISION CHECK (last_lng BETWEEN -180 AND 180),
    status         TEXT NOT NULL DEFAULT 'unknown'
                   CHECK (status IN ('active','dormant','captured','deceased','unknown')),
    threat_level   TEXT CHECK (threat_level IN ('Low','Medium','High','Critical')),
    threat_reason  TEXT,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT villain_threat_needs_reason CHECK (threat_level IS NULL OR length(btrim(threat_reason)) > 0),
    CONSTRAINT villain_coords_paired CHECK ((last_lat IS NULL) = (last_lng IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_villains_name ON villains (lower(name));

CREATE TABLE IF NOT EXISTS incidents (
    id               SERIAL PRIMARY KEY,
    title            TEXT NOT NULL CHECK (length(btrim(title)) > 0),
    description      TEXT NOT NULL DEFAULT '',
    event_time       TIMESTAMPTZ NOT NULL,
    location         TEXT,
    lat              DOUBLE PRECISION CHECK (lat BETWEEN -90 AND 90),
    lng              DOUBLE PRECISION CHECK (lng BETWEEN -180 AND 180),
    category         TEXT NOT NULL DEFAULT 'other',
    ability_category TEXT NOT NULL DEFAULT 'unknown',
    ability_tags     TEXT[] NOT NULL DEFAULT '{}',
    impact_level     SMALLINT CHECK (impact_level BETWEEN 1 AND 10),
    energy_intensity REAL CHECK (energy_intensity >= 0),
    threat_level     TEXT CHECK (threat_level IN ('Low','Medium','High','Critical')),
    threat_reason    TEXT,
    clearance        SMALLINT NOT NULL DEFAULT 1 CHECK (clearance BETWEEN 1 AND 4),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT incident_threat_needs_reason CHECK (threat_level IS NULL OR length(btrim(threat_reason)) > 0),
    CONSTRAINT incident_coords_paired CHECK ((lat IS NULL) = (lng IS NULL))
);

CREATE TABLE IF NOT EXISTS reports (
    id          SERIAL PRIMARY KEY,
    incident_id INTEGER REFERENCES incidents(id) ON DELETE CASCADE,
    villain_id  INTEGER REFERENCES villains(id) ON DELETE SET NULL,
    content     TEXT NOT NULL CHECK (length(btrim(content)) > 0),
    source_type TEXT NOT NULL CHECK (source_type IN ('sighting','eyewitness','archive')),
    reliability REAL NOT NULL DEFAULT 0.5 CHECK (reliability BETWEEN 0 AND 1),
    clearance   SMALLINT NOT NULL DEFAULT 1 CHECK (clearance BETWEEN 1 AND 4),
    created_by  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS incident_villains (
    id                  SERIAL PRIMARY KEY,
    incident_id         INTEGER NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    villain_id          INTEGER NOT NULL REFERENCES villains(id) ON DELETE CASCADE,
    status              TEXT NOT NULL DEFAULT 'suggested'
                        CHECK (status IN ('suggested','confirmed','rejected')),
    source              TEXT NOT NULL CHECK (source IN ('manual','ml')),
    evidence_report_ids INTEGER[] NOT NULL DEFAULT '{}',
    clearance           SMALLINT NOT NULL DEFAULT 1 CHECK (clearance BETWEEN 1 AND 4),
    reviewed_by         INTEGER REFERENCES users(id) ON DELETE SET NULL,
    reviewed_at         TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ux_incident_villain UNIQUE (incident_id, villain_id)
);

CREATE TABLE IF NOT EXISTS document_chunks (
    id          SERIAL PRIMARY KEY,
    report_id   INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    text        TEXT NOT NULL,
    embedding   vector(384) NOT NULL,
    tsv         TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', text)) STORED,
    clearance   SMALLINT NOT NULL CHECK (clearance BETWEEN 1 AND 4),
    event_time  TIMESTAMPTZ,
    location    TEXT,
    CONSTRAINT ux_chunk UNIQUE (report_id, chunk_index)
);

CREATE TABLE IF NOT EXISTS threat_assessments (
    id              SERIAL PRIMARY KEY,
    incident_id     INTEGER NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    suggested_level TEXT NOT NULL CHECK (suggested_level IN ('Low','Medium','High','Critical')),
    confidence      REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    reason          TEXT NOT NULL,
    model_version   TEXT NOT NULL,
    review_required BOOLEAN NOT NULL DEFAULT TRUE,
    review_status   TEXT NOT NULL DEFAULT 'suggested'
                    CHECK (review_status IN ('suggested','confirmed','rejected')),
    clearance       SMALLINT NOT NULL DEFAULT 1 CHECK (clearance BETWEEN 1 AND 4),
    reviewed_by     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    reviewed_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- at most one pending assessment per incident and clearance level
CREATE UNIQUE INDEX IF NOT EXISTS ux_pending_assessment
    ON threat_assessments (incident_id, clearance) WHERE review_status = 'suggested';

CREATE TABLE IF NOT EXISTS alerts (
    id           SERIAL PRIMARY KEY,
    type         TEXT NOT NULL
                 CHECK (type IN ('repeated_location','repeated_ability','timing_cluster','frequency_spike')),
    dedupe_key   TEXT NOT NULL UNIQUE,
    description  TEXT NOT NULL,
    incident_ids INTEGER[] NOT NULL,
    clearance    SMALLINT NOT NULL DEFAULT 1 CHECK (clearance BETWEEN 1 AND 4),
    status       TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','acknowledged','dismissed')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id          BIGSERIAL PRIMARY KEY,
    user_id     INTEGER,                 -- no FK: the trail must outlive the user
    action      TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id   INTEGER,
    "timestamp" TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- append-only is enforced by the database, not only by missing API routes
CREATE OR REPLACE FUNCTION forbid_audit_change() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'audit_logs is append-only';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_append_only ON audit_logs;
CREATE TRIGGER trg_audit_append_only
    BEFORE UPDATE OR DELETE ON audit_logs
    FOR EACH ROW EXECUTE FUNCTION forbid_audit_change();

DROP TRIGGER IF EXISTS trg_audit_no_truncate ON audit_logs;
CREATE TRIGGER trg_audit_no_truncate
    BEFORE TRUNCATE ON audit_logs
    FOR EACH STATEMENT EXECUTE FUNCTION forbid_audit_change();
