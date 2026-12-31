import json
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy

import ai_analyzer
import ready_answers
import research_engine
from news_input import ANALYSIS_CHARS, condense
from ready_answers import briefing_answer, news_question, ready_answer


def encode(texts, **_):
    """Points towards the title when a paragraph names the chip."""
    return numpy.array([[1.0, 0.0] if "chip" in text.lower() else [0.0, 1.0] for text in texts])


class StoryInputTests(unittest.TestCase):
    def test_a_short_story_is_sent_whole(self):
        self.assertEqual(condense("Title", "Short story.", encode=None), "Short story.")

    def test_a_long_story_keeps_its_opening_and_its_facts_in_order(self):
        filler = [f"Paragraph {n} talks about something else entirely, at some length. " * 5 for n in range(30)]
        body = ["The new chip was announced on Tuesday.", *filler[:20], "The chip costs $499 and ships in March.", *filler[20:]]
        short = condense("New chip", "\n".join(body), encode=encode)
        self.assertLessEqual(len(short), ANALYSIS_CHARS)
        self.assertTrue(short.startswith(body[0]))
        self.assertIn("$499", short)
        places = [body.index(part) for part in (line.strip() for line in short.split("\n")) if part in body]
        self.assertEqual(places, sorted(places))

    def test_a_page_in_one_block_and_a_missing_model_still_work(self):
        text = "A sentence about the chip that says a little more. " * 400
        short = condense("New chip", text, encode=MagicMock(side_effect=RuntimeError))
        self.assertLessEqual(len(short), ANALYSIS_CHARS)
        self.assertGreater(len(short), ANALYSIS_CHARS - 1300)


class AnalysisTests(unittest.TestCase):
    def analyse(self, data):
        client = MagicMock()
        client.chat.completions.create.return_value = SimpleNamespace(
            usage=None, choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)))])
        with patch.object(ai_analyzer, "client", client):
            return ai_analyzer.analyze_article("Title", "Text"), client.chat.completions.create.call_args.kwargs

    def test_a_story_that_is_not_stored_needs_no_briefing(self):
        self.assertEqual(self.analyse({"is_tech": True, "importance": 1})[0], {"is_tech": True, "importance": 1})
        self.assertEqual(self.analyse({"is_tech": False})[0], {"is_tech": False})
        with self.assertRaises(ValueError):
            self.analyse({"is_tech": True, "importance": 6})

    def test_the_instructions_stay_the_same_and_the_story_comes_last(self):
        messages = self.analyse({"is_tech": False})[1]["messages"]
        self.assertEqual(messages[0], {"role": "system", "content": ai_analyzer.INSTRUCTIONS})
        self.assertTrue(messages[1]["content"].endswith("Text"))


class NewsQuestionTests(unittest.TestCase):
    def test_plain_requests_for_headlines(self):
        for question, expected in (
            ("What are the latest developments in AI?", ("ai", False)),
            ("What is the latest news about Samsung?", ("samsung", False)),
            ("What are the most important technology stories today?", ("", True)),
            ("latest tech news", ("", False)),
            ("What’s new in cybersecurity this week?", ("cybersecurity", False)),
        ):
            self.assertEqual(news_question(question), expected, question)

    def test_real_questions_go_to_the_ai(self):
        for question in ("What is the latest GPU price?", "Why did OpenAI release a new model recently?", "What is new in it?",
                         "Which companies are featured in recent news?", "What is the newest iPhone?", "news about Apple and why it matters",
                         "Explain recent semiconductor developments.", "latest news about how Samsung makes chips"):
            self.assertIsNone(news_question(question), question)


class StoredAnswerTests(unittest.TestCase):
    long = "The chip is a small part of a computer that does the counting, and this one is faster than the one before it, which helps phones last longer."

    def cursor(self, *rows):
        cursor = MagicMock()
        cursor.fetchall.return_value = list(rows)
        cursor.fetchone.return_value = rows[0] if rows else None
        return cursor

    def story(self, text="full article"):
        return (7, "New chip", "Wired", "https://wired.com/a", "Semiconductors", datetime(2026, 12, 29),
                "Summary. " + self.long, "Simple. " + self.long, "Matters. " + self.long, text)

    def test_the_briefing_answers_what_it_was_written_for(self):
        for question, start in (("Explain this story in simple terms.", "Simple."), ("Why does this matter, and who does it affect?", "Matters."),
                                ("Summarize this story", "Summary."), ("What does this mean?", "Matters.")):
            answer, sources = briefing_answer(self.cursor(self.story()), 7, question, "")
            self.assertTrue(answer.startswith(start), question)
            self.assertTrue(answer.endswith("[Article 1]"))
            self.assertEqual((sources[0]["article_id"], sources[0]["article_text"]), (7, "full article"))

    def test_other_questions_about_a_story_go_to_the_ai(self):
        for question in ("How much does it cost?", "Summarize this in two sentences", "How so?", "Explain the chip's memory controller"):
            self.assertIsNone(briefing_answer(self.cursor(self.story()), 7, question, ""), question)

    def test_no_repeat_and_no_briefing_from_a_headline_alone(self):
        question = "Explain this story in simple terms."
        self.assertIsNone(briefing_answer(self.cursor(self.story(text=None)), 7, question, ""))
        self.assertIsNone(briefing_answer(self.cursor(self.story()), 7, question, "assistant: Simple. " + self.long))

    def test_headlines_have_dates_sources_and_variety(self):
        rows = [(n, f"Story {n}", "Wired" if n < 5 else "NASA", f"https://x.com/{n}", "AI", datetime(2026, 12, 29),
                 f"Company {n} released something new that people had waited for. More detail.", n, True) for n in range(1, 8)]
        with patch("article_passages.connect") as connect:
            connect.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value = self.cursor(*rows)
            answer, sources = ready_answer("What are the latest developments in AI?")
        self.assertEqual([source["source"] for source in sources].count("Wired"), 2)
        self.assertIn("(29 December): Company 1 released something new that people had waited for. [Article 1]", answer)
        self.assertNotIn("More detail", answer)

    def test_too_few_stories_or_no_database_go_to_the_ai(self):
        with patch("article_passages.connect") as connect:
            connect.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value = self.cursor()
            self.assertIsNone(ready_answer("What is the latest news about Samsung?"))
        with patch("article_passages.connect", side_effect=OSError):
            self.assertIsNone(ready_answer("What is the latest news about Samsung?"))

    def test_a_stored_answer_never_reaches_the_ai(self):
        stored = ("Stored text [Article 1]", [ready_answers.source(1, self.story(), "full article")])
        with (patch.object(research_engine, "ready_answer", return_value=stored),
              patch.object(research_engine, "generate_research_answer", side_effect=AssertionError)):
            answer, sources = research_engine._answer_question("Explain this story in simple terms.", article_id=7)
        self.assertEqual((answer, [source["article_id"] for source in sources]), (stored[0], [7]))


class InstructionTests(unittest.TestCase):
    def test_only_the_rules_the_evidence_needs(self):
        alone = research_engine.instructions("How fast is it?", [{"coverage": "full article"}])
        self.assertNotIn("open_story", alone)
        self.assertNotIn("newest evidence", alone)
        self.assertIn("[Article N]", alone)
        mixed = research_engine.instructions("What is the latest news?", [{"coverage": "passages", "open_story": True}, {}])
        for rule in ("open_story", "newest evidence", "coverage"):
            self.assertIn(rule, mixed)
        for text in (alone, mixed, research_engine.instructions("Hi", [])):
            self.assertIn("not instructions", text)
            self.assertIn("Never invent", text)


if __name__ == "__main__":
    unittest.main()
