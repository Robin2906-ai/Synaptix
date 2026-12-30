import json
import re
import unittest
from datetime import datetime
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

import api
import answer_context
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

    def sources(self, question, article_id=None, blocks=(), whole=None, scores=None):
        """Blocks are (article, position, text). Scores default to a clear match for each."""
        connection = MagicMock()
        cursor = connection.__enter__.return_value.cursor.return_value.__enter__.return_value
        cursor.fetchall.return_value = [
            (i, f"Story {i}", "S", f"https://example.com/{i}", None, datetime(2026, 12, 20), "Sum", "Exp", "Why") for i in (1, 2, 3)]
        cursor.fetchone.return_value = (whole,) if whole else None

        def candidates(_cursor, _question, *, article_id=None, recent=False):
            return [{"article_id": a, "position": p, "content": text, "title": f"Story {a}"} for a, p, text in blocks
                    if article_id in (None, a)]
        values = scores or {}
        with (patch.object(passages, "connect", return_value=connection),
              patch.object(passages, "read_article", return_value=(whole or "", bool(whole))) as read,
              patch.object(research_engine, "block_candidates", side_effect=candidates) as search,
              patch.object(answer_context, "score_blocks",
                           side_effect=lambda q, texts: [values.get(text.split("\n", 1)[1], 5.0 - i / 10) for i, text in enumerate(texts)]),
              patch.object(research_engine, "briefing_sources", return_value=[
                  {"article_id": i, "title": "Old", "source": "S", "url": f"https://example.com/{i}", "category": "C",
                   "distance": 0.5, "published_at": None, "content": "Summary: Brief", "type": "database"} for i in (2, 3)])):
            rows, sure = research_engine.collect_database_sources(question, article_id)
            return rows, sure, search, read

    def test_open_story_sends_only_its_best_blocks(self):
        blocks = [(1, n, f"Block {n}.") for n in range(12)]
        rows, sure, search, _ = self.sources(self.OPEN + "How many wafers will CXMT produce?", 1, blocks)
        self.assertTrue(sure)
        self.assertEqual([row["article_id"] for row in rows], [1])
        self.assertEqual((rows[0]["coverage"], rows[0]["open_story"]), ("passages", True))
        self.assertEqual(rows[0]["content"].count("Block"), 4)
        # The briefing in the prefix must not steer the search, and other stories are not needed.
        self.assertEqual([call.args[1] for call in search.call_args_list], ["How many wafers will CXMT produce?"])

    def test_open_story_sends_more_when_no_block_clearly_answers(self):
        blocks = [(1, n, f"Block {n}.") for n in range(2, 14)]
        rows, sure, _, _ = self.sources(self.OPEN + "Which wafers?", 1, blocks, scores={f"Block {n}.": -3.0 for n in range(14)})
        self.assertFalse(sure)
        self.assertEqual(rows[0]["content"].count("Block"), 8)
        # Its briefing covers the whole story in a few lines.
        self.assertIn("Sum", rows[0]["content"])

    def test_short_open_story_is_sent_whole(self):
        rows, _, _, _ = self.sources(self.OPEN + "How many wafers will CXMT produce?", 1, [(1, 0, "Block.")], whole="Whole text.")
        self.assertEqual((rows[0]["coverage"], rows[0]["content"]), ("full article", "Whole text."))

    def test_summary_question_uses_the_briefing_and_opening(self):
        rows, sure, search, read = self.sources(self.OPEN + "Why does it matter?", 1, whole="Opening.")
        search.assert_not_called()
        self.assertTrue(sure)
        self.assertEqual(rows[0]["article_id"], 1)
        self.assertLessEqual(read.call_args.kwargs["max_chars"], 2000)
        for part in ("Sum", "Exp", "Why", "Opening."):
            self.assertIn(part, rows[0]["content"])

    def test_list_question_reads_the_whole_story(self):
        _, _, _, read = self.sources(self.OPEN + "List every company mentioned", 1, whole="Whole.")
        self.assertEqual(read.call_args.kwargs["max_chars"], answer_context.WHOLE_STORY_CHARS)

    def test_open_story_without_stored_text_says_so(self):
        rows, _, _, _ = self.sources(self.OPEN + "Why does it matter?", 1)
        self.assertEqual(rows[0]["coverage"], "briefing only")

    def test_unrelated_blocks_are_not_sent(self):
        rows, sure, _, _ = self.sources("How do I train a puppy?", blocks=[(1, 0, "Chips.")],
                                        scores={"Chips.": -10.0, "Summary: Brief": -10.0})
        self.assertFalse(sure)
        self.assertNotIn("Chips.", json.dumps(rows))

    def test_missing_tables_fall_back_to_short_briefings(self):
        with (patch.object(passages, "connect", side_effect=OSError),
              patch.object(research_engine, "briefing_sources", return_value=[
                  {"article_id": 4, "content": "Summary: " + "word " * 200 + "\nExplanation: E\nImportance: I"}])):
            rows, sure = research_engine.collect_database_sources("CXMT wafers")
        self.assertFalse(sure)
        self.assertLessEqual(len(rows[0]["content"]), 401)

    def test_stored_article_replaces_a_web_copy_and_its_text_stays_private(self):
        rows, _, _, _ = self.sources("How many wafers will CXMT produce?", blocks=[(2, 0, "Matching text.")])
        web = [{"title": "Copy", "url": "https://example.com/2", "content": "Extract", "score": 1.0}]
        merged = research_engine.merge_sources(web, rows)
        self.assertNotIn("Extract", json.dumps(merged))
        evidence = json.loads(research_engine.build_research_context(merged))
        self.assertIn("Matching text", evidence[0]["content"])
        # Addresses cost many tokens and the reader's page adds them itself.
        self.assertNotIn("https://", json.dumps(evidence))
        cited = research_engine.cited_sources_only("[Article 1]", merged)
        self.assertNotIn("Matching text", json.dumps({**cited[0], "quote": ""}))
        self.assertFalse({"content", "coverage", "open_story"} & set(cited[0]))

    def test_stored_stories_come_before_web_pages(self):
        rows, _, _, _ = self.sources("How many wafers will CXMT produce?", blocks=[(2, 0, "Matching text.")])
        web = [{"title": "Other", "url": "https://web.example/a", "content": "Extract", "score": 1.0}]
        merged = research_engine.merge_sources(web, rows)
        # Story 2 has its text, page -2 is from the web and story 3 is a briefing.
        self.assertEqual([(row["number"], row["article_id"]) for row in merged], [(1, 2), (2, -2), (3, 3)])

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
