CREATE SCHEMA IF NOT EXISTS verity;

CREATE TABLE IF NOT EXISTS verity.documents (
    document_id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    size_bytes BIGINT NOT NULL CHECK (size_bytes > 0),
    sections JSONB NOT NULL,
    warnings JSONB NOT NULL DEFAULT '[]',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS verity.chunks (
    chunk_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL
        REFERENCES verity.documents(document_id),
    chunk_index INTEGER NOT NULL,
    locator TEXT NOT NULL,
    content TEXT NOT NULL,
    start_offset INTEGER NOT NULL,
    end_offset INTEGER NOT NULL,
    word_count INTEGER NOT NULL CHECK (word_count > 0),
    page INTEGER,
    heading TEXT,
    UNIQUE (document_id, chunk_index),
    CHECK (start_offset >= 0),
    CHECK (end_offset > start_offset)
);

CREATE TABLE IF NOT EXISTS verity.sources (
    source_key TEXT PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS verity.document_versions (
    source_key TEXT NOT NULL
        REFERENCES verity.sources(source_key),
    version INTEGER NOT NULL CHECK (version > 0),
    document_id TEXT NOT NULL
        REFERENCES verity.documents(document_id),
    filename TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (source_key, version)
);

CREATE TABLE IF NOT EXISTS verity.ingestion_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,
    source_key TEXT NOT NULL,
    document_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN (
            'ingested',
            'duplicate',
            'content_reused'
        )
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_verity_versions_document
    ON verity.document_versions(document_id);

CREATE INDEX IF NOT EXISTS idx_verity_events_source
    ON verity.ingestion_events(source_key, created_at);
