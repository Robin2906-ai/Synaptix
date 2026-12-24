
from web_search import get_client
from source_validation import clean_web_result


def scrape_websites(results, batch_size=5):

    extracted = {}
    results = [cleaned for item in results if (cleaned := clean_web_result(item)) is not None]
    if not results:
        return []
    if type(batch_size) is not int or not 1 <= batch_size <= 5:
        raise ValueError("Invalid extraction batch size")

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

            for item in response.get("results", []) or []:
                if not isinstance(item, dict) or item.get("url") not in batch:
                    continue
                raw = item.get("raw_content")
                if isinstance(raw, str):
                    extracted[item["url"]] = raw[:16000]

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
