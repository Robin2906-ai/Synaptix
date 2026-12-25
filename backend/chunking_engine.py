
from transformers import AutoTokenizer
from threading import Lock

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

CHUNK_SIZE = 200
CHUNK_OVERLAP = 40

_tokenizer = None
_tokenizer_lock = Lock()


def get_tokenizer():
    global _tokenizer

    if _tokenizer is None:
        with _tokenizer_lock:
            if _tokenizer is None:
                _tokenizer = AutoTokenizer.from_pretrained(
                    MODEL_NAME,
                    use_fast=True
                )

    return _tokenizer


def chunk_text(
    text,
    chunk_size=CHUNK_SIZE,
    overlap=CHUNK_OVERLAP
):
    if not isinstance(text, str):
        raise TypeError("Content must be a string.")

    if not 0 <= overlap < chunk_size <= 254:
        raise ValueError("Invalid chunk configuration.")

    if not text.strip():
        return []

    tokenizer = get_tokenizer()

    encoded = tokenizer(
        text,
        add_special_tokens=False,
        truncation=False,
        return_offsets_mapping=True,
        verbose=False
    )

    offsets = encoded["offset_mapping"]

    chunks = []
    start = 0

    while start < len(offsets):

        end = min(
            start + chunk_size,
            len(offsets)
        )

        while end > start:

            char_start = offsets[start][0]
            char_end = offsets[end - 1][1]

            content = text[
                char_start:char_end
            ].strip()

            token_count = len(
                tokenizer.encode(
                    content,
                    add_special_tokens=False,
                    truncation=False,
                    verbose=False
                )
            )

            if token_count <= chunk_size:
                break

            end -= 1

        if end == start:
            raise ValueError(
                "Unable to fit token window."
            )

        if content and token_count:

            chunks.append({
                "chunk_index": len(chunks),
                "content": content,
                "token_count": token_count
            })

        if end == len(offsets):
            break

        start = max(
            start + 1,
            end - overlap
        )

    return chunks


if __name__ == "__main__":

    text = """
NVIDIA develops GPUs for AI workloads.

CUDA supports parallel computing using C++.

GPT-6 Luna can use retrieved technical context.
"""

    chunks = chunk_text(text)

    for chunk in chunks:

        print(f"\nChunk: {chunk['chunk_index']}")
        print(f"Tokens: {chunk['token_count']}")
        print(chunk["content"])
