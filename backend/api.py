import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import psycopg

from openai_config import load_project_env
from research_engine import answer_question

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

@app.get("/articles")
def get_articles(limit: int = 12):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            id,
            title,
            source,
            url,
            category,
            companies,
            technologies,
            importance,
            ai_summary,
            beginner_explanation,
            why_it_matters,
            published_at
        FROM articles
        WHERE is_tech = TRUE
        ORDER BY published_at DESC NULLS LAST, importance DESC
        LIMIT %s
        """,
        (limit,)
    )

    rows = cursor.fetchall()

    cursor.close()
    connection.close()

    articles = []

    for row in rows:

        articles.append(
            {
                "id": row[0],
                "title": row[1],
                "source": row[2],
                "url": row[3],
                "category": row[4],
                "companies": row[5] or [],
                "technologies": row[6] or [],
                "importance": row[7] or 1,
                "ai_summary": row[8],
                "beginner_explanation": row[9],
                "why_it_matters": row[10],
                "published_at": row[11],
            }
        )

    return {
        "count": len(articles),
        "articles": articles,
    }


# ============================================================
# CHAT
# ============================================================

@app.post("/chat")
def chat(request: ChatRequest):

    question = request.question.strip()

    if not question:
        return {
            "answer": "Please enter a technology question."
        }

    try:

        answer = answer_question(question)

        return {
            "answer": answer
        }

    except Exception as e:

        print(f"CHAT ERROR: {type(e).__name__}")

        return {
            "answer": "Sorry, I was unable to generate an answer.",
            "error": "Unable to generate an answer.",
        }