import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

def resolve_project_root(module_file):
    # Preserve the Mac project-root .env convention, but a flat container
    # installation such as /app/openai_config.py has no third parent.
    module_dir = Path(module_file).resolve().parent
    if module_dir.name == "backend" and len(module_dir.parents) >= 2:
        return module_dir.parent.parent
    return module_dir


ROOT_DIR = resolve_project_root(__file__)
ROOT_ENV_PATH = ROOT_DIR / ".env"

DEFAULT_OPENAI_MODEL = "gpt-6-luna"

# Standard OpenAI API USD pricing per 1M tokens.
OPENAI_PRICING_PER_1M = {
    "gpt-6-luna": {
        "input": 0.10,
        "cached_input": 0.01,
        "output": 0.50,
    },
}


def load_project_env():
    """Load the root .env file regardless of the current working directory."""
    if ROOT_ENV_PATH.exists():
        load_dotenv(dotenv_path=ROOT_ENV_PATH)
    else:
        load_dotenv()


load_project_env()


def get_openai_model():
    """Return the configured direct OpenAI model ID."""
    raw_model = os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL).strip()
    model = raw_model.removeprefix("openai/")
    return model or DEFAULT_OPENAI_MODEL


OPENAI_MODEL = get_openai_model()


def get_openai_client(timeout=None):
    """Create a direct OpenAI API client using OPENAI_API_KEY."""
    load_project_env()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY not found")
    # Avoid silent paid request retries; callers decide whether to retry.
    kwargs = {"api_key": api_key, "timeout": timeout if timeout is not None else 60, "max_retries": 0}
    return OpenAI(**kwargs)


def extract_token_usage(response):
    """Extract standard and reasoning/cached token counts from a response."""
    usage = getattr(response, "usage", None)
    data = usage.model_dump() if usage is not None else {}
    prompt_details = data.get("prompt_tokens_details") or {}
    completion_details = data.get("completion_tokens_details") or {}
    return {
        "input": data.get("prompt_tokens"),
        "cached_input": prompt_details.get("cached_tokens"),
        "output": data.get("completion_tokens"),
        "reasoning": completion_details.get("reasoning_tokens"),
        "total": data.get("total_tokens"),
    }


def estimate_cost_usd(
    model,
    prompt_tokens,
    completion_tokens,
    cached_tokens=0,
):
    """Estimate USD cost for supported OpenAI models from token counts."""
    pricing = OPENAI_PRICING_PER_1M.get(model)
    if not pricing or prompt_tokens is None or completion_tokens is None:
        return None
    cached = max(0, min(cached_tokens or 0, prompt_tokens))
    uncached = prompt_tokens - cached
    total = (
        uncached * pricing["input"]
        + cached * pricing["cached_input"]
        + completion_tokens * pricing["output"]
    ) / 1_000_000
    return round(total, 8)
