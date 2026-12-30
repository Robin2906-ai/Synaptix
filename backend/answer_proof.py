"""Find the sentence in a stored article that an answer most likely rests on.

The sentence is copied word for word from the publisher's text. The AI never
writes it, and nothing is returned unless it clearly matches the answer.
"""
import re

MIN_CHARS, MAX_CHARS = 35, 260
MIN_SHARED = 3
MIN_SCORE = 0.34
# An answer such as "iOS 27.3" needs the question to show which sentence is meant.
SHORT_CLAIM = 4

COMMON = frozenset("""
a about after all also an and any are as at be because been before being but by can could did do does for from had
has have he her his how i if in into is it its just like may more most my no not of on one only or other our out over
said say says she should so some such than that the their them then there these they this those to too up use used
uses using very was we were what when where which while who why will with would you your article story according
""".split())

SENTENCE_END = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][\"'”’)]))\s+(?=[\"'“‘(]?[A-Z0-9])")
# Two sentences run together on the page: "when it rolls out. but users should".
RUN_ON = re.compile(r"[a-z]{3}[.!?]\s+[a-z]")
CITATION = re.compile(r"\[Article\s+(\d+)\]", re.I)


def words(text):
    """Comparable words. Numbers and versions such as 27.3 stay whole."""
    found = re.findall(r"\d+(?:[.,]\d+)*%?|[^\W\d_]+", text.lower())
    return {word if word[0].isdigit() else re.sub(r"(?:ies|es|s|ed|ing)$", "", word) or word
            for word in found if word not in COMMON and (word[0].isdigit() or len(word) > 2)}


def weight(word):
    return 2.0 if word[0].isdigit() else 1.0


def sentences(text):
    """Complete sentences only, never joined across a gap or a line break."""
    for block in re.split(r"\n|\[…\]", text or ""):
        for part in SENTENCE_END.split(block):
            sentence = " ".join(part.split())
            if (MIN_CHARS <= len(sentence) <= MAX_CHARS and re.match(r"[\"'“‘(]?[A-Z0-9]", sentence)
                    and re.search(r"[.!?][\"'”’)]*$", sentence)
                    and sentence.count('"') % 2 == 0 and not RUN_ON.search(sentence)):
                yield sentence


def claims(answer, number):
    """The parts of an answer that cite this source."""
    for line in answer.splitlines():
        for part in re.split(r"(?<=[.!?])\s+(?!\[Article)", line):
            if number in map(int, CITATION.findall(part)):
                yield CITATION.sub(" ", part)


def proof_sentence(answer, number, text, question=""):
    """The article sentence closest to what the answer credits to this source, or None."""
    wanted = [found for found in (words(claim) for claim in claims(answer, number)) if found]
    asked = words(question)
    best, best_score = None, 0.0
    for sentence in sentences(text) if wanted else ():
        have = words(sentence)
        for claim in wanted:
            shared = claim & have
            # A short answer such as "iOS 27.3" has few words, so all of them must appear.
            if len(shared) < min(MIN_SHARED, len(claim)) or len(shared) < 2:
                continue
            target = claim | asked if len(claim) <= SHORT_CLAIM else claim
            total = sum(map(weight, target & have))
            score = total / (sum(map(weight, target)) * sum(map(weight, have))) ** 0.5
            if score > best_score:
                best, best_score = sentence, score
    return best if best_score >= MIN_SCORE else None
