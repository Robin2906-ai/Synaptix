"""Split stored articles into passages and search them by meaning and by exact words."""
import argparse
import math
import os
import re

PASSAGE_TOKENS = 200
# Repeated from the previous passage, so a fact split by a boundary stays readable.
OVERLAP_TOKENS = 40
CANDIDATES = 40
RRF_K = 60
# A passage must be this close in meaning, or contain this share of the question's words.
MAX_DISTANCE = 0.65
MIN_COVERAGE = 0.6
# Shared words alone are not enough: "tie a tie" is not about a tied vote.
MAX_WORD_DISTANCE = 0.8
RECENCY_WEIGHT = 0.25
RECENCY_DAYS = 14

STOP_WORDS = set("""
    a about after all also am an and any are as at be been being but by can could did do does doing for from
    get give had has have he her his how i if in into is it its just like made make many me more most much my
    new no not of on one or our please say says she should show so some tell than that the their them there
    these they this those to too us use used using was we were what when where which who whose why will with
    would you your explain article story news latest recent today according mention mentioned
""".split())


def connect():
    import psycopg
    from openai_config import load_project_env
    load_project_env()
    return psycopg.connect(os.getenv("DATABASE_URL", "dbname=technews"), connect_timeout=5)


def split_units(text, count, limit):
    """Paragraphs, then sentences, then token windows: nothing longer than limit, nothing dropped."""
    for line in filter(None, (line.strip() for line in text.split("\n"))):
        if count(line) <= limit:
            yield line, "\n"
            continue
        for index, sentence in enumerate(re.split(r"(?<=[.!?…。])[\"”’)]*\s+", line)):
            if count(sentence) <= limit:
                yield sentence, " " if index else "\n"
            else:
                from chunking_engine import chunk_text
                for part in chunk_text(sentence, chunk_size=limit, overlap=0):
                    yield part["content"], " "


def split_passages(text, *, count=None, limit=PASSAGE_TOKENS, overlap=OVERLAP_TOKENS):
    """Return every part of the article, in order, as passages the search model can read whole."""
    if count is None:
        from chunking_engine import get_tokenizer
        tokenizer = get_tokenizer()

        def count(value):
            return len(tokenizer.encode(value, add_special_tokens=False, truncation=False, verbose=False))
    passages, current, size, fresh = [], [], 0, False
    for unit, joint in split_units(text, count, limit):
        length = count(unit)
        if current and size + length > limit:
            passages.append((current, size))
            kept, kept_size = [], 0
            for previous in reversed(current):
                if kept_size + previous[2] > overlap or kept_size + previous[2] + length > limit:
                    break
                kept.insert(0, previous)
                kept_size += previous[2]
            current, size, fresh = kept, kept_size, False
        current.append((unit, joint, length))
        size += length
        fresh = True
    if current and fresh:
        passages.append((current, size))
    return ["".join((joint if index else "") + unit for index, (unit, joint, _) in enumerate(units))
            for units, _ in passages]


def vector_text(vector):
    values = [float(value) for value in vector]
    if len(values) != 384 or not all(map(math.isfinite, values)) or not any(values):
        raise ValueError("Invalid embedding vector.")
    return "[" + ",".join(map(str, values)) + "]"


def index_passages(*, apply=False, limit=100):
    """Index stored articles that have no passages yet. One article is saved whole or not at all."""
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise ValueError("Limit must be between 1 and 1000.")
    report = {"processed": 0, "passages": 0, "errors": 0}
    with connect() as conn:
        conn.read_only = not apply
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('article_passages') IS NOT NULL")
            if not cur.fetchone()[0]:
                print("Full articles are not searchable yet. Run db_setup.py --apply to add the tables.")
                return report
            cur.execute("""
                SELECT a.id, a.title, t.content FROM article_texts t JOIN articles a ON a.id = t.article_id
                WHERE a.is_tech = TRUE AND NOT EXISTS (SELECT 1 FROM article_passages p WHERE p.article_id = a.id)
                ORDER BY a.published_at DESC NULLS LAST, a.id DESC LIMIT %s
            """, (limit,))
            rows = cur.fetchall()
            print(f"Articles awaiting passages: {len(rows)}; apply={apply}")
            for article_id, title, content in rows:
                try:
                    passages = split_passages(content)
                    if not passages:
                        raise ValueError("No text to index.")
                    if apply:
                        from local_embeddings import get_embedding_model
                        # The title tells the search what a passage from mid-article is about.
                        vectors = get_embedding_model().encode(
                            [f"{title[:200]}\n{passage}" for passage in passages],
                            batch_size=32, normalize_embeddings=True, show_progress_bar=False)
                        cur.executemany("""
                            INSERT INTO article_passages (article_id, position, content, embedding, words)
                            VALUES (%s, %s, %s, %s::vector,
                                    setweight(to_tsvector('english', %s), 'B') || to_tsvector('english', %s))
                        """, [(article_id, position, passage, vector_text(vector), title, passage)
                              for position, (passage, vector) in enumerate(zip(passages, vectors, strict=True))])
                        conn.commit()
                    report["processed"] += 1
                    report["passages"] += len(passages)
                except Exception as error:
                    if apply:
                        conn.rollback()
                    report["errors"] += 1
                    print(f"Indexing failed for article {article_id}: {type(error).__name__}")
    return report


def question_terms(question):
    words = re.findall(r"\w+(?:[.\-]\w+)*", question.casefold().replace("’s", "").replace("'s", ""))
    return list(dict.fromkeys(word for word in words if word not in STOP_WORDS and len(word) > 1))[:24]


def unusual_terms(terms):
    """Names the search model has no single word for, such as HCoT. It cannot judge their meaning."""
    from chunking_engine import get_tokenizer
    return [term for term in terms if len(get_tokenizer().tokenize(term)) > 1]


def fuse(meaning, words):
    """Reciprocal rank fusion: a passage high in either list, or present in both, comes first."""
    scores, rows = {}, {}
    for ranking in (meaning, words):
        for rank, row in enumerate(ranking, 1):
            key = row[:2]
            rows[key] = row
            scores[key] = scores.get(key, 0) + 1 / (RRF_K + rank)
    return [(article_id, position, scores[article_id, position])
            for article_id, position in sorted(rows, key=lambda key: (-scores[key], key))]


AGE = """%s * (1 - exp(-LEAST(100, COALESCE(GREATEST(0, extract(epoch FROM
         (CURRENT_TIMESTAMP AT TIME ZONE 'UTC') - a.published_at)) / 86400.0 / %s, 100))::float8))"""


def search_passages(cursor, question, *, recent=False, article_id=None, limit=CANDIDATES):
    """Best passages first, as (article_id, position, score). Unrelated passages are left out."""
    from local_embeddings import get_embedding_model
    vector = vector_text(get_embedding_model().encode(question, normalize_embeddings=True))
    weight = RECENCY_WEIGHT if recent else 0.0
    only = "AND p.article_id = %(article)s" if article_id else ""
    age = AGE.replace("%s", "%(weight)s", 1).replace("%s", "%(days)s", 1)
    values = {"vector": vector, "weight": weight, "days": RECENCY_DAYS, "article": article_id, "limit": limit,
              "distance": 2 if article_id else MAX_DISTANCE, "word_distance": 2 if article_id else MAX_WORD_DISTANCE}
    # Every passage is compared, so the search cannot miss one the way an approximate index can.
    cursor.execute(f"""
        SELECT article_id, position FROM (
            SELECT p.article_id, p.position, p.embedding <=> %(vector)s::vector AS distance, {age} AS age
            FROM article_passages p JOIN articles a ON a.id = p.article_id
            WHERE a.is_tech = TRUE {only}
        ) near WHERE distance <= %(distance)s ORDER BY distance + age, article_id, position LIMIT %(limit)s
    """, values)
    meaning = cursor.fetchall()
    terms = question_terms(question)
    words = []
    if terms:
        # Rare words count for more, so a product name outweighs "chips" or "year".
        cursor.execute(f"""
            WITH terms AS (
                SELECT query, bool_or(term = ANY(%(unusual)s::text[])) AS unusual
                FROM unnest(%(terms)s::text[]) term, plainto_tsquery('english', term) query
                WHERE numnode(query) > 0 GROUP BY query
            ), total AS (SELECT count(*)::float8 AS n FROM article_passages
            ), weighted AS (
                SELECT query, unusual, ln(1 + total.n / (1 + (SELECT count(*) FROM article_passages p WHERE p.words @@ query))) AS idf
                FROM terms, total
            ), matched AS (
                SELECT p.article_id, p.position, sum(w.idf) AS score, sum(ts_rank(p.words, w.query)) AS density,
                       bool_or(w.unusual) AS unusual
                FROM weighted w JOIN article_passages p ON p.words @@ w.query {only}
                GROUP BY p.article_id, p.position
            )
            SELECT m.article_id, m.position
            FROM matched m JOIN articles a ON a.id = m.article_id
            JOIN article_passages p ON p.article_id = m.article_id AND p.position = m.position
            WHERE a.is_tech = TRUE 
              AND (m.unusual OR p.embedding <=> %(vector)s::vector <= %(word_distance)s)
              AND m.score >= %(coverage)s * (SELECT sum(idf) FROM weighted)
            ORDER BY m.score / (SELECT sum(idf) FROM weighted) + 0.1 * m.density - {age} DESC, m.article_id, m.position
            LIMIT %(limit)s
        """, {**values, "terms": terms, "unusual": unusual_terms(terms), "coverage": 0 if article_id else MIN_COVERAGE})
        words = cursor.fetchall()
    return fuse(meaning, words)


def join_passages(parts):
    """Join (position, content) rows in reading order, without the repeated overlap."""
    text, last = "", None
    for position, content in parts:
        if last is None:
            text = content
        elif position == last + 1:
            shared = next((size for size in range(min(len(text), len(content)), 0, -1)
                           if text.endswith(content[:size])), 0)
            text += content[shared:] if shared else "\n" + content
        else:
            text += "\n[…]\n" + content
        last = position
    return text


def read_article(cursor, article_id, question="", *, max_chars):
    """The whole article, or for a very long one its opening and best passages. Returns (text, complete)."""
    cursor.execute("SELECT content FROM article_texts WHERE article_id = %s", (article_id,))
    row = cursor.fetchone()
    if not row:
        return "", False
    if len(row[0]) <= max_chars:
        return row[0], True
    ranked = [position for _, position, _ in search_passages(cursor, question, article_id=article_id, limit=200)] if question else []
    return read_around(cursor, article_id, [0, *ranked], max_chars=max_chars), False


def read_around(cursor, article_id, positions, *, max_chars):
    """The given passages and their neighbours, best first until max_chars, then in reading order."""
    cursor.execute("SELECT position, content FROM article_passages WHERE article_id = %s", (article_id,))
    passages = dict(cursor.fetchall())
    chosen, used = set(), 0
    for position in positions:
        for near in (position, position + 1, position - 1):
            if near in passages and near not in chosen and used + len(passages[near]) <= max_chars:
                chosen.add(near)
                used += len(passages[near])
    return join_passages([(position, passages[position]) for position in sorted(chosen)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Make stored articles searchable. No AI calls.")
    parser.add_argument("--apply", action="store_true", help="Save passages. Without it, only count.")
    parser.add_argument("--limit", type=int, default=100, choices=range(1, 1001), metavar="1-1000")
    options = parser.parse_args()
    outcome = index_passages(apply=options.apply, limit=options.limit)
    print(outcome)
    raise SystemExit(1 if outcome["errors"] else 0)
