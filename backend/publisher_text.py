"""Short-lived, bounded publisher context for the scheduled analyzer."""
from html.parser import HTMLParser
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.robotparser import RobotFileParser

from article_images import publisher_for, image_from_html

AGENT = "SynaptixReader"


class DirectOnly(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _fetch(url, limit, content_types):
    req = Request(url, headers={"User-Agent": AGENT + "/1.0"})
    with build_opener(DirectOnly()).open(req, timeout=5) as response:
        if response.headers.get_content_type() not in content_types:
            raise ValueError("Unexpected content type")
        return response.read(limit).decode("utf-8", "replace")


def _allows(url, policies):
    origin = "https://" + urlsplit(url).netloc
    if origin not in policies:
        # A failed policy lookup must not trigger another request for every
        # article from this origin during the same collection cycle.
        policies[origin] = None
        rules = RobotFileParser()
        try:
            body = _fetch(origin + "/robots.txt", 512001, {"text/plain"})
            if len(body.encode()) > 512000:
                return False
            rules.parse(body.splitlines())
        except HTTPError as exc:
            exc.close()
            if exc.code != 404:
                return False
            rules.parse([])
        except OSError:
            return False
        policies[origin] = rules
    rules = policies[origin]
    return rules is not None and rules.can_fetch(AGENT, url)


class Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scope = self.skip = 0
        self.current = None
        self.parts = []
        self.seen = set()

    def handle_starttag(self, tag, attrs):
        if tag in ("article", "main"):
            self.scope += 1
        if tag in ("nav", "footer", "aside", "script", "style", "form", "noscript", "template", "svg"):
            self.skip += 1
        if tag == "p" and self.scope and not self.skip:
            self.current = []

    def handle_data(self, data):
        if self.current is not None and not self.skip:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag in ("article", "main"):
            self.scope = max(0, self.scope - 1)
        if tag in ("nav", "footer", "aside", "script", "style", "form", "noscript", "template", "svg"):
            self.skip = max(0, self.skip - 1)
        if tag == "p" and self.current is not None:
            text = " ".join("".join(self.current).replace("\x00", "").split())
            if len(text) >= 40 and text not in self.seen:
                self.seen.add(text)
                self.parts.append(text)
            self.current = None


def publisher_context(url, policies):
    if not publisher_for(url) or not _allows(url, policies):
        return "", None
    html = _fetch(url, 1024 * 1024, {"text/html"})
    parser = Paragraphs()
    parser.feed(html)
    return "\n".join(parser.parts)[:6000], image_from_html(html, url, metadata_only=True)
