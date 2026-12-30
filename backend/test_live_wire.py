from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
import unittest
from unittest.mock import patch, MagicMock

import live_wire
import publisher_text
import news_collector


class LiveTest(unittest.TestCase):
    def test_wire_is_deduplicated_ephemeral_and_database_independent(self):
        now = datetime.now(timezone.utc)
        link = "https://openai.com/news/example"
        def item(url, date=now):
            return {"title": "Public update", "summary": "Private feed text",
                    "link": url, "published_parsed": date.utctimetuple()}
        feed = SimpleNamespace(entries=[
            item(link), item(link), item("https://example.invalid/story"),
            item(link + "/old", now - timedelta(days=7))])
        with (patch.object(live_wire, "_snapshot", ()),
              patch.object(live_wire, "_refresh_at", 0),
              patch.object(live_wire, "fetch_feed", return_value=feed) as fetch,
              patch.object(news_collector.psycopg, "connect") as db,
              patch.object(news_collector, "analyze_article") as llm):
            rows = live_wire.headlines()
            self.assertEqual(len(rows), 1)
            self.assertEqual(set(rows[0]), {"title", "url", "source", "published_at"})
            self.assertEqual(rows[0]["source"], "OpenAI")
            self.assertEqual(live_wire.headlines(), rows)
            self.assertEqual(fetch.call_count, len(live_wire.PUBLISHERS))
            db.assert_not_called()
            llm.assert_not_called()

    def test_a_busy_publisher_leaves_room_for_the_others(self):
        now = datetime.now(timezone.utc)
        entries = [{"title": f"Story {i}", "link": f"https://openai.com/news/{i}",
                    "published_parsed": (now - timedelta(hours=i)).utctimetuple()} for i in range(20)]
        with patch.object(live_wire, "fetch_feed", return_value=SimpleNamespace(entries=entries[::-1])):
            rows = live_wire._read("OpenAI")
        self.assertEqual([row["title"] for row in rows], [f"Story {i}" for i in range(live_wire.PER_PUBLISHER)])

    def test_robots_and_publisher_guards(self):
        with patch.object(publisher_text, "_fetch", return_value="User-agent: *\nDisallow: /") as request:
            self.assertEqual(publisher_text.publisher_context("https://unknown.invalid/x", {}), ("", None))
            request.assert_not_called()
            self.assertEqual(publisher_text.publisher_context("https://openai.com/news/", {}), ("", None))
            request.assert_called_once()

    def test_article_paragraphs_exclude_navigation_and_scripts(self):
        phrase = "A sufficiently long paragraph about the technology in a publisher article."
        html = f"<main><nav><p>{'ignore '*14}</p></nav><article><p>{phrase}<script>ignore</script></p></article></main>"
        with patch.object(publisher_text, "_fetch", side_effect=["User-agent: *\nAllow: /", html]):
            self.assertEqual(publisher_text.publisher_context("https://openai.com/news/", {})[0], phrase)

    def test_briefing_origin_and_full_text_are_saved_together(self):
        page = " ".join(f"page{i}" for i in range(9000))
        feed_body = " ".join(f"feed{i}" for i in range(200))
        for body, expected, method in [(page, page, "page"), ("", feed_body, "feed")]:
            conn = MagicMock()
            cursor = conn.cursor.return_value
            cursor.fetchone.side_effect = [(True, True), None]
            cursor.rowcount = 1
            feed = SimpleNamespace(entries=[{"title":"Test","link":"https://openai.com/news/x","summary":feed_body}])
            analysis = dict(is_tech=True, category="AI", importance=5, companies=[], technologies=[],
                            summary="Short answer", beginner_explanation="Context", why_it_matters="Impact")
            with (patch.object(news_collector.psycopg, "connect", return_value=conn),
                  patch.object(news_collector, "fetch_feed", return_value=feed),
                  patch.dict(news_collector.sources, {"OpenAI":"https://openai.com/news/rss.xml"}, clear=True),
                  patch.object(news_collector, "publisher_context", return_value=(body,None)),
                  patch.object(news_collector, "analyze_article", return_value=analysis) as analyze):
                news_collector.collect_news(max_ai_calls=1)
            analyze.assert_called_once_with("Test", expected[:news_collector.MAX_ANALYSIS_CHARS])
            sql, params = cursor.execute.call_args.args
            self.assertIn("article_origins", sql)
            self.assertIn("article_texts", sql)
            self.assertIn("Short answer", params)
            # The whole article is stored, not only the part that was analyzed.
            self.assertEqual(params[-3:], (expected, len(expected.split()), method))

    def test_policy_timeout_skips_same_origin_for_rest_of_cycle(self):
        cache = {}
        with patch.object(publisher_text, "_fetch", side_effect=TimeoutError) as fetch:
            for path in ["one", "two"]:
                self.assertEqual(publisher_text.publisher_context("https://openai.com/" + path, cache), ("", None))
            fetch.assert_called_once()
            self.assertFalse(publisher_text._allows("https://openai.com/three", {}))
            self.assertEqual(fetch.call_count, 2)

    def test_repeated_layouts_and_templates_do_not_consume_context(self):
        sentence = "The same story appears in desktop and mobile layouts."
        parser = publisher_text.Paragraphs()
        parser.feed(f"<article><template><p>{'ignore '*12}</p></template>"
                    f"<p>{sentence}</p><p>  {sentence}  </p></article>")
        self.assertEqual(parser.parts, [sentence])

    def test_headline_path_skips_html_image_parsing(self):
        entry = {"title": "Headline", "link": "https://openai.com/news/", "summary": "<img>"}
        with patch.object(news_collector, "image_from_entry") as images:
            item = news_collector.headline_values(entry, "OpenAI")
            images.assert_not_called()
            self.assertEqual(set(item), {"title", "url", "source", "published_at"})

    def test_newest_fragment_wins_when_another_publisher_fails(self):
        now = datetime.now(timezone.utc)
        link = "https://openai.com/news/launch"
        def fetch(url):
            if url != live_wire.sources["OpenAI"]:
                raise TimeoutError
            return SimpleNamespace(entries=[
                None,
                {"title":"Fresh", "link":link + "#overview", "published_parsed":now.utctimetuple()},
                {"title":"Earlier", "link":link, "published_parsed":(now-timedelta(hours=1)).utctimetuple()}])
        with (patch.object(live_wire, "_snapshot", ()), patch.object(live_wire, "_refresh_at", 0),
              patch.object(live_wire, "fetch_feed", side_effect=fetch)):
            rows = live_wire.headlines()
            self.assertEqual([(r["title"], r["url"]) for r in rows], [("Fresh", link)])
