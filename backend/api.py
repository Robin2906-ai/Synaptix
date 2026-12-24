import os
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import psycopg

from openai_config import load_project_env
from research_engine import answer_question, stream_answer_events

load_project_env()


# ============================================================
# APP
# ============================================================

app = FastAPI(
    title="Tech Intelligence API",
    description="AI-powered technology intelligence backend",
    version="1.0.0",
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# DATABASE
# ============================================================

def get_connection():
    return psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"))


# ============================================================
# MODELS
# ============================================================

class ChatRequest(BaseModel):
    question: str
    conversation_context: str = ""


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/")
def root():
    return {
        "status": "online",
        "message": "Tech Intelligence API is running"
    }


# ============================================================
# ARTICLES
# ============================================================

ARTICLE_COLUMNS = """
    id, title, source, url, category, companies, technologies, importance,
    ai_summary, beginner_explanation, why_it_matters, published_at
"""


def serialize_article(row):
    return {
        "id": row[0], "title": row[1], "source": row[2], "url": row[3],
        "category": row[4], "companies": row[5] or [], "technologies": row[6] or [],
        "importance": row[7] or 1, "ai_summary": row[8],
        "beginner_explanation": row[9], "why_it_matters": row[10],
        "published_at": row[11],
    }


@app.get("/articles")
def get_articles(limit: int = Query(default=12, ge=1, le=200)):
    connection = get_connection()
    cursor = connection.cursor()
    try:
        cursor.execute(
            f"""SELECT {ARTICLE_COLUMNS}
            FROM articles WHERE is_tech = TRUE
            ORDER BY published_at DESC NULLS LAST, importance DESC, id DESC
            LIMIT %s""",
            (limit,),
        )
        articles = [serialize_article(row) for row in cursor.fetchall()]
    finally:
        cursor.close()
        connection.close()
    return {"count": len(articles), "articles": articles}


@app.get("/articles/{article_id}")
def get_article(article_id: int):
    if article_id <= 0:
        raise HTTPException(status_code=404, detail="Article not found.")
    connection = get_connection()
    cursor = connection.cursor()
    try:
        cursor.execute(
            f"""SELECT {ARTICLE_COLUMNS}
            FROM articles WHERE is_tech = TRUE AND id = %s""",
            (article_id,),
        )
        row = cursor.fetchone()
    finally:
        cursor.close()
        connection.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Article not found.")
    return serialize_article(row)


# ============================================================
# CHAT
# ============================================================

@app.post("/chat")
def chat(request: ChatRequest):

    question = request.question.strip()

    if len(request.conversation_context) > 4000:
        return {"error": "Conversation context is too long."}

    if len(question) > 8000:
        return {"error": "Question is too long. Maximum 8000 characters."}

    if not question:
        return {
            "answer": "Please enter a technology question."
        }

    try:

        answer = answer_question(question, **({"conversation_context": request.conversation_context} if request.conversation_context else {}))

        return {
            "answer": answer
        }

    except Exception as e:

        print(f"CHAT ERROR: {type(e).__name__}")

        return {
            "answer": "Sorry, I was unable to generate an answer.",
            "error": "Unable to generate an answer.",
        }

@app.post("/chat/stream")
def chat_stream(request: ChatRequest):
    if os.getenv("SYNAPTIX_EXPERIMENTAL_RESEARCH") != "1":
        raise HTTPException(status_code=409, detail="Experimental streaming is disabled.")
    question = request.question.strip()
    if not question or len(question) > 8000 or len(request.conversation_context) > 4000:
        raise HTTPException(status_code=400, detail="Enter a question of 1–8000 characters.")
    return StreamingResponse(
        stream_answer_events(question, **({"conversation_context": request.conversation_context} if request.conversation_context else {})),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
