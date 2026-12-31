"""Choose the few numbered blocks a question needs, so little text is sent to the AI.

Everything here runs on this computer and costs no tokens: a search over all blocks,
then a small ranking model that reads the question next to each promising block.
"""
import hashlib
import json
import re
import threading
import time

from query_router import Route, reader_question, wants_recent

RANKED_BLOCKS = 15          # read by the local ranking model
ANSWER_BLOCKS = 4           # sent to the AI, about 200 tokens each
WIDE_BLOCKS = 8             # sent when unsure, or for a deep question
WHOLE_STORY_CHARS = 10_000  # "list every company": most of the story is needed
# Ranking scores. In 54 test questions the right block scored above 1 in 52, and off-topic text below -9.
SURE = 1.0
CLEAR = 3.5                 # below this the scores are close together, so more blocks are sent
UNRELATED = -5.0
FAR_BEHIND = 6.0
CLOSE = 4.0                 # when one block clearly answers, others this far behind add nothing
FRESH_DAYS = 14

OVERVIEW_WORDS = set("""
    summarize summarise summary summarized summarised overview key main point points takeaway takeaways tldr tl dr
    gist idea matter matters affect affects important importance happened happening happen brief briefly short simple simply simpler
    terms beginner beginners sentence sentences bullet bullets words line lines quick quickly two three five eli5 easy
    understand mean means care significance significant big deal whole
""".split())
WHOLE_STORY = re.compile(r"\b(?:all|every|each|list|mentions?|mentioned|anything|everything|entire|full|detail(?:s|ed)?|translate)\b", re.I)
WIDER = re.compile(r"\b(?:compare[ds]?|comparison|versus|vs|other|others|alternatives?|competitors?|rivals?|elsewhere)\b", re.I)
ASKS_WEB = re.compile(r"\b(?:search|look|check|browse)\b.{0,20}\b(?:web|internet|online)\b", re.I)
POINTS_BACK = re.compile(
    r"^\W*(?:and|but|so|then|also|ok|okay|what about|how about|why|how so|more|continue|go on|tell me more)\b"
    r"|\b(?:it|its|it's|they|them|their|that|this|these|those|he|him|his|she|her|former|latter|ones?|same|above|previous|earlier)\b", re.I)


def is_overview(question):
    """Summary and "why does it matter" questions: the stored briefing already covers the whole story."""
    from article_passages import question_terms
    return set(question_terms(question)) <= OVERVIEW_WORDS


def split_history(conversation):
    """[(role, text)] from the "user: …" and "assistant: …" lines the browser sends."""
    parts = re.split(r"^(user|assistant): ", conversation or "", flags=re.M)
    return [(role, text.strip()) for role, text in zip(parts[1::2], parts[2::2]) if text.strip()]


def follow_up(question, conversation):
    """The chat history this question needs, and the text to search with.

    A question that stands on its own gets no history, so an old answer is not paid for again.
    """
    from article_passages import question_terms
    own = reader_question(question).strip()
    turns = split_history(conversation)
    if not turns:
        # Another client's wording. Keep it, within the same limit.
        return (conversation or "")[-900:], own
    if not POINTS_BACK.search(own) and len(question_terms(own)) >= 3:
        return "", own
    asked = [text for role, text in turns if role == "user"][-1:]
    answered = [text for role, text in turns if role == "assistant"][-1:]
    history = "\n".join([f"user: {text[:250]}" for text in asked] + [f"assistant: {text[:600]}" for text in answered])
    return history, " ".join([*(text[:250] for text in asked), own])


_retry_ranking_at = 0.0


def score_blocks(question, texts):
    """How well each text answers the question, from the local ranking model. None if it cannot run."""
    global _retry_ranking_at
    if not texts:
        return []
    if time.monotonic() < _retry_ranking_at:
        return None
    try:
        from local_reranker import get_cross_encoder
        scores = get_cross_encoder().predict([(question[:1000], text) for text in texts],
                                             batch_size=16, show_progress_bar=False)
        return [float(score) for score in scores]
    except Exception as error:
        print(f"Local ranking unavailable, using search order: {type(error).__name__}")
        # A missing model would otherwise be looked for again on every question.
        _retry_ranking_at = time.monotonic() + 600
        return None


def choose(question, candidates, limit, *, keep_unrelated=False):
    """Best candidates as (candidate, score), best first. A candidate has a title and content."""
    scores = score_blocks(question, [f"{item['title'][:200]}\n{item['content']}" for item in candidates])
    if scores is None:
        return [(item, None) for item in candidates[:limit]]
    ranked = sorted(zip(candidates, scores), key=lambda pair: -pair[1])
    if not ranked:
        return []
    best = ranked[0][1]
    floor = float("-inf") if keep_unrelated else UNRELATED
    return [(item, score) for item, score in ranked[:limit] if score >= max(floor, min(0, best - FAR_BEHIND))]


def enough(chosen, limit=ANSWER_BLOCKS):
    """Few blocks when one clearly answers, all the chosen ones when none does."""
    if not chosen:
        return chosen
    best = chosen[0][1]
    if best is None:
        return chosen[:limit]
    if best < CLEAR:
        return chosen
    return [(item, score) for item, score in chosen[:limit] if score >= best - CLOSE]


def is_sure(chosen):
    return bool(chosen) and (chosen[0][1] is None or chosen[0][1] >= SURE)


def shorten(question, text, limit=800, piece=400):
    """The parts of a web page's text closest to the question, in reading order."""
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    pieces, current = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+", text[:16_000]):
        for part in (sentence[i:i + piece] for i in range(0, len(sentence), piece)):
            if current and len(current) + len(part) >= piece:
                pieces.append(current)
                current = part
            else:
                current = f"{current} {part}".strip()
    pieces = (pieces + [current])[:40]
    scores = score_blocks(question, pieces)
    order = sorted(range(len(pieces)), key=lambda i: -scores[i]) if scores else range(len(pieces))
    kept = sorted(list(order)[:max(1, limit // piece)])
    return " […] ".join(pieces[i] for i in kept)


def needs_web(question, config, *, sure, newest, today):
    """Search the web only when the stored stories cannot answer well."""
    own = reader_question(question)
    if not sure or config.route is Route.DEEP or WIDER.search(own) or ASKS_WEB.search(own):
        return True
    return wants_recent(question) and (newest is None or (today - newest).days > FRESH_DAYS)


class ShortMemory:
    """Recent results, in this process only. Keys are hashes, so questions are not kept."""

    def __init__(self, seconds, size=200, clock=time.monotonic):
        self.seconds, self.size, self.clock = seconds, size, clock
        self.items, self.lock = {}, threading.Lock()

    @staticmethod
    def key(*parts):
        return hashlib.sha256(json.dumps(parts, ensure_ascii=False, default=str).encode()).hexdigest()

    def get(self, key):
        with self.lock:
            saved = self.items.get(key)
            if saved and saved[0] > self.clock():
                return saved[1]
            self.items.pop(key, None)
            return None

    def put(self, key, value):
        with self.lock:
            self.items.pop(key, None)
            while len(self.items) >= self.size:
                self.items.pop(next(iter(self.items)))
            self.items[key] = (self.clock() + self.seconds, value)


def same_question(question):
    """"What is LunaNet?" and "what is lunanet" are one question."""
    return " ".join(question.casefold().split()).rstrip("?!. ")
