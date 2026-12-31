"""Answers that Synaptix already has. They cost no tokens and arrive at once.

Every story's briefing was written from the whole article when it was collected. "Why does it matter?"
and "What is the latest news about Samsung?" only ask to read that again.
"""
import re

from answer_context import is_overview
from article_passages import question_terms
from query_router import TOPIC_LABELS, reader_question

LISTED = 5
FEWEST = 2
NEWS_DAYS = 14

WHY = re.compile(r"\b(?:why|matters?|important|importance|affects?|care|significan\w+|big deal|means?)\b", re.I)
SIMPLE = re.compile(r"\b(?:simple|simply|simpler|beginners?|eli5|easy|understand|explain)\b", re.I)
# A wanted length or form needs a new text.
SHAPED = re.compile(r"\b(?:one|two|three|five|\d+|bullets?|points?|takeaways?|sentences?|words?|lines?|short(?:er)?|quick(?:ly)?|translate)\b", re.I)

NEWS = re.compile(r"""
    (?:what(?:'s|\s+is|\s+are)|show\s+me|give\s+me|tell\s+me|any)?\s*
    (?:the\s+|some\s+|all\s+)*(?:most\s+)?
    (?:(?P<kind>latest|newest|recent|new|top|biggest|important|major|main|happening|going\s+on|news|headlines)\b\s*)+
    (?:tech(?:nology)?\s+)?(?:news|stories|headlines|developments|updates)?\s*
    (?:today|this\s+week|right\s+now|now)?\s*
    (?:(?:about|on|in|from|for|with)\s+(?P<topic>[\w][\w .&+-]{0,38}?))?\s*
    (?:today|this\s+week|right\s+now|now|recently)?[?.!\s]*""", re.I | re.X)
NOT_A_TOPIC = {"it", "this", "that", "them", "these", "those", "here", "there", "general", "and", "or", "which", "who", "why",
               "how", "what", "when", "me", "my", "simple", "terms", "detail", "today", "week", "month", "year"}
GENERAL_TOPICS = {"tech", "technology", "the tech world", "the world", "tech world", "synaptix", "the news", "the industry"}


def news_question(question):
    """(topic or "", most important first) for a plain request for headlines, else None."""
    match = NEWS.fullmatch(question.strip().replace("’", "'"))
    if not match:
        return None
    topic = re.sub(r"^the\s+", "", (match["topic"] or "").strip().lower())
    if set(topic.split()) & NOT_A_TOPIC or len(topic.split()) > 3:
        return None
    ranked = bool(re.search(r"\b(?:top|biggest|important|major|main)\b", question, re.I))
    return "" if topic in GENERAL_TOPICS else topic, ranked


def first_sentence(text):
    match = re.match(r".{40,260}?[.!?](?=\s|$)", " ".join((text or "").split()))
    return match[0] if match else ""


def source(number, row, text=""):
    article_id, title, publisher, url, category, published = row[:6]
    return {"number": number, "article_id": article_id, "title": title, "source": publisher, "url": url,
            "category": category or "Technology", "distance": None, "type": "database", "article_text": text,
            "published_at": published.date().isoformat() if published else None}


def headlines(cursor, topic, ranked):
    pattern = TOPIC_LABELS.get(topic) or r"\m" + re.escape(topic) + r"(?:'s|s)?\M"
    cursor.execute("""
        SELECT id, title, source, url, category, published_at, ai_summary, importance,
               (category ~* %(pattern)s OR companies::text ~* %(pattern)s) AS subject FROM articles
        WHERE is_tech = TRUE AND ai_summary IS NOT NULL
          AND published_at > (CURRENT_TIMESTAMP AT TIME ZONE 'UTC') - make_interval(days => %(days)s)
          AND (%(topic)s = '' OR title ~* %(pattern)s OR category ~* %(pattern)s OR companies::text ~* %(pattern)s)
        ORDER BY published_at DESC, id DESC LIMIT 30
    """, {"topic": topic, "pattern": pattern, "days": 2 if ranked and not topic else NEWS_DAYS})
    rows = [row for row in cursor.fetchall() if first_sentence(row[6])]
    # Stories about the topic, rather than those that only mention it, when there are enough.
    subject = [row for row in rows if row[8]]
    if topic and len(subject) >= 3:
        rows = subject
    if ranked:
        rows.sort(key=lambda row: -(row[7] or 0))
    # One publisher should not fill the list.
    chosen, publishers = [], {}
    for row in rows:
        if publishers.get(row[2], 0) < 2:
            publishers[row[2]] = publishers.get(row[2], 0) + 1
            chosen.append(row)
    return chosen[:LISTED]


def news_answer(cursor, topic, ranked):
    rows = headlines(cursor, topic, ranked)
    if len(rows) < FEWEST:
        return None
    lines = [f"- **{row[1].strip()}** ({row[5].day} {row[5]:%B}): {first_sentence(row[6])} [Article {n}]"
             for n, row in enumerate(rows, 1)]
    opening = "The most important recent stories in Synaptix:" if ranked else "The newest stories in Synaptix:"
    return "\n".join([opening, "", *lines]), [source(n, row) for n, row in enumerate(rows, 1)]


def briefing_answer(cursor, article_id, question, conversation):
    # "How so?" has no such word, and needs the conversation.
    if not question_terms(question) or not is_overview(question) or SHAPED.search(question):
        return None
    cursor.execute("""
        SELECT a.id, a.title, a.source, a.url, a.category, a.published_at,
               a.ai_summary, a.beginner_explanation, a.why_it_matters, t.content
        FROM articles a LEFT JOIN article_texts t ON t.article_id = a.id WHERE a.id = %s AND a.is_tech = TRUE
    """, (article_id,))
    row = cursor.fetchone()
    if not row:
        return None
    # Without the full article, the briefing may rest on a headline alone.
    text = (row[8] if WHY.search(question) else row[7] if SIMPLE.search(question) else row[6]) or ""
    text = text.strip()
    if not row[9] or len(text) < 120:
        return None
    # Asked again, or shown a moment ago: the reader wants something else.
    if text[:60] in (conversation or ""):
        return None
    return f"{text} [Article 1]", [source(1, row, row[9])]


def ready_answer(question, *, conversation="", article_id=None):
    """(answer, sources) from what is stored, or None when the AI should answer."""
    own = reader_question(question).strip()
    if own.startswith("Selected article excerpt") or question.startswith("Selected article excerpt"):
        return None
    news = None if article_id else news_question(own)
    if not article_id and not news:
        return None
    try:
        from article_passages import connect
        with connect() as connection, connection.cursor() as cursor:
            if article_id:
                return briefing_answer(cursor, article_id, own, conversation)
            return news_answer(cursor, *news)
    except Exception as error:
        print(f"Stored answer unavailable: {type(error).__name__}")
        return None
