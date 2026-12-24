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
    assert setup_database(apply=True)["ready"]
    url = os.environ["DATABASE_URL"]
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



if __name__ == "__main__":
    main()
