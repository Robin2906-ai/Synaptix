from transformers import AutoTokenizer


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

CHUNK_SIZE = 200
CHUNK_OVERLAP = 40

_tokenizer = None


def get_tokenizer():
    """Lazily load and cache the chunking tokenizer."""
    global _tokenizer
    if _tokenizer is None:
        _tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    return _tokenizer


def chunk_text(
    text,
    chunk_size=CHUNK_SIZE,
    overlap=CHUNK_OVERLAP
):

    if not text or not text.strip():
        return []

    if not 0 <= overlap < chunk_size <= 254:
        raise ValueError("Invalid chunk configuration")

    tokenizer = get_tokenizer()
    tokens = tokenizer.encode(
        text,
        add_special_tokens=False,
        truncation=False,
        verbose=False
    )

    chunks = []

    start = 0

    while start < len(tokens):

        end = min(
            start + chunk_size,
            len(tokens)
        )

        chunk_tokens = tokens[start:end]

        content = tokenizer.decode(
            chunk_tokens,
            skip_special_tokens=True
        ).strip()

        if content:

            chunks.append({
                "chunk_index": len(chunks),
                "content": content,
                "token_count": len(chunk_tokens)
            })

        if end == len(tokens):
            break

        start = end - overlap

    return chunks


if __name__ == "__main__":

    text = """
    NVIDIA develops graphics processing units
    and artificial intelligence accelerators.

    Its GPUs are widely used for training
    large language models.

    AMD and Intel compete with NVIDIA in
    the semiconductor industry.
    """

    chunks = chunk_text(text)

    for chunk in chunks:

        print(
            f"\nChunk: {chunk['chunk_index']}"
        )

        print(
            f"Tokens: {chunk['token_count']}"
        )

        print(chunk["content"])
