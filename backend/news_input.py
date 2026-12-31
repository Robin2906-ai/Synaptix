"""Prepare a story for the paid analysis: send only what a briefing needs.

The whole article is still stored and searched. All of this runs on this computer.
"""
import re

OPENING_CHARS = 1800
ANALYSIS_CHARS = 4500
MIN_PARAGRAPH = 25
FACTS = re.compile(r"[$€£₹]\s?\d|\d+(?:\.\d+)?\s?(?:%|percent|million|billion|trillion)|\b20\d\d\b|\bversion\b|\bavailable\b|\bprice\b", re.I)


def paragraphs(text):
    """Paragraphs, or sentence groups when a page came as one block."""
    for block in filter(None, (part.strip() for part in text.split("\n"))):
        if len(block) <= 900:
            yield block
            continue
        current = ""
        for sentence in re.split(r"(?<=[.!?])\s+", block):
            if current and len(current) + len(sentence) > 600:
                yield current
                current = sentence
            else:
                current = f"{current} {sentence}".strip()
        if current:
            yield current


def condense(title, text, *, limit=ANALYSIS_CHARS, encode=None):
    """The opening, then the paragraphs closest to the story or holding its facts, in reading order."""
    if len(text) <= limit:
        return text
    parts = [part[:1200] for part in paragraphs(text)]
    kept, used = set(), 0
    for index, part in enumerate(parts):
        if used + len(part) > OPENING_CHARS and kept:
            break
        kept.add(index)
        used += len(part) + 1
    rest = [index for index in range(len(parts)) if index not in kept and len(parts[index]) >= MIN_PARAGRAPH]
    try:
        if encode is None:
            from local_embeddings import get_embedding_model
            encode = get_embedding_model().encode
        vectors = encode([f"{title}\n{text[:600]}", *(parts[index] for index in rest)], normalize_embeddings=True)
        scores = {index: float(vectors[0] @ vector) + (0.12 if FACTS.search(parts[index]) else 0)
                  for index, vector in zip(rest, vectors[1:])}
    except Exception as error:
        print(f"Choosing paragraphs without the search model: {type(error).__name__}")
        scores = {index: 0.0 for index in rest}
    for index in sorted(rest, key=lambda i: (-scores[i], i)):
        if used + len(parts[index]) + 1 <= limit:
            kept.add(index)
            used += len(parts[index]) + 1
    return "\n".join(parts[index] for index in sorted(kept))
