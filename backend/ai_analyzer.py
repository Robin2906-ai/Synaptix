import json

from openai_config import OPENAI_MODEL, get_openai_client


# ============================================
# 1. CONNECT TO OPENAI
# ============================================

client = None
MODEL = OPENAI_MODEL


def _get_client():
    global client
    if client is None:
        client = get_openai_client()
    return client


# ============================================
# 3. ANALYZE ARTICLE
# ============================================

def analyze_article(title, description):

    response = _get_client().chat.completions.create(
        store=False,

        # OpenAI model
        model=MODEL,

        # Maximum output tokens
        max_completion_tokens=1000,
        reasoning_effort="low",
        response_format={"type": "json_object"},

        messages=[
            {
                "role": "system",

                "content": """
You are an expert technology news analyst.

Your job is to analyze technology news articles.

Return ONLY valid JSON.

Use exactly this structure:

{
    "is_tech": true,
    "category": "Artificial Intelligence",
    "companies": ["NVIDIA"],
    "technologies": ["AI", "GPU"],
    "importance": 9,
    "summary": "Short factual summary",
    "beginner_explanation": "Simple explanation for a technology fresher",
    "why_it_matters": "Explain why this news matters"
}

Rules:

1. is_tech must be true or false.

2. category must describe the main technology category.

Examples:
Artificial Intelligence
Cybersecurity
Cloud Computing
Semiconductors
Robotics
Programming
Data Science
Consumer Technology
Space Technology
Web Development
FinTech

3. companies must be an array of company names.

4. technologies must be an array of technologies.

5. importance must be an integer from 1 to 10.

6. summary must be short and factual.

7. beginner_explanation must explain the news
   in simple language for someone who is new to technology.

8. why_it_matters must explain the importance
   and possible impact of the news.

9. Do not invent facts that are not supported
   by the article.

10. Return ONLY JSON.

11. Do not use markdown.

12. Do not put ``` around the JSON.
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
            }
        ]
    )


    # ============================================
    # 4. GET AI RESPONSE
    # ============================================

    result = response.choices[0].message.content


    # ============================================
    # 5. CHECK RESPONSE
    # ============================================

    if not result:

        print("\n========== OPENAI EMPTY RESPONSE ==========")

        raise ValueError(
            "AI returned an empty response"
        )


    # ============================================
    # 6. CONVERT JSON STRING TO PYTHON DICTIONARY
    # ============================================

    try:

        data = json.loads(result)

    except json.JSONDecodeError:

        print("\n========== INVALID JSON ==========")

        raise ValueError(
            "AI returned invalid JSON"
        )


    # ============================================
    # 7. RETURN ANALYSIS
    # ============================================

    return data