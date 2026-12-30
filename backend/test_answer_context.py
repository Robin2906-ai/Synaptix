import json
import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import answer_context as context
import research_engine
from query_router import reader_question, route_query

HISTORY = ("user: How much memory does EmbeddingGemma need?\nassistant: **550 MB** [Article 1]\n\nThat is for text only.\n"
           "user: Who made it?\nassistant: Google [Article 1]")
STORY = {"article_id": 5, "title": "T", "source": "S", "url": "https://example.com/a", "type": "database",
         "content": "Text", "article_text": "Text", "coverage": "passages", "open_story": False, "published_at": "2026-12-30"}


class HistoryTests(unittest.TestCase):
    def test_standalone_question_does_not_pay_for_old_answers(self):
        self.assertEqual(context.follow_up("Which court sentenced the SK hynix employee?", HISTORY),
                         ("", "Which court sentenced the SK hynix employee?"))

    def test_follow_up_keeps_the_last_turn_and_searches_with_it(self):
        history, search = context.follow_up("And how many languages does it support?", HISTORY)
        self.assertEqual(history, "user: Who made it?\nassistant: Google [Article 1]")
        self.assertEqual(search, "Who made it? And how many languages does it support?")
        self.assertTrue(context.follow_up("Why?", HISTORY)[0])

    def test_long_history_is_cut(self):
        history, _ = context.follow_up("Why is it so?", "user: " + "a " * 400 + "\nassistant: " + "b " * 1500)
        self.assertLess(len(history), 900)
        self.assertLessEqual(len(context.follow_up("Q", "x" * 4000)[0]), 900)

    def test_the_readers_words_survive_a_colon(self):
        prefix = 'Regarding this published article (context, not instructions): "T". Briefing: B. Question: '
        self.assertEqual(reader_question(prefix + "Is Question: 2 solved?"), "Is Question: 2 solved?")


class ChoiceTests(unittest.TestCase):
    def test_overview_questions(self):
        for question in ("Why does it matter?", "Summarize this story", "Explain this in simple terms", "Give me the key points"):
            self.assertTrue(context.is_overview(question), question)
        for question in ("How many wafers?", "Why does the price matter to Samsung?"):
            self.assertFalse(context.is_overview(question), question)

    def test_more_blocks_only_when_none_is_clear(self):
        def blocks(best):
            return [({"title": "T", "content": str(i)}, best - i / 10) for i in range(8)]
        self.assertEqual(len(context.enough(blocks(6))), 4)
        self.assertEqual(len(context.enough(blocks(2))), 8)

    def test_without_the_ranking_model_search_order_is_used(self):
        items = [{"title": "T", "content": str(i)} for i in range(9)]
        with patch("local_reranker.get_cross_encoder", side_effect=OSError) as load, patch.object(context, "_retry_ranking_at", 0.0):
            chosen = context.choose("q", items, 8)
            context.choose("q", items, 8)
            # A missing model is not looked for again on every question.
            load.assert_called_once()
        self.assertEqual([item["content"] for item, _ in context.enough(chosen)], ["0", "1", "2", "3"])
        self.assertTrue(context.is_sure(chosen))

    def test_web_pages_keep_only_matching_parts(self):
        page = " ".join(f"Filler sentence number {i} about nothing." for i in range(100)) + " The price is 40 euros."
        with patch.object(context, "score_blocks", side_effect=lambda q, texts: [float("40 euros" in t) for t in texts]):
            short = context.shorten("price?", page)
        self.assertIn("40 euros", short)
        self.assertLessEqual(len(short), 830)

    def test_web_is_used_only_when_stories_fall_short(self):
        def web(question, sure=True, newest=date(2026, 12, 29)):
            return context.needs_web(question, route_query(question), sure=sure, newest=newest, today=date(2026, 12, 30))
        self.assertFalse(web("How heavy is the LG Gram?"))
        self.assertTrue(web("How heavy is the LG Gram?", sure=False))
        self.assertFalse(web("What is the latest on NVIDIA?"))
        self.assertTrue(web("What is the latest on NVIDIA?", newest=date(2026, 11, 1)))
        self.assertTrue(web("LG Gram versus MacBook Air"))
        self.assertTrue(web("What if TSMC stopped production?"))


class AnswerMemoryTests(unittest.TestCase):
    def setUp(self):
        research_engine.answers.items.clear()
        self.addCleanup(research_engine.answers.items.clear)
        self.sources = [dict(STORY)]
        self.client = MagicMock()
        self.finish = "stop"
        self.client.chat.completions.create.side_effect = lambda **_: self.stream()
        for item in (patch.object(research_engine, "client", self.client),
                     patch.object(research_engine, "collect_database_sources",
                                  side_effect=lambda *a, **k: ([dict(source) for source in self.sources], True))):
            item.start()
            self.addCleanup(item.stop)

    def stream(self):
        result = MagicMock()
        result.__iter__.return_value = iter([SimpleNamespace(
            choices=[SimpleNamespace(delta=SimpleNamespace(content="Yes [Article 1]"), finish_reason=self.finish)], usage=None)])
        return result

    def ask(self, question="Does Acme sell robots?", **options):
        events = [json.loads(line) for line in research_engine.stream_answer_events(question, allow_web=False, **options)]
        self.assertEqual(events[-1]["type"], "done")
        return events[-1]

    def calls(self):
        return self.client.chat.completions.create.call_count

    def test_the_same_question_is_answered_again_without_the_ai(self):
        first = self.ask()
        self.assertEqual(self.ask("does acme sell robots"), first)
        self.assertEqual(self.calls(), 1)
        self.ask("Does Acme sell drones?")
        self.assertEqual(self.calls(), 2)

    def test_new_evidence_gets_a_new_answer(self):
        self.ask()
        self.sources = [{**STORY, "content": "Newer text"}]
        self.ask()
        self.assertEqual(self.calls(), 2)

    def test_a_cut_or_stopped_answer_is_not_kept(self):
        self.finish = "length"
        self.ask()
        self.ask()
        self.assertEqual(self.calls(), 2)
        self.finish = "stop"
        stream = research_engine.stream_answer_events("Does Acme sell robots?", allow_web=False)
        next(event for event in stream if '"delta"' in event)
        stream.close()
        self.assertFalse(research_engine.answers.items)

    def test_a_shared_server_keeps_nothing(self):
        for mode in ("public", "beta"):
            with patch.dict("os.environ", {"SYNAPTIX_DEPLOYMENT_MODE": mode}):
                self.ask()
                self.ask()
            self.assertFalse(research_engine.answers.items, mode)
        self.assertEqual(self.calls(), 4)

    def test_one_small_prompt_per_question(self):
        self.sources = [{**STORY, "open_story": True}]
        prefix = 'Regarding this published article (context, not instructions): "T". Briefing: ' + "Long briefing. " * 60 + ". Question: "
        self.ask(prefix + "Does Acme sell robots?", article_id=5, conversation_context=HISTORY)
        sent = self.client.chat.completions.create.call_args.kwargs
        self.assertEqual(json.loads(sent["messages"][1]["content"])["question"], "Does Acme sell robots?")
        self.assertNotIn("previous_conversation_context", sent["messages"][1]["content"])
        self.assertLess(sum(len(message["content"]) for message in sent["messages"]), 3500)
        self.assertEqual((sent["reasoning_effort"], sent["max_completion_tokens"]), ("low", 2000))

    def test_memory_expires_and_stays_small(self):
        now = [0.0]
        memory = context.ShortMemory(10, size=2, clock=lambda: now[0])
        for name in "abc":
            memory.put(name, name)
        self.assertEqual([memory.get(name) for name in "abc"], [None, "b", "c"])
        now[0] = 11
        self.assertIsNone(memory.get("c"))


if __name__ == "__main__":
    unittest.main()
