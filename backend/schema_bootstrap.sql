-- Additive bootstrap. Never drop tables, delete rows, or replace embeddings.
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;

CREATE TABLE IF NOT EXISTS public.articles (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT,
    url TEXT NOT NULL UNIQUE,
    source TEXT,
    published_at TIMESTAMP,
    collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_tech BOOLEAN,
    category TEXT,
    companies TEXT[],
    technologies TEXT[],
    importance INTEGER,
    ai_summary TEXT,
    beginner_explanation TEXT,
    why_it_matters TEXT
);
ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS is_tech BOOLEAN;
ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS category TEXT;
ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS companies TEXT[];
ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS technologies TEXT[];
ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS importance INTEGER;
ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS ai_summary TEXT;
ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS beginner_explanation TEXT;
ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS why_it_matters TEXT;
ALTER TABLE public.articles ADD COLUMN IF NOT EXISTS image_url TEXT;

CREATE TABLE IF NOT EXISTS public.companies (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS public.article_companies (
    article_id INTEGER NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
    company_id INTEGER NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
    PRIMARY KEY (article_id, company_id)
);
CREATE TABLE IF NOT EXISTS public.article_embeddings (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    embedding public.vector(384),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS public.article_chunks (
    chunk_id BIGSERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    token_count INTEGER NOT NULL CHECK (token_count > 0),
    embedding public.vector(384) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (article_id, chunk_index)
);
CREATE TABLE IF NOT EXISTS public.article_chunks_v2 (
    chunk_id BIGSERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    token_count INTEGER NOT NULL CHECK (token_count > 0),
    embedding public.vector(384) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (article_id, chunk_index)
);
CREATE INDEX IF NOT EXISTS synaptix_feed_idx ON public.articles
    (published_at DESC NULLS LAST, importance DESC, id DESC) WHERE is_tech = TRUE;
CREATE INDEX IF NOT EXISTS synaptix_embeddings_article_idx ON public.article_embeddings (article_id);
CREATE INDEX IF NOT EXISTS synaptix_article_company_lookup_idx ON public.article_companies (company_id);


-- Optional operational metadata only. No questions, messages, user IDs,
-- addresses, response text or bearer tokens are stored. Remove expired rows
-- during quota admission or explicit maintenance.
CREATE TABLE IF NOT EXISTS public.synaptix_chat_leases (
    lease_id UUID PRIMARY KEY,
    invite_digest TEXT CHECK (invite_digest IS NULL OR invite_digest ~ '^[0-9a-f]{64}$'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    active_until TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS synaptix_chat_created_idx ON public.synaptix_chat_leases (created_at);
CREATE INDEX IF NOT EXISTS synaptix_chat_invite_created_idx ON public.synaptix_chat_leases (invite_digest, created_at);

-- A conservative UTC-day reservation counter for scheduled public-news ingestion.
CREATE TABLE IF NOT EXISTS public.synaptix_refresh_budget (
    budget_day DATE PRIMARY KEY,
    reserved_calls INTEGER NOT NULL CHECK (reserved_calls >= 0)
);


-- Public-feed negative classifications only; no personal or chat data.
CREATE TABLE IF NOT EXISTS public.synaptix_news_skip (
    url_hash TEXT PRIMARY KEY CHECK (url_hash ~ '^[0-9a-f]{64}$'),
    expires_at TIMESTAMPTZ NOT NULL
);


-- One aggregate worker status record; no user or article content.
CREATE TABLE IF NOT EXISTS public.synaptix_refresh_state (
    singleton BOOLEAN PRIMARY KEY CHECK (singleton),
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    last_success_at TIMESTAMPTZ,
    status TEXT NOT NULL CHECK (status IN ('running','ok','degraded','error'))
);

-- Where each briefing came from.
CREATE TABLE IF NOT EXISTS public.article_origins (
    article_id INTEGER PRIMARY KEY REFERENCES public.articles(id) ON DELETE CASCADE,
    publisher_url TEXT NOT NULL,
    feed_url TEXT NOT NULL,
    analysis_input TEXT NOT NULL CHECK (analysis_input IN ('page','feed','title')),
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Full article text for search and answers. Never returned by the public API.
CREATE TABLE IF NOT EXISTS public.article_texts (
    article_id INTEGER PRIMARY KEY REFERENCES public.articles(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    word_count INTEGER NOT NULL CHECK (word_count > 0),
    origin TEXT NOT NULL CHECK (origin IN ('page','feed')),
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Searchable parts of article_texts. Rebuilt from it at any time.
CREATE TABLE IF NOT EXISTS public.article_passages (
    article_id INTEGER NOT NULL REFERENCES public.article_texts(article_id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 0),
    content TEXT NOT NULL,
    embedding public.vector(384) NOT NULL,
    words TSVECTOR NOT NULL,
    PRIMARY KEY (article_id, position)
);
CREATE INDEX IF NOT EXISTS synaptix_passage_words_idx ON public.article_passages USING gin (words);
