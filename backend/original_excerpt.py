"""Read a short passage on demand, without persisting publisher text."""
from collections import deque
from threading import BoundedSemaphore, Lock
from time import monotonic

from article_images import publisher_for
from publisher_text import publisher_context


class ExcerptBusy(Exception):
    pass


_slots = BoundedSemaphore(3)
_lock = Lock()
_starts = deque()


def fetch_excerpt(url):
    # Only use a known publisher's URL from the database. The shared reader
    # checks robots.txt, rejects redirects and limits response size and time.
    publisher = publisher_for(url)
    if not publisher:
        return None
    if not _slots.acquire(blocking=False):
        raise ExcerptBusy
    try:
        with _lock:
            now = monotonic()
            while _starts and _starts[0] <= now - 60:
                _starts.popleft()
            if len(_starts) >= 30:
                raise ExcerptBusy
            _starts.append(now)
        try:
            content, _ = publisher_context(url, {})
        except Exception:
            return None
        words = content.split()
        if not words:
            return None
        snippet = " ".join(words[:25])
        if len(snippet) > 280 or len(words) > 25:
            snippet = snippet[:280].rstrip() + "…"
        return {"publisher": publisher, "excerpt": snippet}
    finally:
        _slots.release()
