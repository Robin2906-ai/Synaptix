CREATE TABLE IF NOT EXISTS articles (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT,
    url TEXT NOT NULL UNIQUE,
    source TEXT,
    published_at TIMESTAMP,
    image_url TEXT
);

CREATE INDEX IF NOT EXISTS articles_published_at_idx
    ON articles (published_at DESC);
