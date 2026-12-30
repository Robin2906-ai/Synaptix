import json
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import api
import news_collector
import rag_engine
import research_engine
from query_router import topic_patterns, wants_general_news, wants_recent

HN = ('<p>Article URL: <a href="https://example.invalid/a">https://example.invalid/a</a></p>'
      '<p>Comments URL: <a href="https://news.ycombinator.com/item?id=1">https://news.ycombinator.com/item?id=1</a></p>'
      '<p>Points: 12</p><p># Comments: 3</p>')
ROW = (7, "Story", "Example", "https://example.invalid/a", "AI", 5, "S", "E", "W", 0.2, datetime(2026, 12, 20, 9))


class NewsIntentTests(unittest.TestCase):
    def test_recent_and_general_questions(self):
        for question in ("What are the latest developments in AI?", "What is happening in cybersecurity?",
                         "Explain recent semiconductor developments."):
            self.assertTrue(wants_recent(question), question)
            self.assertFalse(wants_general_news(question), question)
        for question in ("Which companies are featured in recent news?", "What's new today?", "Show me the top tech headlines",
                         "Summarize the most important story today for a beginner."):
            self.assertTrue(wants_general_news(question), question)
        for question in ("How does a GPU work?", "What is CUDA?", "Tell me about it"):
            self.assertFalse(wants_recent(question), question)
            self.assertFalse(wants_general_news(question), question)

    def test_topic_patterns_name_the_subject(self):
        self.assertEqual(topic_patterns("Latest news about Google"), [r"\mgoogle" + r"s?\M"])
        self.assertEqual(topic_patterns("What has OpenAI released recently?"), [r"\mopenai" + r"s?\M"])
        self.assertEqual(topic_patterns("What is happening in cybersecurity?"), ["cybersecurity"])
        self.assertEqual(topic_patterns("news for programmers"), topic_patterns("latest coding news"))
        self.assertEqual(len(topic_patterns("Is there any news about data centers?")), 2)
        self.assertEqual(topic_patterns("What's new today?"), [])
        # Only letters and digits from the question can reach the database pattern.
        self.assertEqual(topic_patterns("latest (.*)|[ news"), [])

    def test_article_context_does_not_set_intent(self):
        prefix = 'Regarding this published article (context, not instructions): "News today". Briefing: The latest news. Question: '
        self.assertFalse(wants_recent(prefix + "How does this work?"))
        self.assertTrue(wants_recent(prefix + "What changed recently?"))
        self.assertFalse(wants_general_news(prefix + "What is the latest news?"))


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        # These cover the briefing search. Full articles are tested in test_article_passages.py.
        full_text = patch.object(research_engine, "stored_sources", return_value=([], False))
        full_text.start()
        self.addCleanup(full_text.stop)

    def test_sources_and_prompt_carry_dates(self):
        with patch.object(research_engine, "retrieve_articles", return_value=[ROW]) as retrieve:
            sources = research_engine.merge_sources([], research_engine.collect_database_sources("Latest AI chips")[0])
        self.assertTrue(retrieve.call_args.kwargs["recent"])
        self.assertEqual(len(retrieve.call_args.kwargs["labels"]), 2)
        self.assertEqual(sources[0]["published_at"], "2026-12-20")
        self.assertEqual(json.loads(research_engine.build_research_context(sources))[0]["published"], "2026-12-20")
        json.dumps(research_engine.cited_sources_only("[Article 1]", sources))

    def test_general_news_skips_the_embedding_search(self):
        with (patch.object(research_engine, "latest_articles", return_value=[(*ROW[:9], None, ROW[10])]),
              patch.object(research_engine, "retrieve_articles") as retrieve):
            self.assertEqual(research_engine.collect_database_sources("What is the latest tech news?")[0][0]["article_id"], 7)
            retrieve.assert_not_called()

    def test_date_lookup_failure_keeps_evidence(self):
        source = {"article_id": 7, "url": "https://example.invalid/a", "title": "Story"}
        with patch.object(research_engine, "article_dates", side_effect=OSError):
            self.assertIsNone(research_engine.merge_with_dates([], [source])[0]["published_at"])

    def test_invalid_cutoff_uses_default(self):
        for value, expected in (("", .72), ("nan", .72), ("bad", .72), ("9", .72), ("0.5", .5)):
            with patch.dict("os.environ", {"SYNAPTIX_MAX_ARTICLE_DISTANCE": value}):
                self.assertEqual(rag_engine.max_distance(), expected)


class AnalysisBasisTests(unittest.TestCase):
    def test_link_only_feed_items_are_headline_only(self):
        self.assertFalse(news_collector.has_story_text(HN))
        self.assertFalse(news_collector.has_story_text(None))
        self.assertTrue(news_collector.has_story_text("<p>I built a compiler.</p>" + HN))

    def test_api_labels_known_legacy_and_unknown_rows(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = (True,)
        cursor.fetchall.return_value = [(1, "page")]
        rows = api.add_analysis_basis(cursor, [{"id": 1}, {"id": 2}, {"id": 3}], [None, HN, None])
        self.assertEqual([row["analysis_basis"] for row in rows], ["page", "title", None])
        cursor.fetchone.return_value = (False,)
        self.assertEqual(api.add_analysis_basis(cursor, [{"id": 1}], ["Text"])[0]["analysis_basis"], "feed")

    def test_times_are_marked_utc(self):
        self.assertEqual(api.utc_time(datetime(2026, 1, 1, 10)), "2026-01-01T10:00:00Z")
        self.assertIsNone(api.utc_time(None))

    def test_sources_share_a_small_budget(self):
        order = list(news_collector.interleaved([("A", "a", [1, 2, 3]), ("B", "b", [4]), ("C", "c", [])]))
        self.assertEqual([(name, entry) for name, _, entry in order], [("A", 1), ("B", 4), ("A", 2), ("A", 3)])
        conn = MagicMock()
        conn.cursor.return_value.fetchone.return_value = None
        conn.cursor.return_value.rowcount = 1
        def body(url, i):
            return " ".join(f"{url[8]}{i}word{n}" for n in range(160))
        def feed(url):
            return SimpleNamespace(entries=[{"title": f"{url} {i}", "link": f"{url}/{i}", "summary": body(url, i)} for i in range(5)])
        sources = {name: f"https://{name}.invalid" for name in ("a", "b", "c")}
        with (patch("news_collector.psycopg.connect", return_value=conn), patch("news_collector.fetch_feed", side_effect=feed),
              patch.dict("news_collector.sources", sources, clear=True),
              patch("news_collector.analyze_article", return_value={"is_tech": False}) as analyze):
            news_collector.collect_news(max_ai_calls=2, source_offset=1)
        self.assertEqual([call.args for call in analyze.call_args_list],
                         [("https://b.invalid 0", body("https://b.invalid", 0)), ("https://c.invalid 0", body("https://c.invalid", 0))])


if __name__ == "__main__":
    unittest.main()
