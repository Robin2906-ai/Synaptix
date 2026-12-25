
import os
from tavily import TavilyClient

from openai_config import load_project_env
from source_validation import clean_web_result

load_project_env()


def get_client():
    load_project_env()
    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
        raise ValueError("TAVILY_API_KEY not found")

    return TavilyClient(api_key=api_key)


def search_web(query, max_results=10):

    print("Searching web...")

    response = get_client().search(
        query=query,
        search_depth="advanced",
        timeout=15,
        max_results=max_results,
        include_answer=False,
        include_raw_content=False
    )

    results = []

    for item in response.get("results", []) or []:
        cleaned = clean_web_result(item)
        if cleaned is not None:
            results.append(cleaned)

    return results


if __name__ == "__main__":

    question = input("Enter search query: ")

    results = search_web(question)

    for index, result in enumerate(results, start=1):

        print(f"\nSOURCE {index}")
        print(result["title"])
        print(result["url"])
        print(result["content"])
