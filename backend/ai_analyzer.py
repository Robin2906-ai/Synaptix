import os
import json

from dotenv import load_dotenv
from openai import OpenAI


# ============================================
# 1. LOAD ENVIRONMENT VARIABLES
# ============================================

load_dotenv()

api_key = os.getenv("OPENROUTER_API_KEY")

if not api_key:
    raise ValueError("OPENROUTER_API_KEY not found")


# ============================================
# 2. CONNECT TO OPENROUTER
# ============================================

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=api_key
)


# ============================================
# 3. ANALYZE ARTICLE
# ============================================

def analyze_article(title, description):

    response = client.chat.completions.create(

        # OpenRouter model
        model="openai/gpt-4.1-mini",

        # Maximum output tokens
        max_tokens=1000,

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

        print("\n========== OPENROUTER RESPONSE ==========")
        print(response)
        print("=========================================\n")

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
        print(result)
        print("==================================\n")

        raise ValueError(
            "AI returned invalid JSON"
        )


    # ============================================
    # 7. RETURN ANALYSIS
    # ============================================

    return data