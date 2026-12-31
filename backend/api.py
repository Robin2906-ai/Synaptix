import os
from contextlib import asynccontextmanager
import asyncio
from datetime import datetime
from fastapi import FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.background import BackgroundTask
from pydantic import BaseModel, Field
import psycopg

from openai_config import load_project_env
from research_engine import answer_question, stream_answer_events
from chat_guard import GuardError, get_chat_gate
from request_limits import ChatBodyLimitMiddleware
from article_images import image_from_html, safe_image_url
from news_collector import has_story_text

load_project_env()


# ============================================================
# APP
# ============================================================

@asynccontextmanager
async def lifespan(_app):
    if os.getenv("SYNAPTIX_WARM_LOCAL_MODELS") == "1":
        from model_warmup import warm_models
        try:
            report = await asyncio.to_thread(warm_models)
            print("Local retrieval warmup:", report)
            await asyncio.to_thread(warm_models, reranker=True)
        except Exception as error:
            # Stories still load, and questions still work in search order.
            print(f"Local model unavailable: {type(error).__name__}")
    yield


app = FastAPI(
    title="Synaptix Technology Intelligence API",
    description="AI-powered technology intelligence backend",
    version="1.1.0",
    lifespan=lifespan,
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(ChatBodyLimitMiddleware)
origins = [
    value.strip() for value in os.getenv(
        "SYNAPTIX_ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",") if value.strip() and value.strip() != "*"
]
app.add_middleware(
    CORSMiddleware, allow_origins=origins, allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.exception_handler(RequestValidationError)
async def validation_error(_request, _error):
    # FastAPI's default validation response may echo invalid submitted values.
    return JSONResponse({"detail": "Invalid request."}, status_code=422)


def acquire_chat(authorization, http_request):
    try:
        gate = get_chat_gate()
        key = gate.policy.public_session_key
        if key:
            from public_sessions import COOKIE_NAME, issue_token, session_digest
            cookie = http_request.cookies.get(COOKIE_NAME)
            new = session_digest(key, cookie) is None
            token = issue_token(key) if new else cookie
            return gate.acquire("Bearer " + token, newly_issued=new), token if new else None
        return gate.acquire(authorization), None
    except GuardError as error:
        headers = {}
        if error.retry_after is not None:
            headers["Retry-After"] = str(error.retry_after)
        if error.status == 401:
            headers["WWW-Authenticate"] = "Bearer"
        raise HTTPException(status_code=error.status, detail=str(error), headers=headers) from None
    except ValueError:
        raise HTTPException(status_code=503, detail="Chat access is not configured.") from None


def set_free_cookie(response, token):
    if token:
        from public_sessions import COOKIE_NAME, COOKIE_PATH, TTL_SECONDS
        response.set_cookie(COOKIE_NAME, token, max_age=TTL_SECONDS, secure=True,
                            httponly=True, samesite="strict", path=COOKIE_PATH)
    response.headers["Cache-Control"] = "no-store"


# ============================================================
# DATABASE
# ============================================================

def get_connection():
    return psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"), connect_timeout=5)


# ============================================================
# MODELS
# ============================================================

class ChatRequest(BaseModel):
    question: str
    conversation_context: str = ""
    # The story open beside the chat, if any.
    article_id: int | None = Field(default=None, ge=1, le=2_147_483_647)

    def options(self):
        values = {"conversation_context": self.conversation_context, "article_id": self.article_id}
        return {key: value for key, value in values.items() if value}


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/")
def root():
    return {
        "status": "online",
        "message": "Tech Intelligence API is running"
    }


@app.get("/health/live")
def health_live():
    return {"status": "online"}


@app.get("/health/ready")
def health_ready():
    from db_setup import schema_status
    try:
        if not get_chat_gate().ready():
            return JSONResponse({"status": "not_ready"}, status_code=503)
        with get_connection() as connection:
            connection.read_only = True
            status = schema_status(connection)
        if not status["ready"]:
            return JSONResponse({"status": "not_ready"}, status_code=503)
        return {"status": "ready"}
    except Exception as error:
        print(f"READINESS ERROR: {type(error).__name__}")
        return JSONResponse({"status": "not_ready"}, status_code=503)


@app.get("/health/news")
def health_news():
    from refresh_status import read_status
    try:
        with get_connection() as connection:
            return read_status(connection)
    except Exception as error:
        print(f"NEWS HEALTH ERROR: {type(error).__name__}")
        return JSONResponse({"status": "unavailable"}, status_code=503)


# ============================================================
# ARTICLES
# ============================================================

ARTICLE_COLUMNS = """
    id, title, source, url, category, companies, technologies, importance,
    ai_summary, beginner_explanation, why_it_matters, published_at,
    to_jsonb(articles)->>'image_url', description
"""


def utc_time(value):
    # Feed times are stored as UTC without a zone. Browsers read a bare time as local.
    return value.isoformat() + "Z" if isinstance(value, datetime) and value.tzinfo is None else value


def add_analysis_basis(cursor, articles, descriptions):
    """Say what each briefing was written from: "page", "feed", "title" or unknown (null).

    Databases from before source tracking lack the table, and their older rows
    can still hold the feed text, which is enough to spot link-only items.
    """
    known = {}
    if articles:
        cursor.execute("SELECT to_regclass('public.article_origins') IS NOT NULL")
        row = cursor.fetchone()
        if row and row[0] is True:
            cursor.execute("SELECT article_id, analysis_input FROM article_origins WHERE article_id = ANY(%s)",
                           ([article["id"] for article in articles],))
            known = dict(cursor.fetchall())
    for article, description in zip(articles, descriptions):
        article["analysis_basis"] = known.get(article["id"]) or (
            None if not description else "feed" if has_story_text(description) else "title")
    return articles


def serialize_article(row):
    return {
        "id": row[0], "title": row[1], "source": row[2], "url": row[3],
        "category": row[4], "companies": row[5] or [], "technologies": row[6] or [],
        "importance": row[7] or 1, "ai_summary": row[8],
        "beginner_explanation": row[9], "why_it_matters": row[10],
        "published_at": utc_time(row[11]),
        "image_url": (safe_image_url(row[12], row[3]) if len(row) > 12 else None)
            or (image_from_html(row[13], row[3]) if len(row) > 13 else None),
    }


def story_text(row):
    return row[13] if len(row) > 13 else None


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
        rows = cursor.fetchall()
        articles = add_analysis_basis(cursor, [serialize_article(row) for row in rows], [story_text(row) for row in rows])
    finally:
        cursor.close()
        connection.close()
    return {"count": len(articles), "articles": articles}


class ArticleSearchRequest(BaseModel):
    # POST instead of GET keeps user-entered search terms out of URLs and access logs.
    query: str = Field(default="", max_length=250)
    category: str = Field(default="", max_length=100)
    company: str = Field(default="", max_length=200)
    ids: list[int] | None = Field(default=None, max_length=200)
    sort: str = Field(default="latest", pattern="^(latest|impact)$")
    offset: int = Field(default=0, ge=0, le=10000)
    limit: int = Field(default=50, ge=1, le=100)


@app.post("/articles/search")
def search_articles(request: ArticleSearchRequest):
    """Read-only database-wide news search. No LLM, embedding, or web calls."""
    if request.ids is not None and not request.ids:
        return {"count": 0, "articles": [], "has_more": False}
    where = ["is_tech = TRUE"]
    params = []
    terms = dict.fromkeys(request.query.lower().split()[:12])
    for term in terms:
        # Literal substring matching; wildcard characters are not SQL operators.
        where.append("""strpos(lower(concat_ws(' ', title, source, category,
                     ai_summary, beginner_explanation, why_it_matters,
                     array_to_string(companies, ' '), array_to_string(technologies, ' '))), %s) > 0""")
        params.append(term)
    if request.company.strip():
        where.append("EXISTS (SELECT 1 FROM unnest(companies) AS names(name) WHERE lower(name) = lower(%s))")
        params.append(request.company.strip())
    if request.category.strip() and request.category != "All":
        where.append("category = %s")
        params.append(request.category)
    if request.ids is not None:
        where.append("id = ANY(%s)")
        params.append([value for value in request.ids if value > 0])
    order = ("importance DESC NULLS LAST, published_at DESC NULLS LAST, id DESC"
             if request.sort == "impact" else
             "published_at DESC NULLS LAST, importance DESC NULLS LAST, id DESC")
    try:
        with get_connection() as connection:
            connection.read_only = True
            with connection.cursor() as cursor:
                cursor.execute("SET LOCAL statement_timeout = '5s'")
                cursor.execute(
                    f"SELECT {ARTICLE_COLUMNS} FROM articles WHERE {' AND '.join(where)} "
                    f"ORDER BY {order} LIMIT %s OFFSET %s",
                    (*params, request.limit + 1, request.offset),
                )
                rows = cursor.fetchall()
                page = rows[:request.limit]
                articles = add_analysis_basis(cursor, [serialize_article(row) for row in page],
                                              [story_text(row) for row in page])
    except Exception as error:
        print(f"NEWS SEARCH ERROR: {type(error).__name__}")
        raise HTTPException(status_code=503, detail="News search is unavailable.") from None
    return {"count": len(articles), "articles": articles, "has_more": len(rows) > request.limit}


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
        if row is None:
            raise HTTPException(status_code=404, detail="Article not found.")
        return add_analysis_basis(cursor, [serialize_article(row)], [story_text(row)])[0]
    finally:
        cursor.close()
        connection.close()


# ============================================================
# CHAT
# ============================================================

@app.post("/chat")
def chat(request: ChatRequest, http_request: Request, response: Response, authorization: str | None = Header(default=None)):

    question = request.question.strip()

    if len(request.conversation_context) > 4000:
        return {"error": "Conversation context is too long."}

    if len(question) > 8000:
        return {"error": "Question is too long. Maximum 8000 characters."}

    if not question:
        return {
            "answer": "Please enter a technology question."
        }

    lease, token = acquire_chat(authorization, http_request)
    set_free_cookie(response, token)
    try:

        answer = answer_question(question, **request.options())

        return {
            "answer": answer
        }

    except Exception as e:

        print(f"CHAT ERROR: {type(e).__name__}")

        return {
            "answer": "Sorry, I was unable to generate an answer.",
            "error": "Unable to generate an answer.",
        }
    finally:
        lease.release()

@app.post("/chat/stream")
def chat_stream(request: ChatRequest, http_request: Request, authorization: str | None = Header(default=None)):
    if os.getenv("SYNAPTIX_CHAT_STREAM", "1") != "1":
        raise HTTPException(status_code=409, detail="Streaming is disabled.")
    question = request.question.strip()
    if not question or len(question) > 8000 or len(request.conversation_context) > 4000:
        raise HTTPException(status_code=400, detail="Enter a question of 1–8000 characters.")
    lease, token = acquire_chat(authorization, http_request)

    def guarded_events():
        try:
            yield from stream_answer_events(question, **request.options())
        finally:
            lease.release()

    response = StreamingResponse(
        guarded_events(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        background=BackgroundTask(lease.release),
    )
    set_free_cookie(response, token)
    return response


# ============================================================
# READING ALOUD
# ============================================================

class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    paragraph: bool = False


@app.get("/speech")
def speech_available(response: Response):
    from natural_voice import get_voice
    response.headers["Cache-Control"] = "no-store"
    return {"available": get_voice() is not None}


@app.post("/speech")
def speech(request: SpeechRequest):
    """A short text as sound, made on this computer without any AI provider."""
    from natural_voice import speak
    sound = speak(request.text, paragraph=request.paragraph)
    if sound is None:
        raise HTTPException(status_code=404, detail="The natural voice is not available.")
    return Response(sound, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@app.get("/wire")
def publisher_wire(response: Response):
    from live_wire import headlines
    response.headers["Cache-Control"] = "no-store"
    return {"headlines": headlines()}


@app.get("/articles/{article_id}/original")
def original_excerpt(article_id: int, response: Response):
    from original_excerpt import ExcerptBusy, fetch_excerpt

    response.headers["Cache-Control"] = "no-store"
    if article_id < 1:
        raise HTTPException(404, "Article not found.")
    # Release the database connection before any outbound request.
    with get_connection() as conn, conn.cursor() as cursor:
        cursor.execute("SELECT url FROM articles WHERE id = %s AND is_tech = TRUE", (article_id,))
        row = cursor.fetchone()
    if not row:
        raise HTTPException(404, "Article not found.")
    try:
        return fetch_excerpt(row[0]) or {"excerpt": None}
    except ExcerptBusy:
        raise HTTPException(429, "Please try again shortly.", headers={"Retry-After": "60"})
