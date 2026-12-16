
import re
import html
import unicodedata

from html.parser import HTMLParser


class ContentHTMLParser(HTMLParser):

    BLOCK_TAGS = {
        "p", "div", "br", "li", "ul", "ol",
        "section", "article", "h1", "h2",
        "h3", "h4", "tr", "td", "blockquote"
    }

    IGNORE_TAGS = {
        "script", "style", "noscript", "iframe"
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.ignored = []

    def handle_starttag(self, tag, attrs):
        if tag in self.IGNORE_TAGS:
            self.ignored.append(tag)
            return

        if not self.ignored and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.ignored:
            if tag == self.ignored[-1]:
                self.ignored.pop()
            return

        if tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.ignored:
            self.parts.append(data)

    def get_text(self):
        return "".join(self.parts)


URL_PATTERN = re.compile(
    r"https?://[^\s<>\"']+",
    re.IGNORECASE
)

METADATA_PATTERNS = [
    r"(?im)^\s*article\s+url\s*:.*$",
    r"(?im)^\s*comments\s+url\s*:.*$",
    r"(?im)^\s*#?\s*comments\s*:\s*\d+\s*$",
    r"(?im)^\s*points\s*:\s*\d+\s*$",
    r"(?im)^\s*submitted\s+by\s*:.*$",
    r"(?im)^\s*read\s+more\s*$",
    r"(?im)^\s*continue\s+reading\s*$",
]


def remove_html(text):
    # Parse recognized HTML while preserving
    # ordinary technical comparison operators.
    parser = ContentHTMLParser()
    parser.feed(text)
    parser.close()
    return parser.get_text()


def remove_metadata(text):
    for pattern in METADATA_PATTERNS:
        text = re.sub(pattern, "", text)

    return text


def normalize_whitespace(text):
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def remove_duplicate_lines(text):
    seen = set()
    result = []

    for line in text.splitlines():
        line = line.strip()

        if not line:
            result.append("")
            continue

        key = line.casefold()

        if key in seen:
            continue

        seen.add(key)
        result.append(line)

    return "\n".join(result)


def clean_text(
    text,
    remove_urls=False,
    parse_html=False
):
    if text is None:
        return ""

    if not isinstance(text, str):
        raise TypeError("Content must be a string.")

    if not text.strip():
        return ""

    text = unicodedata.normalize("NFC", text)

    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # Remove invisible formatting characters.
    text = re.sub(
        r"[\u200b\u200e\u200f\ufeff]",
        "",
        text
    )

    # Only parse fields known to contain HTML.
    if parse_html:
        text = remove_html(text)

    text = html.unescape(text)

    text = remove_metadata(text)

    if remove_urls:
        text = URL_PATTERN.sub("", text)

    text = normalize_whitespace(text)
    text = remove_duplicate_lines(text)
    text = normalize_whitespace(text)

    return text


def build_clean_article(
    title=None,
    description=None,
    ai_summary=None,
    beginner_explanation=None,
    why_it_matters=None
):
    fields = [
        ("Title", title, False),
        ("Description", description, True),
        ("Summary", ai_summary, False),
        ("Explanation", beginner_explanation, False),
        ("Importance", why_it_matters, False),
    ]

    sections = []
    seen = set()

    for label, value, is_html in fields:

        cleaned = clean_text(
            value,
            parse_html=is_html,
            remove_urls=False
        )

        if not cleaned:
            continue

        key = cleaned.casefold()

        if key in seen:
            continue

        seen.add(key)

        sections.append(
            f"{label}: {cleaned}"
        )

    return "\n\n".join(sections)


def main():
    sample = """
    <p>Article URL:
    <a href="https://example.com">
    https://example.com</a></p>

    <p>Comments URL:
    https://news.ycombinator.com/item?id=123</p>

    <p>Points: 150</p>
    <p># Comments: 47</p>

    <p>Samsung is developing processing-in-memory
    technology to improve computing efficiency.</p>

    <script>unnecessary_script()</script>
    """

    cleaned = clean_text(
        sample,
        parse_html=True,
        remove_urls=True
    )

    print("========== CONTENT CLEANING ==========")
    print(f"Original characters: {len(sample)}")
    print(f"Cleaned characters: {len(cleaned)}")

    reduction = (
        1 - len(cleaned) / len(sample)
    ) * 100

    print(f"Character reduction: {reduction:.2f}%")

    print("\nCleaned content:")
    print(cleaned)


if __name__ == "__main__":
    main()
