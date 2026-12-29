"""Integration check for an explicitly disposable CI database only."""
import os
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from db_setup import setup_database
import psycopg


def main():
    if os.getenv("SYNAPTIX_TEST_DATABASE") != "1":
        raise RuntimeError("Requires an explicitly disposable test database.")
    url = os.environ["DATABASE_URL"]
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        cur.execute("SELECT current_database()")
        assert cur.fetchone()[0] == "synaptix_test", "Refusing to mutate a non-CI database"
    assert setup_database(apply=True)["ready"]
    # Preserve a synthetic row through a second bootstrap.
    with psycopg.connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO articles (title,url,is_tech) VALUES (%s,%s,TRUE) RETURNING id",
                        ("CI-only article", "https://example.invalid/synaptix-ci"))
            article_id = cur.fetchone()[0]
            cur.execute("""
                INSERT INTO article_embeddings (article_id,content,embedding)
                VALUES (%s,'synthetic test',%s::vector)
            """, (article_id, "[" + ",".join(["1"] + ["0"] * 383) + "]"))
            cur.execute("""
                INSERT INTO article_chunks_v2 (article_id,chunk_index,content,token_count,embedding)
                VALUES (%s,0,'synthetic test',2,%s::vector)
            """, (article_id, "[" + ",".join(["1"] + ["0"] * 383) + "]"))
    assert setup_database(apply=True)["ready"]
    assert setup_database(check=True)["ready"]
    with psycopg.connect(url) as conn:
        conn.read_only = True
        with conn.cursor() as cur:
            cur.execute("""
                SELECT a.title, vector_dims(c.embedding) FROM articles a
                JOIN article_chunks_v2 c ON a.id=c.article_id WHERE a.id=%s
            """, (article_id,))
            assert cur.fetchone() == ("CI-only article", 384)
    # Exercise the actual legacy retrieval SQL against the configured database
    # while mocking only local model encoding (no model download).
    from unittest.mock import patch, MagicMock
    import rag_engine
    model = MagicMock()
    model.encode.return_value = [1.0] + [0.0] * 383
    with patch.object(rag_engine, "get_embedding_model", return_value=model):
        assert rag_engine.retrieve_articles("synthetic", limit=1)[0][0] == article_id
        # Unrelated stories are dropped, and age only matters when news is asked for.
        with psycopg.connect(url) as conn, conn.cursor() as cur:
            fixtures = {}
            for name, closeness, age in (("old", 0.95, 90), ("fresh", 0.85, 1), ("unrelated", 0.05, 0)):
                cur.execute("""INSERT INTO articles (title,url,is_tech,published_at) VALUES
                    (%s,%s,TRUE,(CURRENT_TIMESTAMP AT TIME ZONE 'UTC') - make_interval(days => %s)) RETURNING id""",
                    (name, "https://example.invalid/rank-" + name, age))
                fixtures[name] = cur.fetchone()[0]
                vector = [0.0, closeness, (1 - closeness ** 2) ** 0.5] + [0.0] * 381
                cur.execute("INSERT INTO article_embeddings (article_id,content,embedding) VALUES (%s,'x',%s::vector)",
                            (fixtures[name], str(vector)))
        model.encode.return_value = [0.0, 1.0] + [0.0] * 382
        ranked = lambda **kw: [row[0] for row in rag_engine.retrieve_articles("synthetic", limit=5, **kw)]
        assert ranked() == [fixtures["old"], fixtures["fresh"]]
        assert ranked(recent=True) == [fixtures["fresh"], fixtures["old"]]
        # A recent story filed under the named company is included for news
        # questions only, after closer stories, and only if every label matches.
        with psycopg.connect(url) as conn, conn.cursor() as cur:
            cur.execute("UPDATE articles SET category='Cybersecurity', companies=ARRAY['Googol'] WHERE id=%s", (fixtures["unrelated"],))
        company = r"\mgoogol" + r"s?\M"
        assert ranked(recent=True, labels=[company])[0] == fixtures["fresh"]
        assert fixtures["unrelated"] in ranked(recent=True, labels=[company, "cybersecurity"])
        assert fixtures["unrelated"] not in ranked(recent=True, labels=[company, "robot"])
        assert ranked(labels=[company]) == [fixtures["old"], fixtures["fresh"]]
        assert rag_engine.latest_articles(1)[0][0] == fixtures["unrelated"]
        assert set(rag_engine.article_dates(fixtures.values())) == set(fixtures.values())
        with psycopg.connect(url) as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM articles WHERE id = ANY(%s)", (list(fixtures.values()),))
    print("Disposable database: relevance cutoff and recency ranking verified.")
    print("Disposable database: legacy RAG respects DATABASE_URL and retrieves a stored vector.")
    from fastapi.testclient import TestClient
    from api import app
    with TestClient(app) as client:
        response = client.post("/articles/search", json={"query":"CI-only article"})
        assert response.status_code == 200 and response.json()["articles"][0]["id"] == article_id
        response = client.post("/articles/search", json={"ids":[article_id]})
        assert response.status_code == 200 and response.json()["articles"][0]["id"] == article_id
    print("Disposable database: read-only search and old bookmark lookup verified.")
    print("Disposable database: additive bootstrap, vector dimensions and row preservation verified.")
    # Opt-in durable quotas: independent instances use the same test database.
    from chat_guard import ChatPolicy, GuardError, invitation_digest
    from durable_chat_guard import PostgresChatGate
    from refresh_budget import reserve_calls
    connect = lambda: psycopg.connect(url)
    first, second = "ci-invite-a-" + "0" * 30, "ci-invite-b-" + "1" * 30
    policy = ChatPolicy(invitation_hashes=(invitation_digest(first), invitation_digest(second)),
                        per_minute=3, per_day=3, concurrent=2, invite_per_minute=2,
                        invite_per_day=2, invite_concurrent=1)
    g1, g2 = PostgresChatGate(policy, connect=connect), PostgresChatGate(policy, connect=connect)
    assert g1.ready()
    a = g1.acquire("Bearer " + first)
    try:
        g2.acquire("Bearer " + first)
    except GuardError as error:
        assert error.status == 429
    else:
        raise AssertionError("Per-invite concurrent quota bypassed")
    b = g2.acquire("Bearer " + second)
    a.release()
    b.release()
    g2.acquire("Bearer " + first).release()
    try:
        g1.acquire("Bearer " + second)
    except GuardError as error:
        assert error.status == 429
    else:
        raise AssertionError("Global quota did not survive a second gate")
    assert reserve_calls(3, 5, connect=connect) == 3
    assert reserve_calls(3, 5, connect=connect) == 2
    assert reserve_calls(3, 5, connect=connect) == 0
    print("Disposable database: cross-instance invitation quotas and restart-safe refresh reservation verified.")
    from refresh_status import mark_started, mark_finished
    from refresh_news import worker_lock
    with worker_lock():
        mark_started(factory=connect)
        mark_finished("ok", factory=connect)
        with TestClient(app) as client:
            response = client.get("/health/news")
            assert response.status_code == 200 and response.json()["worker_status"] == "ok"
            assert response.json()["last_successful_cycle_at"] is not None
    with TestClient(app) as client:
        response = client.get("/health/news")
        assert response.status_code == 200 and response.json()["worker_status"] == "not_started"
        assert response.json()["last_cycle_status"] == "ok"
    print("Disposable database: aggregate news-worker status verified.")
    # Full ingestion path against real pgvector with deterministic external fixtures.
    # The first synthetic article is already indexed; only the new one should be added.
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace
    from refresh_news import run_cycle
    now = datetime.now(timezone.utc)
    def fixture(name, age_hours):
        return {"title":name, "link":"https://example.invalid/ci-"+name.split()[-1],
                # Long enough to count as an article, and different for each story.
                "summary":" ".join(f"{name.split()[-1]}{i} circuit." for i in range(160)),
                "published_parsed":(now-timedelta(hours=age_hours)).utctimetuple()}
    feed = SimpleNamespace(entries=[fixture("CI refresh fresh",1),fixture("CI refresh nontech",1),
                                   fixture("CI refresh invalid",1),fixture("CI refresh old",200)])
    valid = {"is_tech":True,"category":"Semiconductors","companies":[],"technologies":["GPU"],
            "importance":7,"summary":"Synthetic fixture","beginner_explanation":"Synthetic explanation",
            "why_it_matters":"Synthetic impact"}
    model = MagicMock()
    model.encode.side_effect = lambda value, **kw: [[1.0]+[0.0]*383 for _ in value] if isinstance(value,list) else [1.0]+[0.0]*383
    # Passage boundaries need only a word count here, not the downloaded tokenizer.
    tokenizer = MagicMock()
    tokenizer.encode.side_effect = lambda value, **kw: value.split()
    tokenizer.tokenize.side_effect = lambda value: [value]
    with (patch("chunking_engine.get_tokenizer",return_value=tokenizer),
          patch.dict("news_collector.sources", {"Fixture":"https://example.invalid/rss"}, clear=True),
          patch("news_collector.fetch_feed",return_value=feed),
          patch("news_collector.analyze_article",side_effect=[valid,{"is_tech":False},{"is_tech":"bad"}]) as analyze,
          patch("generate_embeddings.get_embedding_model",return_value=model),
          patch("local_embeddings.get_embedding_model",return_value=model),
          patch("chunking_engine.chunk_text",return_value=[{"content":"Synthetic passage","chunk_index":0,"token_count":2}])):
        with worker_lock():
            options = {"feed_limit":10,"max_ai_calls":3,"max_age_hours":72,"cache_rejections":True,
                       "reserve_analysis":lambda:reserve_calls(1,8,connect=connect)==1}
            first_report=run_cycle(**options)
            second_report=run_cycle(**options)
        assert analyze.call_count == 3
    assert first_report["collection"]["new_articles"] == 1
    assert first_report["collection"]["ai_errors"] == 1
    assert first_report["collection"]["old_articles"] == 1
    assert first_report["legacy_index"]["processed"] == 1
    assert first_report["v2_index"]["chunks"] == 1
    assert first_report["passage_index"] == {"processed":1,"passages":2,"errors":0}
    assert second_report["passage_index"]["processed"] == 0
    assert second_report["collection"]["ai_calls"] == 0
    assert second_report["collection"]["cached_rejections"] == 1
    assert second_report["collection"]["budget_skipped"] == 1
    assert second_report["legacy_index"]["processed"] == 0
    assert second_report["v2_index"]["chunks"] == 0
    with connect() as conn, conn.cursor() as cur:
        cur.execute("""SELECT a.title,vector_dims(e.embedding),vector_dims(c.embedding) FROM articles a
            JOIN article_embeddings e ON e.article_id=a.id JOIN article_chunks_v2 c ON c.article_id=a.id
            WHERE a.url='https://example.invalid/ci-fresh'""")
        assert cur.fetchall() == [("CI refresh fresh",384,384)]
        # The whole article is stored and searchable, including its last words.
        cur.execute("""SELECT t.article_id, t.word_count, t.origin, t.content LIKE '%%fresh159 circuit.'
            FROM article_texts t JOIN articles a ON a.id=t.article_id WHERE a.url=%s""",
            ("https://example.invalid/ci-fresh",))
        stored = cur.fetchone()
        assert stored[1:] == (320,"feed",True)
        from article_passages import read_article, search_passages
        far = MagicMock()
        far.encode.return_value = [0.6,0.8]+[0.0]*382
        with patch("local_embeddings.get_embedding_model",return_value=far), patch("chunking_engine.get_tokenizer",return_value=tokenizer):
            assert [row[:2] for row in search_passages(cur,"fresh159 circuit")][0] == (stored[0],1)
            assert {row[0] for row in search_passages(cur,"fresh159",recent=True)} == {stored[0]}
            far.encode.return_value = [0.0,1.0]+[0.0]*382
            assert search_passages(cur,"chocolate cake") == []
            assert search_passages(cur,"circuit") == []
        assert read_article(cur,stored[0],max_chars=60000)[1] is True
    print("Disposable database: full article text, passages, both search methods and off-topic rejection verified.")
    with TestClient(app) as client:
        response=client.get("/articles?limit=1")
        assert response.status_code==200 and response.json()["articles"][0]["title"]=="CI refresh fresh"
        assert response.json()["articles"][0]["analysis_basis"]=="feed"
        assert response.json()["articles"][0]["published_at"].endswith("Z")
        assert client.get("/health/news").json()["indexed_last_24h"] >= 1
    print("Disposable database: real ingestion, durable budgets, deduplication, both indexes and newest-first API verified using synthetic providers.")
    # Exercise anonymous public cookies with the real persistent quota tables.
    # This database is explicitly disposable and verified by name above.
    from fastapi import FastAPI
    import api
    with connect() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM synaptix_chat_leases")
    public = PostgresChatGate(ChatPolicy(public_session_key="ab"*32,per_minute=8,per_day=5,
        invite_per_minute=3,invite_per_day=2,invite_concurrent=1,free_passes_per_day=1),connect=connect)
    mounted=FastAPI();mounted.mount("/api",app)
    with patch.object(api,"get_chat_gate",return_value=public),patch.object(api,"answer_question",return_value=("synthetic",[])) as generate:
        with TestClient(mounted,base_url="https://synaptix.example.invalid") as client:
            first=client.post("/api/chat",json={"question":"synthetic first"})
            assert first.status_code==200 and "HttpOnly" in first.headers["set-cookie"]
            assert client.post("/api/chat",json={"question":"synthetic second"}).status_code==200
            assert client.post("/api/chat",json={"question":"synthetic denied"}).status_code==429
        with TestClient(mounted,base_url="https://synaptix.example.invalid") as fresh:
            assert fresh.post("/api/chat",json={"question":"new pass denied"}).status_code==429
        assert generate.call_count==2
    with connect() as conn,conn.cursor() as cur:
        cur.execute("SELECT COUNT(*),COUNT(DISTINCT invite_digest),COUNT(active_until) FROM synaptix_chat_leases")
        assert cur.fetchone()==(2,1,0)
    print("Disposable PostgreSQL: anonymous cookie reuse, free-session limits, pass cap and zero denied model calls verified.")
    from uuid import uuid4
    from durable_chat_guard import purge_expired
    with connect() as conn, conn.cursor() as cur:
        cur.execute("INSERT INTO synaptix_chat_leases (lease_id, created_at) VALUES (%s, CURRENT_TIMESTAMP - INTERVAL '25 hours')", (uuid4(),))
    assert purge_expired(connect) == 1
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM synaptix_chat_leases")
        assert cur.fetchone() == (2,)
    print("Disposable PostgreSQL: expired metadata pruned without removing active-window leases.")





if __name__ == "__main__":
    main()
