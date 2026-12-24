"""Disposable CI browser checks. Uses synthetic articles and intercepts all paid calls.

Run only against the seeded localhost container test stack.
"""
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:3000"
TITLE = "Synaptix fixture: Aurora processor"
OTHER = "Synaptix fixture: Cedar network"
KEY = "disposable-browser-fixture-not-a-provider-key"
MARKER = "Synthetic browser answer."
QUESTION = "What does this synthetic processor do?"


def exercise(browser, options, name):
    context = browser.new_context(**options)
    page = context.new_page()
    page.set_default_timeout(12000)
    mock_calls = []

    def intercept(route):
        request = route.request
        url = urlsplit(request.url)
        if url.scheme != "http" or url.netloc != "127.0.0.1:3000":
            route.abort()
        elif url.path.startswith("/api/chat"):
            # Never allow an actual provider call from this test.
            assert request.headers.get("authorization") == "Bearer " + KEY
            assert TITLE in request.post_data_json["question"]
            mock_calls.append(1)
            route.fulfill(status=200, json={"answer": [
                "**" + MARKER + "** [Article 1]",
                [{"number": 1, "article_id": 1, "title": TITLE, "source": "CI fixture",
                  "url": "https://example.invalid/aurora", "category": "Semiconductors", "distance": 0.1}],
            ]})
        else:
            route.continue_()

    try:
        page.route("**/*", intercept)
        page.goto(BASE, wait_until="domcontentloaded")
        expect(page.get_by_role("button", name=TITLE, exact=True)).to_be_visible(timeout=30000)
        expect(page.get_by_role("button", name=OTHER, exact=True)).to_be_visible()
        expect(page.locator(".feed-freshness")).to_contain_text("Automatic source refresh is not running.")

        # Search uses the real database and a real frontend preview.
        page.get_by_role("textbox", name="Search news").fill("Aurora processor")
        expect(page.locator(".article-preview").get_by_role("heading", name=TITLE)).to_be_visible()
        expect(page.get_by_role("button", name=OTHER, exact=True)).to_have_count(0)
        page.locator(".article-preview").get_by_role("button", name="Open story").click()
        expect(page.locator(".reader").get_by_role("heading", name=TITLE)).to_be_visible()
        page.locator(".reader").get_by_role("button", name="♡ Save", exact=True).click()
        expect(page.locator(".reader").get_by_role("button", name="♥ Saved", exact=True)).to_be_visible()

        # Exercise contextual chat and a rendered citation, using a local mock.
        page.get_by_role("button", name="Ask AI about this story", exact=False).click()
        expect(page.get_by_label("Referenced article").get_by_role("heading", name=TITLE)).to_be_visible()
        page.locator("#beta-access-key").fill(KEY)
        page.get_by_placeholder("Ask a technology question...").fill(QUESTION)
        page.get_by_role("button", name="Send question").click()
        expect(page.locator(".message.assistant b").filter(has_text=MARKER)).to_be_visible()
        expect(page.locator(".source-list").get_by_role("button", name=TITLE, exact=False)).to_be_visible()
        assert len(mock_calls) == 1

        # No conversation or invitation key written into browser storage.
        assert page.evaluate("""([key, question, answer]) => {
            const values = JSON.stringify({...localStorage, ...sessionStorage});
            return ![key, question, answer].some(value => values.includes(value));
        }""", [KEY, QUESTION, MARKER])
        page.get_by_role("button", name="New chat", exact=False).click()
        expect(page.locator(".message")).to_have_count(0)

        button = page.get_by_role("button", name="Theme: system. Change theme")
        button.click()
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        page.get_by_role("button", name="Theme: light. Change theme").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")

        page.reload(wait_until="domcontentloaded")
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        nav = page.locator(".mobile-nav" if name == "mobile" else ".sidebar")
        nav.get_by_role("button", name="Saved", exact=False).click()
        expect(page.get_by_role("button", name=TITLE, exact=True)).to_be_visible()
        nav.get_by_role("button", name="AI Assistant", exact=False).click()
        expect(page.locator("#beta-access-key")).to_have_value("")
        expect(page.locator(".message")).to_have_count(0)

        # The mobile layout must not overflow horizontally.
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        print(f"{name}: feed, real search, preview, reader, bookmark, mocked chat/citation, theme, transient privacy passed")
    finally:
        context.close()


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            exercise(browser, {"viewport": {"width": 1440, "height": 900}}, "desktop")
            exercise(browser, {k: v for k, v in p.devices["iPhone 13"].items() if k != "default_browser_type"}, "mobile")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
