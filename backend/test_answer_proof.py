import unittest

import research_engine
from answer_proof import proof_sentence, sentences

TEXT = """What the change means
Apple will check public iCloud links for “harmful content” in iOS 27.3. The company has not defined the term.
Files shared with “Anyone with the Link” will no longer be end-to-end encrypted.
[…]
and this fragment starts in the middle of a thought about encryption and links.
Lena Brandt, a researcher in Oslo, said the rules were unclear."""


class ProofTests(unittest.TestCase):
    def test_sentence_is_copied_word_for_word(self):
        proof = proof_sentence("Apple will check public iCloud links in **iOS 27.3** [Article 2].", 2, TEXT)
        self.assertEqual(proof, "Apple will check public iCloud links for “harmful content” in iOS 27.3.")
        self.assertIn(proof, TEXT)

    def test_each_claim_finds_its_own_sentence(self):
        answer = ("Apple will check public links [Article 1].\n\n"
                  "- Files shared with anyone with the link lose end-to-end encryption [Article 3].")
        self.assertIn("no longer be end-to-end encrypted", proof_sentence(answer, 3, TEXT))

    def test_short_answer(self):
        self.assertIn("iOS 27.3", proof_sentence("**iOS 27.3** [Article 1]", 1, TEXT) or "")

    def test_the_question_decides_which_sentence_a_short_answer_rests_on(self):
        text = ("Readers can expect a new assistant when iOS 27.3 arrives.\n"
                "Apple will now check any public iCloud link for \"harmful content\" as part of the iOS 27.3 update.")
        question = "Which iOS version adds the iCloud link checks?"
        self.assertIn("Readers can expect", proof_sentence("**iOS 27.3** [Article 1]", 1, text))
        self.assertIn("public iCloud link", proof_sentence("**iOS 27.3** [Article 1]", 1, text, question))
        # Words from the question alone prove nothing.
        self.assertIsNone(proof_sentence("**iOS 28.1** [Article 1]", 1, text, question))

    def test_broken_sentences_are_skipped_and_quotes_stay_whole(self):
        found = list(sentences('Users should expect changes when it rolls out. but users should expect more.\n'
                               'Apple will check links for "harmful content." The company did not explain what counts.'))
        self.assertEqual(found, ['Apple will check links for "harmful content."', "The company did not explain what counts."])

    def test_unrelated_or_uncited_answers_have_no_proof(self):
        for answer in ("Bananas are rich in potassium and fibre [Article 1].", "Apple will check links in iOS 27.3.",
                       "Apple will check links in iOS 27.3 [Article 2].", "Yes [Article 1]", ""):
            self.assertIsNone(proof_sentence(answer, 1, TEXT), answer)
        self.assertIsNone(proof_sentence("Apple will check links [Article 1].", 1, None))

    def test_wrong_number_is_not_proof(self):
        self.assertIsNone(proof_sentence("**iOS 28.1** [Article 1]", 1, TEXT))

    def test_fragments_and_headings_are_skipped(self):
        found = list(sentences(TEXT))
        self.assertFalse([s for s in found if s.startswith("and this") or s.startswith("What the change")])

    def test_one_word_answer_needs_the_subject_of_the_question(self):
        text = "OpenAI is opening its first office in Canada early next year.\nWinters in Canada are long and very cold."
        proof = proof_sentence("**Canada** [Article 1]", 1, text, "In which country is OpenAI opening a new office?")
        self.assertIn("first office in Canada", proof)
        self.assertIsNone(proof_sentence("**Canada** [Article 1]", 1, text, "Who won the final?"))

    def test_a_citation_covers_the_sentences_before_it(self):
        answer = "Apple will check public iCloud links for harmful content. The effect is unknown. [Article 1]"
        self.assertIn("harmful content", proof_sentence(answer, 1, TEXT))
        other = "Apple will check public iCloud links for harmful content [Article 2]. The effect is unknown [Article 1]."
        self.assertIsNone(proof_sentence(other, 1, TEXT))

    def test_stored_story_is_added_when_the_answer_cites_another_page(self):
        story = {"number": 1, "article_id": 5, "title": "T", "source": "S", "url": "https://example.com/a",
                 "type": "database", "content": TEXT, "article_text": TEXT, "coverage": "passages"}
        page = {"number": 2, "article_id": -2, "title": "W", "source": "web.example", "url": "https://web.example/",
                "type": "web", "content": "Extract"}
        ask = "Which iOS version checks iCloud links?"
        cite = research_engine.cited_sources_only
        shown = cite("**iOS 27.3** [Article 2]", [story, page], ask)
        self.assertEqual([source["number"] for source in shown], [2, 1])
        self.assertIn("iOS 27.3", shown[1]["quote"])
        self.assertFalse({"article_text", "content", "coverage"} & set(shown[1]))
        # A story that says something else, or an answer without sources, adds nothing.
        self.assertEqual(len(cite("**iOS 28.1** [Article 2]", [story, page], ask)), 1)
        self.assertEqual(cite("**iOS 27.3**", [story, page], ask), [])

    def test_grouped_citations_keep_every_source(self):
        page = {"title": "W", "source": "S", "url": "https://web.example/", "type": "web", "content": "Extract"}
        pages = [{**page, "number": number} for number in range(1, 14)]
        for text, wanted in (("It is limited [Articles 1, 12].", [1, 12]), ("So [Article 3 and Article 6].", [3, 6]),
                             ("So [Articles 2, 4, and 5].", [2, 4, 5]), ("So [Article 7] [Article 8].", [7, 8]),
                             ("The [Articles of 1776] and [12].", [])):
            shown = research_engine.cited_sources_only(text, pages)
            self.assertEqual([source["number"] for source in shown], wanted, text)

    def test_company_endings_do_not_hide_a_match(self):
        text = "Fox acquired Roku in November after months of talks."
        self.assertEqual(proof_sentence("**Fox Corporation** [Article 1]", 1, text, "Who acquired Roku?"), text)
        # Naming both without saying it is not proof.
        self.assertIsNone(proof_sentence("**Fox Corporation** [Article 1]", 1,
                                         "The Roku home screen now recommends several Fox apps.", "Who acquired Roku?"))

    def test_answer_rules_reach_the_model_with_the_field_they_name(self):
        story = {"number": 1, "article_id": 5, "title": "T", "source": "S", "url": "https://example.com/a",
                 "type": "database", "content": TEXT, "coverage": "passages"}
        system, user = research_engine.research_messages("Which version?", [story, {**story, "number": 2}])
        self.assertIn('evidence with a "coverage" field', system["content"])
        self.assertIn('"coverage": "passages"', user["content"])

    def test_only_stored_article_text_is_quoted(self):
        briefing = "Summary: Apple will check public iCloud links for harmful content in iOS 27.3."
        source = {"number": 1, "article_id": 5, "title": "T", "source": "S", "url": "https://example.com/a",
                  "type": "database", "content": briefing}
        answer = "Apple will check public iCloud links in iOS 27.3 [Article 1]."
        self.assertNotIn("quote", research_engine.cited_sources_only(answer, [source])[0])
        with_text = {**source, "article_text": TEXT, "coverage": "full article", "open_story": True}
        cited = research_engine.cited_sources_only(answer, [with_text])[0]
        self.assertIn("iOS 27.3", cited["quote"])
        self.assertFalse({"article_text", "content", "coverage", "open_story"} & set(cited))
        self.assertNotIn("article_text", research_engine.build_research_context([with_text]))


if __name__ == "__main__":
    unittest.main()
