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
