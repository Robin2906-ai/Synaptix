"""Cheap checks made before a story costs an analysis call: is it a copy, and is there enough to read?"""
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

# Thresholds were checked on 296 live stories. Coverage of one event by two
# newsrooms is kept: it scored no higher than two unrelated posts by one publisher.
MIN_PAGE_WORDS = 100
MIN_FALLBACK_WORDS = 150  # A feed teaser is not the article when its page failed.
SAME_TITLE = 0.8
SAME_TEXT = 0.6
MIN_PHRASES = 60

_TRACKING = re.compile(r"^(utm_\w+|fbclid|gclid|mc_cid|mc_eid|cmpid|ftag|ncid|guccounter)$", re.I)
_PROMOTION = re.compile(
    r"(?<!\w)(coupons?|promo codes?|discount codes?|giveaway|sponsored|webinar|register now|"
    r"(best|top|early|prime day|black friday|cyber monday)\b.{0,40}\bdeals|deals? of the (day|week)|"
    r"\d+% off|\$\d[\d,.]* off|save (up to )?\$\d+)(?!\w)", re.I)
_COMMON = set("a an the and or of to in on for with at by from is are be as its it this that how why what "
              "after will has have your you we our into over more than about not can now".split())


def clean_url(url):
    """Drop the fragment and tracking tags so one page has one address."""
    parts = urlsplit(url)
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    kept = [pair for pair in pairs if not _TRACKING.match(pair[0])]
    query = parts.query if len(kept) == len(pairs) else urlencode(kept)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def is_promotion(title):
    return bool(_PROMOTION.search(title))


def word_count(text):
    return len(text.split())


def _title_words(title):
    return {word for word in re.findall(r"\w+(?:\.\d+)?", title.casefold()) if word not in _COMMON}


def _phrases(text):
    words = re.findall(r"\w+", text.casefold())
    return {hash(tuple(words[i:i + 5])) for i in range(len(words) - 4)}


class StoryIndex:
    """Recent stories, compared by title and by shared five-word phrases."""

    def __init__(self, stories=()):
        self._rows = []
        for source, title, text in stories:
            self.add(source, title, text)

    def add(self, source, title, text):
        self._rows.append((source, _title_words(title), _phrases(text or "")))

    def is_copy(self, source, title, text):
        words, phrases = _title_words(title), _phrases(text or "")
        for other, other_words, other_phrases in self._rows:
            # One publisher's stories share repeated page text and column names.
            if other == source:
                continue
            numbers = {w for w in words if w[0].isdigit()} == {w for w in other_words if w[0].isdigit()}
            if min(len(words), len(other_words)) >= 4 and numbers:
                if len(words & other_words) / len(words | other_words) >= SAME_TITLE:
                    return True
            smaller = min(len(phrases), len(other_phrases))
            if smaller >= MIN_PHRASES and len(phrases & other_phrases) / smaller >= SAME_TEXT:
                return True
        return False
