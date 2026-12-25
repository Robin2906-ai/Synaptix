"""Small NDJSON transport protocol with no persistent messages or automatic retry."""
import json


def event(kind, **payload):
    return json.dumps({"type": kind, **payload}, ensure_ascii=False) + "\n"


def stream_events(question, *, prepare, generate, cite):
    upstream = None
    try:
        yield event("status", stage="researching")
        sources, config, _ = prepare(question)
        yield event("status", stage="generating")
        parts = []
        upstream = generate(question, sources, config)
        for text in upstream:
            if isinstance(text, str) and text:
                parts.append(text)
                yield event("delta", text=text)
        answer = "".join(parts)
        if not answer.strip():
            raise ValueError("Empty response.")
        yield event("done", answer=answer, sources=cite(answer, sources))
    except Exception as error:
        print(f"CHAT STREAM ERROR: {type(error).__name__}")
        yield event("error", message="Unable to finish the answer. Please retry.")
    finally:
        if upstream is not None:
            close = getattr(upstream, "close", None)
            if close is not None:
                close()
