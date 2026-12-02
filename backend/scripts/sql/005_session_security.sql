CREATE TABLE access_sessions (
    id varchar(32) PRIMARY KEY,
    user_id integer NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);
CREATE INDEX ix_access_sessions_expiry ON access_sessions (expires_at);
CREATE INDEX ix_access_sessions_user ON access_sessions (user_id);

CREATE TABLE request_counters (
    bucket varchar(64) PRIMARY KEY,
    hits integer NOT NULL,
    expires_at timestamptz NOT NULL
);
CREATE INDEX ix_request_counters_expiry ON request_counters (expires_at);
