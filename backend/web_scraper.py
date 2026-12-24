
from web_search import get_client


def scrape_websites(results, batch_size=5):

    extracted = {}

    urls = list(dict.fromkeys(
        item["url"]
        for item in results
        if item.get("url")
    ))

    client = get_client()

    for start in range(0, len(urls), batch_size):

        batch = urls[start:start + batch_size]

        try:

            response = client.extract(urls=batch, timeout=15)

            for item in response.get("results", []):

                extracted[item["url"]] = item.get(
                    "raw_content", ""
                )

        except Exception as error:

            print(f"Extraction error: {type(error).__name__}")

    enriched = []

    for item in results:

        content = extracted.get(item["url"])

        enriched.append({
            **item,
            "content": content or item["content"],
            "extracted": bool(content)
        })

    return enriched
