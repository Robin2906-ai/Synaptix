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

## Frontend

`components/SynaptixApp.tsx` holds navigation, feed and search state. `useAssistant.ts` owns the chat;
`PosterFront`, `QuickEdition`, `SharePoster`, `ProofClipping`, `AssistantView`, `ArticleReader`, `EditionMasthead`, `StoryCard`, `HeadlineRail` and `CoveragePanels` render each part.
`app/page.tsx` and `app/story/[id]/page.tsx` both render the app, the second with a story loaded on the server.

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
