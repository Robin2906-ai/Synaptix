import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from openai_config import OPENAI_MODEL, get_openai_client


def main():
    client = get_openai_client()
    model = OPENAI_MODEL

    title = "NVIDIA announces a new AI chip for data centers"
    description = """
NVIDIA has announced a new artificial intelligence processor
designed to improve the performance of AI workloads in data centers.
The company says the chip will provide better performance and
energy efficiency for modern AI applications.
"""

    response = client.chat.completions.create(
        store=False,
        model=model,
        max_completion_tokens=500,
        reasoning_effort="low",
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": """
You are an expert technology news analyst.

Analyze the technology news article provided by the user.

Return ONLY valid JSON.

The JSON must contain:

{
    "is_tech": true or false,
    "category": "main technology category",
    "companies": ["company names"],
    "technologies": ["technology names"],
    "importance": number from 1 to 10,
    "summary": "short summary",
    "beginner_explanation": "explain the news for a technology fresher",
    "why_it_matters": "explain why this news matters"
}

Do not add markdown.
Do not add explanations outside the JSON.
"""
            },
            {
                "role": "user",
                "content": f"""
Title:
{title}

Description:
{description}
"""
            },
        ],
    )

    result = response.choices[0].message.content
    print("\nAI RESPONSE:\n")
    print(result)


if __name__ == "__main__":
    main()
