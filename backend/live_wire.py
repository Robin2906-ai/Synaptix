"""Public headlines only. The API process holds one short-lived snapshot."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Lock
from time import monotonic
from urllib.parse import urldefrag

from article_images import PUBLISHERS as KNOWN, publisher_for
from news_collector import headline_values, fetch_feed, sources
from story_checks import is_promotion

# HN links can point anywhere and require the separate classification pipeline.
PUBLISHERS = tuple(name for name in sources if name in KNOWN)
# Enough for a full newsstand without one busy publisher filling it.
PER_PUBLISHER = 8
REFRESH_SECONDS = 300
_lock = Lock()
_snapshot = ()
_refresh_at = 0.0


def _read(name):
    try:
        feed = fetch_feed(sources[name])
    except Exception:
        return []
    result = []
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for entry in feed.entries[:30]:
        try:
            item = headline_values(entry, name)
            if not item or publisher_for(item["url"]) != name or is_promotion(item["title"]):
                continue
            item["url"] = urldefrag(item["url"]).url
            date = item["published_at"]
            if date and now - timedelta(days=3) <= date <= now + timedelta(minutes=5):
                result.append(dict(title=item["title"], source=name, url=item["url"],
                                   published_at=date.isoformat() + "Z"))
        except (ValueError, TypeError, AttributeError, KeyError):
            continue
    newest = {}
    for item in sorted(result, key=lambda item: item["published_at"], reverse=True):
        newest.setdefault(item["url"], item)
    return list(newest.values())[:PER_PUBLISHER]


def headlines():
    global _snapshot, _refresh_at
    if monotonic() < _refresh_at or not _lock.acquire(blocking=False):
        return _snapshot
    try:
        if monotonic() >= _refresh_at:
            with ThreadPoolExecutor(max_workers=len(PUBLISHERS)) as pool:
                rows = [item for batch in pool.map(_read, PUBLISHERS) for item in batch]
            rows.sort(key=lambda r: r["published_at"])
            unique = {item["url"]: item for item in rows}
            _snapshot = tuple(sorted(unique.values(), key=lambda r: r["published_at"], reverse=True))
            _refresh_at = monotonic() + REFRESH_SECONDS
        return _snapshot
    finally:
        _lock.release()
