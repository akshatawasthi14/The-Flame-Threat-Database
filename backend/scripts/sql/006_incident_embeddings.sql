CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;

CREATE TABLE incident_embeddings (
    incident_id integer PRIMARY KEY REFERENCES incidents(id) ON DELETE CASCADE,
    model_name text NOT NULL,
    text_version integer NOT NULL,
    embedding vector(768) NOT NULL
);

CREATE FUNCTION invalidate_incident_embedding() RETURNS trigger
LANGUAGE plpgsql SET search_path FROM CURRENT AS $$
BEGIN
    DELETE FROM incident_embeddings WHERE incident_id = NEW.id;
    RETURN NEW;
END;
$$;

CREATE TRIGGER incident_embedding_text_changed
AFTER UPDATE OF summary, description ON incidents
FOR EACH ROW
WHEN (OLD.summary IS DISTINCT FROM NEW.summary OR OLD.description IS DISTINCT FROM NEW.description)
EXECUTE FUNCTION invalidate_incident_embedding();
