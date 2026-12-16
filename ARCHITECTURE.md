# Synaptix Architecture

## Technology Stack

- Frontend: Next.js
- Backend: Python and FastAPI
- Database: PostgreSQL and pgvector
- Embeddings: all-MiniLM-L6-v2
- Generation: GPT-6 Luna
- Web research: Tavily

## Knowledge Pipeline

RSS collection -> Article processing ->
Content cleaning -> Chunking -> Local embeddings ->
Vector index

## Experimental V5 Retrieval

Query routing -> Semantic search ->
Adaptive relevance filtering -> Deduplication ->
Context budgeting

V2 remains experimental until retrieval quality
and end-to-end generation are validated.

## Privacy

Credentials remain outside version control.
Retrieval benchmarks avoid logging raw user queries.
External API providers process submitted request data.
