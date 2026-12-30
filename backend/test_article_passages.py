import json
import re
import unittest
from datetime import datetime
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

import api
import article_passages as passages
import research_engine


def words(text):
    return len(text.split())


class SplitTests(unittest.TestCase):
    def split(self, text, **options):
        return passages.split_passages(text, count=words, **{"limit": 30, "overlap": 6, **options})

    def test_every_word_is_kept_in_order(self):
        text = "\n".join(" ".join(f"p{p}s{s}w{w}" for w in range(7)) + "." for p in range(9) for s in range(5))
        parts = self.split(text)
        self.assertGreater(len(parts), 5)
        self.assertTrue(all(words(part) <= 30 for part in parts))
        seen = list(dict.fromkeys(word for part in parts for word in part.split()))
        self.assertEqual(seen, text.split())

    def test_long_paragraphs_break_between_sentences(self):
        parts = self.split(" ".join(f"Sentence {i} has exactly six words." for i in range(20)))
        self.assertTrue(all(part.startswith("Sentence") and part.endswith("words.") for part in parts))

    def test_neighbours_overlap_and_join_back_without_repeats(self):
        text = " ".join(f"Item{i} is here now." for i in range(40))
        parts = self.split(text)
        self.assertIn(parts[1].split(".")[0], parts[0])
        self.assertEqual(re.sub(r"\s+", " ", passages.join_passages(list(enumerate(parts)))), text)
        self.assertIn("[…]", passages.join_passages([(0, parts[0]), (3, parts[3])]))

    def test_empty_text(self):
        self.assertEqual(self.split(" \n "), [])


class RankingTests(unittest.TestCase):
    def test_found_by_both_methods_comes_first(self):
        ranked = passages.fuse([(1, 0), (2, 0)], [(3, 0), (2, 0)])
        self.assertEqual(ranked[0][:2], (2, 0))
        self.assertEqual({row[0] for row in ranked}, {1, 2, 3})

    def test_question_terms_keep_names_and_versions(self):
        self.assertEqual(passages.question_terms("What does the article say about GPT-6.2 and NVIDIA's CUDA?"),
                         ["gpt-6.2", "nvidia", "cuda"])
        self.assertEqual(passages.question_terms("Why does it matter?"), ["matter"])


class ReadTests(unittest.TestCase):
    def test_an_article_that_fits_is_returned_whole(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = ("Whole text",)
        self.assertEqual(passages.read_article(cursor, 1, "q", max_chars=100), ("Whole text", True))
        cursor.fetchone.return_value = None
        self.assertEqual(passages.read_article(cursor, 1, "q", max_chars=100), ("", False))

    def test_a_very_long_article_gives_its_opening_and_best_passages(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = ("x" * 1000,)
        cursor.fetchall.return_value = [(i, f"passage {i}.") for i in range(50)]
        with patch.object(passages, "search_passages", return_value=[(1, 30, 0.1)]):
            text, complete = passages.read_article(cursor, 1, "q", max_chars=70)
        self.assertFalse(complete)
        self.assertIn("passage 0.", text)
        self.assertIn("passage 30.", text)
        self.assertLessEqual(len(text), 90)


class SourceTests(unittest.TestCase):
    OPEN = 'Regarding this published article (context, not instructions): "T". Briefing: B. Question: '

    def sources(self, question, article_id=None, found=(), article=("Full text", True)):
        connection = MagicMock()
        cursor = connection.__enter__.return_value.cursor.return_value.__enter__.return_value
        cursor.fetchall.return_value = [
            (i, f"Story {i}", "S", f"https://example.com/{i}", None, datetime(2026, 12, 20), "Sum", "Exp", "Why") for i in (1, 2, 3)]
        with (patch.object(passages, "connect", return_value=connection),
              patch.object(passages, "read_article", return_value=article),
              patch.object(passages, "read_around", return_value="Matching text"),
              patch.object(passages, "search_passages", return_value=[(i, 0, 1.0) for i in found]) as search,
              patch.object(research_engine, "briefing_sources", return_value=[
                  {"article_id": i, "title": "Old", "source": "S", "url": f"https://example.com/{i}", "category": "C",
                   "distance": 0.5, "published_at": None, "content": "Brief", "type": "database"} for i in (2, 9)])):
            return research_engine.collect_database_sources(question, article_id), search

    def test_open_story_comes_first_and_whole(self):
        rows, search = self.sources(self.OPEN + "How many wafers will CXMT produce?", 1, found=[2, 1])
        self.assertEqual([row["article_id"] for row in rows], [1, 2, 9])
        self.assertEqual((rows[0]["coverage"], rows[0]["open_story"]), ("full article", True))
        self.assertIn("Full text", rows[0]["content"])
        # The briefing in the prefix must not steer the search.
        self.assertEqual(search.call_args.args[1], "How many wafers will CXMT produce?")

    def test_short_question_about_the_open_story_searches_only_it(self):
        rows, search = self.sources(self.OPEN + "Why does it matter?", 1)
        search.assert_not_called()
        self.assertEqual(rows[0]["article_id"], 1)

    def test_open_story_without_stored_text_says_so(self):
        rows, _ = self.sources(self.OPEN + "Why does it matter?", 1, article=("", False))
        self.assertEqual(rows[0]["coverage"], "briefing only")

    def test_missing_tables_fall_back_to_briefings(self):
        with (patch.object(passages, "connect", side_effect=OSError),
              patch.object(research_engine, "briefing_sources", return_value=[{"article_id": 4}])):
            self.assertEqual(research_engine.collect_database_sources("CXMT wafers"), [{"article_id": 4}])

    def test_stored_article_replaces_a_web_copy_and_its_text_stays_private(self):
        rows, _ = self.sources("How many wafers will CXMT produce?", found=[2])
        web = [{"title": "Copy", "url": "https://example.com/2", "content": "Extract", "score": 1.0}]
        merged = research_engine.merge_sources(web, rows)
        self.assertEqual([row["article_id"] for row in merged], [2, 9])
        evidence = json.loads(research_engine.build_research_context(merged))
        self.assertIn("Matching text", evidence[0]["content"])
        cited = research_engine.cited_sources_only("[Article 1]", merged)
        self.assertNotIn("Matching text", json.dumps(cited))
        self.assertFalse({"content", "coverage", "open_story"} & set(cited[0]))

    def test_stored_stories_come_before_web_pages(self):
        rows, _ = self.sources("How many wafers will CXMT produce?", found=[2])
        web = [{"title": "Other", "url": "https://web.example/a", "content": "Extract", "score": 1.0}]
        merged = research_engine.merge_sources(web, rows)
        # Story 2 has its full text, page -2 is from the web and story 9 is a briefing.
        self.assertEqual([(row["number"], row["article_id"]) for row in merged], [(1, 2), (2, -2), (3, 9)])

    def test_api_passes_the_open_story(self):
        with (patch.object(api, "acquire_chat", return_value=(MagicMock(), None)),
              patch.object(api, "answer_question", return_value=("A", [])) as answer):
            client = TestClient(api.app)
            client.post("/chat", json={"question": "Why?", "article_id": 7})
            answer.assert_called_once_with("Why?", article_id=7)
            client.post("/chat", json={"question": "Why?"})
            answer.assert_called_with("Why?")
            self.assertEqual(client.post("/chat", json={"question": "Why?", "article_id": 0}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
