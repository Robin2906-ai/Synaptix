import gzip
import io
import json
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from urllib.request import Request

import article_images
import live_wire
import news_collector
import publisher_text
from story_checks import StoryIndex, clean_url, is_promotion
from test_news_collector import VALID_ANALYSIS, story


def collect(feeds, *, pages=None, analysis=VALID_ANALYSIS, known=(), **options):
    """Run the collector on fixed feeds. Returns its report and the analyzer calls."""
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.fetchone.return_value = None
    cursor.fetchall.return_value = list(known)
    cursor.rowcount = 1
    sources = {name: name for name in feeds}
    with (patch("news_collector.psycopg.connect", return_value=conn),
          patch("news_collector.fetch_feed", side_effect=lambda name: SimpleNamespace(entries=feeds[name])),
          patch.dict("news_collector.sources", sources, clear=True),
          patch("news_collector.publisher_context", side_effect=pages or (lambda url, _: ("", None))) as page,
          patch("news_collector.analyze_article", return_value=analysis) as analyze):
        report = news_collector.collect_news(**options)
    return report, analyze, page, cursor


class CopyTests(unittest.TestCase):
    def test_tracking_tags_do_not_make_a_new_story(self):
        self.assertEqual(clean_url("https://a.example/x?utm_source=rss&id=4#top"), "https://a.example/x?id=4")
        self.assertEqual(clean_url("https://a.example/x?q=a%20b&flag"), "https://a.example/x?q=a%20b&flag")

    def test_same_title_or_text_elsewhere_is_a_copy(self):
        index = StoryIndex([("Google AI", "How Gemini 4 is helping scientists", story("a"))])
        self.assertTrue(index.is_copy("Google DeepMind", "How Gemini 4 is helping scientists", story("b")))
        self.assertTrue(index.is_copy("Other", "A different headline entirely here", "Intro. " + story("a")))
        self.assertFalse(index.is_copy("Other", "A different headline entirely here", story("b")))

    def test_similar_titles_with_other_numbers_are_kept(self):
        index = StoryIndex([("A", "Samsung Galaxy phone review battery camera screen 26", story("a"))])
        self.assertFalse(index.is_copy("B", "Samsung Galaxy phone review battery camera screen 27", story("b")))

    def test_repeated_page_text_and_columns_within_one_publisher_are_kept(self):
        index = StoryIndex([("A", "Chip industry week in review", story("shared"))])
        self.assertFalse(index.is_copy("A", "Chip industry week in review", story("shared") + " " + story("new")))

    def test_promotions(self):
        for title in ("The best Prime Day deals", "SSD is $100 off", "Save $300 on a laptop", "TechCrunch promo codes"):
            self.assertTrue(is_promotion(title), title)
        for title in ("Oracle-Tencent AI chip deal collapses", "Nvidia's best quarter follows a big deal",
                      "Battery drains 40% faster", "Startup saves $3 million"):
            self.assertFalse(is_promotion(title), title)


class CollectionTests(unittest.TestCase):
    def entry(self, name, link, title=None, summary=None):
        return {"title": title or f"Fixture {name}", "link": link, "summary": summary if summary is not None else story(name)}

    def test_copies_cost_no_analysis_in_a_cycle_or_after_it(self):
        feeds = {"A": [self.entry("a", "https://a.invalid/1")],
                 "B": [self.entry("a", "https://b.invalid/1", "Another headline"), self.entry("old", "https://b.invalid/2")]}
        report, analyze, _, _ = collect(feeds, known=[("C", "Stored", story("old"))])
        self.assertEqual((report["new_articles"], report["duplicates"]), (1, 2))
        analyze.assert_called_once()

    def test_headline_only_stories_are_not_summarized(self):
        report, analyze, _, _ = collect({"A": [self.entry("a", "https://a.invalid/1", summary="A short teaser.")]})
        self.assertEqual(report["thin_articles"], 1)
        analyze.assert_not_called()

    def test_minor_posts_and_promotions_are_not_stored(self):
        feeds = {"A": [self.entry("a", "https://a.invalid/1"), self.entry("b", "https://a.invalid/2", "Laptop is $90 off")]}
        report, _, _, _ = collect(feeds, analysis={**VALID_ANALYSIS, "importance": 2})
        self.assertEqual((report["new_articles"], report["low_value"], report["promotions"]), (0, 1, 1))

    def test_feed_only_publishers_are_not_scraped(self):
        report, _, page, _ = collect({"IEEE Spectrum": [self.entry("a", "https://spectrum.ieee.org/x")]})
        self.assertEqual(report["new_articles"], 1)
        page.assert_not_called()

    def test_whole_page_is_preferred_to_a_teaser(self):
        page = story("page") + " " + story("more")
        report, analyze, _, _ = collect({"OpenAI": [self.entry("a", "https://openai.com/x")]}, pages=lambda *_: (page, None))
        self.assertEqual(report["new_articles"], 1)
        self.assertEqual(analyze.call_args.args[1], page)

    def test_publishers_with_few_stories_go_first(self):
        feeds = {name: [self.entry(name, f"https://{host}/x", )] for name, host in
                 (("Busy", "a.example"), ("Quiet", "b.example"), ("New", "c.example"))}
        known = [("Busy", f"Old {i}", "") for i in range(5)] + [("Quiet", "Older", "")]
        _, analyze, _, cursor = collect(feeds, known=known, max_ai_calls=2)
        self.assertEqual([call.args[0] for call in analyze.call_args_list], ["Fixture New", "Fixture Quiet"])

    def test_larger_runs_may_read_more_pages(self):
        feeds = {"OpenAI": [self.entry(str(i), f"https://openai.com/{i}", summary="") for i in range(6)]}
        with patch.object(news_collector, "MAX_PAGE_LOOKUPS", 1):
            _, _, page, _ = collect(feeds, max_ai_calls=2)
        self.assertEqual(page.call_count, 4)

    def test_page_limit_defers_instead_of_storing_a_teaser(self):
        feeds = {"OpenAI": [self.entry(str(i), f"https://openai.com/{i}") for i in range(3)]}
        with patch.object(news_collector, "MAX_PAGE_LOOKUPS", 1):
            report, _, page, _ = collect(feeds)
        self.assertEqual((page.call_count, report["budget_skipped"]), (1, 2))


class PublisherPageTests(unittest.TestCase):
    def test_long_articles_are_complete_and_keep_lists(self):
        body = "".join(f"<p>Paragraph {i} reports what the engineers measured in test number {i}.</p>" for i in range(400))
        html = f"<html><body><nav><p>Menu text</p></nav><article><h2>Results</h2>{body}<ul><li>First finding</li></ul></article></body></html>"
        text = publisher_text.article_text(html)
        for part in ("Results", "test number 0.", "test number 399.", "First finding"):
            self.assertIn(part, text)
        self.assertNotIn("Menu text", text)

    def test_unrequested_compression_is_opened_within_the_limit(self):
        self.assertEqual(publisher_text.read_body(io.BytesIO(gzip.compress(b"<rss>")), 1000), b"<rss>")
        self.assertEqual(publisher_text.read_body(io.BytesIO(b"<rss>"), 1000), b"<rss>")
        self.assertEqual(len(publisher_text.read_body(io.BytesIO(gzip.compress(b"a" * 10**6)), 5000)), 5000)

    def test_redirects_stay_with_the_publisher_and_its_rules(self):
        handler = publisher_text.SamePublisher({})
        request = Request("https://openai.com/index/a")
        with patch.object(publisher_text, "_allows", return_value=True):
            self.assertEqual(handler.redirect_request(request, None, 308, "", {}, "https://openai.com/index/a/").full_url,
                             "https://openai.com/index/a/")
            for target in ("https://evil.invalid/", "http://openai.com/index/a/", "https://techcrunch.com/a", "http://127.0.0.1/"):
                self.assertIsNone(handler.redirect_request(request, None, 302, "", {}, target))
        with patch.object(publisher_text, "_allows", return_value=False):
            self.assertIsNone(handler.redirect_request(request, None, 308, "", {}, "https://openai.com/private/"))

    def test_the_website_accepts_every_publisher_and_picture_host(self):
        root = Path(__file__).resolve().parent.parent
        images = (root / "components/ArticleImage.tsx").read_text()
        listed = json.loads(re.search(r"const MEDIA_HOSTS = new Set\((\[.*?\])\)", images, re.S)[1])
        self.assertEqual(set(listed), {host for hosts in article_images.MEDIA_HOSTS.values() for host in hosts})
        api = (root / "lib/api.ts").read_text()
        for name in live_wire.PUBLISHERS:
            found = re.search(rf'^    {re.escape(json.dumps(name))}: (\[.*?\]),$', api, re.M)
            self.assertIsNotNone(found, name)
            self.assertEqual(set(json.loads(found[1])), set(article_images.PUBLISHERS[name]), name)

    def test_every_source_has_a_known_secure_publisher(self):
        for name, url in news_collector.sources.items():
            self.assertTrue(url.startswith("https://"), name)
            if name not in ("Hacker News", "Microsoft Research", "Microsoft Security", "Google"):
                self.assertIn(name, article_images.PUBLISHERS)
                self.assertIn(name, article_images.MEDIA_HOSTS)
                self.assertIn(name, live_wire.PUBLISHERS)


if __name__ == "__main__":
    unittest.main()
