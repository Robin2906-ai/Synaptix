"""Disposable CI browser checks. Uses synthetic articles and intercepts all paid calls.

Run only against the seeded localhost container test stack.
"""
import struct
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:3000"
TITLE = "Synaptix fixture: Aurora processor"
OTHER = "Synaptix fixture: Cedar network"
KEY = "disposable-browser-fixture-not-a-provider-key"
MARKER = "Synthetic browser answer."
QUOTE = "The Aurora part was measured at 27.3 watts in the synthetic test."
QUESTION = "What does this synthetic processor do?"


def exercise(browser, options, name):
    context = browser.new_context(**options)
    page = context.new_page()
    page.set_default_timeout(12000)
    mock_calls = []
    progress_seen = []
    skeleton_seen = []
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.dismiss())

    def intercept(route):
        request = route.request
        url = urlsplit(request.url)
        if url.path == "/api/wire":
            route.fulfill(status=200, json={"headlines":[]})
        elif url.scheme != "http" or url.netloc != "127.0.0.1:3000":
            route.abort()
        elif url.path.startswith("/api/articles/") and url.path.endswith("/original"):
            route.fulfill(status=200, json={"publisher":"CI fixture", "excerpt":"A passage from the publisher."})
        elif url.path.startswith("/api/chat"):
            # Never allow an actual provider call from this test.
            assert request.headers.get("authorization") == "Bearer " + KEY
            assert TITLE in request.post_data_json["question"]
            mock_calls.append(1)
            # Generation is really in flight: progress is indeterminate.
            expect(page.get_by_role("progressbar", name="Generating response")).to_be_visible(timeout=5000)
            progress_seen.append(1)
            route.fulfill(status=200, json={"answer": [
                "**" + MARKER + "** [Article 1]\n\n"
                r"**`cbrt`** gives \(f(x_1) \le f(x_2)\)." "\n\n"
                r"\[\sqrt[3]{8}=2 \times 1\]",
                [{"number": 1, "article_id": 1, "title": TITLE, "source": "CI fixture",
                  "url": "https://example.invalid/aurora", "category": "Semiconductors", "distance": 0.1, "quote": QUOTE}],
            ]})
        elif url.path == "/api/articles" and not skeleton_seen:
            # At the first news request the shimmer must be visible, not a
            # fabricated progress delay after the data arrives.
            expect(page.locator(".skeleton-handoff")).to_be_visible(timeout=5000)
            skeleton_seen.append(1)
            route.continue_()
        else:
            route.continue_()

    try:
        page.route("**/*", intercept)
        page.add_init_script("""if (!sessionStorage.getItem('fixture-boot')) {
          sessionStorage.setItem('fixture-boot','1');
          localStorage.setItem('synaptix-bookmarks','malformed fixture');
          localStorage.setItem('synaptix-theme','dark');
        }""")
        page.goto(BASE, wait_until="domcontentloaded")
        expect(page.get_by_role("button", name=TITLE, exact=True)).to_be_visible(timeout=30000)
        expect(page.get_by_role("button", name=OTHER, exact=True)).to_be_visible()
        expect(page.locator(".feed-freshness")).to_contain_text("Automatic source refresh is not running.")

        # Initial theme must restore despite malformed bookmark storage.
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        expect(page.locator(".skeleton-handoff")).to_have_count(0)
        assert skeleton_seen
        assert page.locator("body").evaluate("(el) => getComputedStyle(el).backgroundColor") == "rgb(11, 11, 12)"
        # Accessible direct appearance choices, OS following, reload persistence.
        page.get_by_role("button", name="Appearance: dark").click()
        menu = page.locator("#appearance-panel")
        expect(menu).to_be_visible()
        assert menu.evaluate("(el) => {const r=el.getBoundingClientRect();return r.left>=0 && r.right<=innerWidth+1;}")
        page.emulate_media(color_scheme="dark")
        menu.get_by_role("button", name="☀ Light").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        assert page.locator("body").evaluate("(el) => getComputedStyle(el).backgroundColor") == "rgb(250, 249, 246)"
        menu.get_by_role("button", name="Follow system").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        page.emulate_media(color_scheme="light")
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        menu.get_by_role("button", name="☾ Dark").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        page.keyboard.press("Escape")
        expect(menu).to_have_count(0)
        if name == "desktop":
            magnetic = page.get_by_role("button", name="Ask Synaptix AI Assistant", exact=False)
            target = magnetic.locator("..")
            target.scroll_into_view_if_needed()
            rect = target.bounding_box()
            assert rect
            # Hover waits for layout stability and the pointer event is checked
            # after React has had a chance to deliver it.
            target.hover(position={"x": int(rect["width"]*.8), "y": int(rect["height"]/2)})
            page.wait_for_function("(el) => parseFloat(el.style.getPropertyValue('--mag-x')) > 0", arg=magnetic.element_handle(), timeout=5000)
            page.mouse.move(2, 2)
            page.wait_for_function("(el) => el.style.getPropertyValue('--mag-x')==='0px'", arg=magnetic.element_handle(), timeout=5000)
        # The masthead metrics are driven by the indexed fixture, not simulated activity.
        coverage = page.get_by_role("region", name="Indexed coverage")
        expect(coverage).to_be_visible()
        hub = coverage.get_by_role("button", name="2 loaded stories, explore coverage")
        expect(hub).to_be_visible()
        if name == "desktop":
            trend = coverage.get_by_role("slider")
            trend.press("Home")
            expect(trend).to_have_attribute("aria-valuenow", "0")
            trend.press("End")
            expect(trend).to_have_attribute("aria-valuenow", "23")
        hub.click()
        expect(page.get_by_role("heading", name="Explore", exact=True)).to_be_visible()
        expect(page.locator(".category-tabs").get_by_role("button", name="All", exact=True)).to_have_attribute("aria-pressed", "true")
        expect(page.get_by_role("button", name=TITLE, exact=True)).to_be_visible()
        expect(page.get_by_role("button", name=OTHER, exact=True)).to_be_visible()
        page.locator(".mobile-nav" if name == "mobile" else ".magazine-nav").get_by_role("button", name="Home", exact=False).click()
        expect(coverage).to_be_visible()
        # Coverage charts belong to Explore, not the front page.
        expect(page.locator(".coverage-meter")).to_have_count(0)
        if name == "desktop":
            page.locator(".magazine-nav").get_by_role("button", name="Explore", exact=True).click()
            expect(page.locator(".coverage-meter i").first).to_be_visible()
            assert page.locator(".coverage-meter i").first.evaluate("(el) => el.style.width") == "100%"
            page.locator(".magazine-nav").get_by_role("button", name="Home", exact=True).click()
        # The 60-second edition shows every top story and then ends.
        posters = page.locator(".poster-headline")
        expect(posters).to_have_count(2)
        quick = page.get_by_role("button", name="60-second edition", exact=True)
        quick.click()
        edition = page.get_by_role("dialog", name="60-second edition")
        shown = []
        for step in ("1 of 2", "2 of 2"):
            expect(edition.get_by_role("status")).to_have_text(step)
            shown.append(edition.get_by_role("heading").inner_text())
            edition.get_by_role("button", name="Next story").click()
        assert sorted(shown) == sorted([TITLE, OTHER]), shown
        expect(edition.get_by_role("heading", name="You’re caught up")).to_be_visible()
        expect(edition.get_by_role("button", name="Next story")).to_be_disabled()
        edition.get_by_role("button", name="Start again").click()
        expect(edition.get_by_role("status")).to_have_text("1 of 2")
        page.keyboard.press("ArrowRight")
        expect(edition.get_by_role("status")).to_have_text("2 of 2")
        page.keyboard.press("Escape")
        expect(edition).to_have_count(0)
        expect(quick).to_be_focused()
        # A story opened from it closes it.
        quick.click()
        edition.get_by_role("button", name="Read the story").click()
        expect(page.locator(".reader").get_by_role("heading", name=shown[0])).to_be_visible()
        expect(edition).to_have_count(0)
        page.get_by_role("button", name="Back to feed", exact=False).click()
        expect(coverage).to_be_visible()
        page.get_by_role("button", name=OTHER, exact=True).click()
        expect(page.locator(".reader")).to_be_visible()
        expect(page.locator(".reader .card-meta")).to_contain_text("sec read")
        # The poster is a real picture, drawn here from our own artwork.
        page.get_by_role("button", name="Make a poster").click()
        maker = page.get_by_role("dialog", name="Story poster")
        expect(maker.locator("canvas")).to_have_attribute("data-ready", "true")
        with page.expect_download() as download:
            maker.get_by_role("button", name="Save picture").click()
        assert download.value.suggested_filename == "synaptix-synaptix-fixture-cedar-network.png"
        with open(download.value.path(), "rb") as picture:
            header = picture.read(24)
        assert header[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", header[16:24]) == (1080, 1350)
        page.keyboard.press("Escape")
        expect(maker).to_have_count(0)
        # Every story has its own address, and Back and Forward follow it.
        story = page.url
        assert "/story/" in story
        expect(page).to_have_title(OTHER + " — Synaptix")
        page.go_back()
        expect(coverage).to_be_visible()
        assert page.url == BASE + "/"
        page.go_forward()
        expect(page.locator(".reader").get_by_role("heading", name=OTHER)).to_be_visible()
        assert page.url == story
        # Opened directly, the story arrives in the HTML, for sharing and search.
        shared = context.request.get(story)
        assert shared.status == 200 and "An example network." in shared.text()
        assert "<title>" + OTHER in shared.text()
        assert context.request.get(BASE + "/story/999999").status == 404
        for path, heading in (("/privacy", "Privacy"), ("/terms", "Terms of use")):
            assert "<h1>" + heading in context.request.get(BASE + path).text()
        assert "Disallow: /" in context.request.get(BASE + "/robots.txt").text()
        visitor = context.new_page()
        visitor.route("**/api/wire", lambda route: route.fulfill(status=200, json={"headlines":[]}))
        visitor.on("pageerror", lambda error: page_errors.append(str(error)))
        visitor.goto(story, wait_until="domcontentloaded")
        expect(visitor.locator(".reader").get_by_role("heading", name=OTHER)).to_be_visible()
        visitor.get_by_role("button", name="Back to feed", exact=False).click()
        expect(visitor.get_by_role("region", name="Indexed coverage")).to_be_visible()
        assert visitor.url == BASE + "/"
        visitor.close()
        # The reading level swaps the main text, and is remembered.
        body = page.locator(".reader-section").first
        expect(body).to_contain_text("The big picture")
        page.get_by_role("group", name="Reading level").get_by_role("button", name="Simple").click()
        expect(body).to_contain_text("Explained simply")
        expect(body).to_contain_text("An example network.")
        later = context.new_page()
        later.route("**/api/wire", lambda route: route.fulfill(status=200, json={"headlines":[]}))
        later.goto(story, wait_until="domcontentloaded")
        expect(later.locator(".reader-section").first).to_contain_text("Explained simply")
        later.close()
        page.get_by_role("group", name="Reading level").get_by_role("button", name="Standard").click()
        expect(body).to_contain_text("The big picture")
        original = page.get_by_role("region", name="Original source", exact=True)
        expect(original.locator("a")).to_have_attribute("href", "https://example.invalid/cedar")
        original.get_by_role("button", name="Fetch original excerpt").click()
        expect(original.locator("blockquote")).to_contain_text("A passage from the publisher.")
        page.get_by_role("button", name="Watch ·", exact=False).click()
        clip = page.get_by_role("dialog", name="Video briefing")
        clip.get_by_role("button", name="Pause", exact=True).click()
        clip.get_by_role("button", name="Next scene").click()
        expect(clip.locator("canvas")).to_be_visible()
        page.keyboard.press("Escape")
        expect(clip).not_to_be_visible()
        page.get_by_role("button", name="Back to feed", exact=False).click()
        expect(coverage).to_be_visible()
        # The desktop coverage rail opens the same category in Explore.
        if name == "desktop":
            page.locator(".magazine-nav").get_by_role("button", name="Explore", exact=True).click()
            page.get_by_role("button", name="Browse Semiconductors, 1 loaded stories").click()
            expect(page.locator(".category-tabs").get_by_role("button", name="Semiconductors", exact=True)).to_have_attribute("aria-pressed", "true")
            expect(page.get_by_role("button", name=TITLE, exact=True)).to_be_visible()
            expect(page.get_by_role("button", name=OTHER, exact=True)).to_have_count(0)
            page.locator(".magazine-nav").get_by_role("button", name="Home", exact=True).click()
            expect(coverage).to_be_visible()
        # Category pill settles onto the actual active category.
        category = page.locator(".category-tabs").get_by_role("button", name="Semiconductors", exact=True)
        category.click()
        expect(category).to_have_attribute("aria-pressed", "true")
        expect(page.get_by_role("button", name=OTHER, exact=True)).to_have_count(0)
        page.wait_for_timeout(450)
        assert category.evaluate("(b) => Math.abs(b.getBoundingClientRect().left-b.parentElement.querySelector('.tab-pill').getBoundingClientRect().left)<2")
        page.locator(".category-tabs").get_by_role("button", name="All", exact=True).click()
        expect(posters).to_have_count(2)
        cover = page.locator(".poster-cover")
        cover.get_by_role("button", name="Bookmark article").click()
        expect(cover.locator(".liquid-heart")).to_have_attribute("data-active", "true")
        cover.get_by_role("button", name="Remove bookmark").click()
        expect(cover.locator(".liquid-heart")).to_have_attribute("data-active", "false")
        # Wide pages share the same side columns, including an empty collection.
        nav = page.locator(".mobile-nav" if name == "mobile" else ".magazine-nav")
        shortcuts = page.locator(".headline-rail")

        def check_columns():
            if name == "mobile":
                expect(shortcuts).to_be_hidden()
            else:
                for width in (1920, 1440):
                    page.set_viewport_size({"width": width, "height": 900})
                    expect(shortcuts).to_be_visible()
                    left, center, right = [page.locator(selector).bounding_box() for selector in
                                           (".headline-rail", ".dashboard > :is(.company-grid, .feed)", ".dashboard > .right-rail")]
                    assert left["x"] < width * .09 and right["x"] + right["width"] > width * .91
                    assert left["x"] + left["width"] < center["x"]
                    assert center["x"] + center["width"] < right["x"]
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")

        nav.get_by_role("button", name="Saved", exact=True).click()
        expect(page.get_by_role("heading", name="Save stories for later")).to_be_visible()
        check_columns()
        page.get_by_role("button", name="Explore stories", exact=True).click()
        expect(page.get_by_role("button", name=TITLE, exact=True)).to_be_visible()
        expect(page.get_by_role("heading", name="Top covered topics", exact=True)).to_be_visible()
        check_columns()
        nav.get_by_role("button", name="Companies", exact=True).click()
        expect(page.locator(".company-card")).to_have_count(2)
        check_columns()
        if name == "desktop":
            shortcuts.get_by_role("button", name="Impact", exact=True).click()
            expect(shortcuts.locator("li").first).to_contain_text("8/10")
        page.locator(".company-card").filter(has_text="Aurora").click()
        expect(page.get_by_role("button", name=TITLE, exact=True)).to_be_visible()
        expect(page.get_by_role("button", name=OTHER, exact=True)).to_have_count(0)
        nav.get_by_role("button", name="Home", exact=True).click()
        expect(page.locator(".poster-cover")).to_be_visible()
        # Search really expands and still uses the database.
        search_field = page.locator(".global-search")
        old_width = search_field.bounding_box()["width"]
        page.keyboard.press("/")
        expect(page.get_by_role("textbox", name="Search news")).to_be_focused()
        page.wait_for_timeout(420)
        if name == "desktop":
            assert search_field.bounding_box()["width"] > old_width + 5
        page.get_by_role("textbox", name="Search news").fill("Aurora processor")
        expect(page.locator(".article-preview").get_by_role("heading", name=TITLE)).to_be_visible()
        expect(page.get_by_role("button", name=OTHER, exact=True)).to_have_count(0)
        expect(page.get_by_role("button", name=TITLE, exact=True)).to_have_attribute("aria-pressed", "true")
        panel = page.get_by_role("complementary", name="Search preview")
        check_columns()
        if name == "desktop":
            expect(shortcuts.locator("li")).to_have_count(1)
            expect(shortcuts.locator("li")).to_contain_text(TITLE)
        # The preview also contains a nested reading-speed disclosure.
        panel.get_by_text("Story preview", exact=True).click()
        expect(panel.get_by_role("heading", name=TITLE)).not_to_be_visible()
        page.get_by_role("button", name=TITLE, exact=True).click()
        expect(panel.get_by_role("heading", name=TITLE)).to_be_visible()
        panel.get_by_role("button", name="Open story").click()
        expect(page.locator(".reader").get_by_role("heading", name=TITLE)).to_be_visible()
        page.locator(".reader").get_by_role("button", name="♡ Save", exact=True).click()
        expect(page.locator(".reader").get_by_role("button", name="♥ Saved", exact=True)).to_be_visible()
        page.locator(".reader .reading-speed summary").click()
        speed = page.locator(".reader").get_by_role("slider", name="Reading speed")
        speed.focus()
        page.keyboard.press("End")
        expect(speed).to_have_value("1.5")
        expect(page.locator(".reader .velocity-bubble")).to_have_text("1.5×")

        # Exercise contextual chat and a rendered citation, using a local mock.
        page.get_by_role("button", name="Ask AI about this story", exact=False).click()
        reference = page.get_by_label("Referenced article")
        expect(page.locator(".context-bar")).to_contain_text(TITLE)
        if name == "desktop":
            expect(reference.get_by_role("heading", name=TITLE)).to_be_visible()
        else:
            expect(reference).to_be_hidden()
            expect(page.get_by_placeholder("Ask a technology question...")).to_be_in_viewport()
        page.locator("#beta-access-key").fill(KEY)
        page.get_by_placeholder("Ask a technology question...").fill(QUESTION)
        page.get_by_role("button", name="Send question").click()
        answer = page.locator(".message.assistant .answer-markdown")
        expect(answer.locator(".answer-equation math")).to_have_count(2)
        expect(answer.locator("math msub")).to_have_count(2)
        expect(answer.locator(".block-math math mroot")).to_have_count(1)
        expect(answer.locator("b code")).to_have_text("cbrt")
        expect(page.locator(".message.assistant b").filter(has_text=MARKER)).to_be_visible()
        expect(page.locator(".source-list").get_by_role("button", name=TITLE, exact=False)).to_be_visible()
        # The sentence behind the answer is shown, with a link to where it came from.
        proof = page.locator(".proof")
        expect(proof.locator("mark")).to_have_text(QUOTE)
        expect(proof.get_by_role("link")).to_have_attribute("href", "https://example.invalid/aurora")
        expect(page.locator(".answer-lead")).to_contain_text(MARKER)
        assert len(mock_calls) == 1 and progress_seen
        if name == "mobile":
            # An answer keeps the chat in view; choosing a source opens its story.
            expect(reference).to_be_hidden()
            page.locator(".source-list").get_by_role("button", name=TITLE, exact=False).click()
            expect(reference.get_by_role("heading", name=TITLE)).to_be_in_viewport()
        expect(page.get_by_role("progressbar", name="Generating response")).to_have_count(0)

        # Only the completed conversation survives reload. Credentials stay in memory.
        assert page.evaluate("""([key, question, answer]) => {
            const values = JSON.stringify({...localStorage, ...sessionStorage});
            const pair = JSON.parse(localStorage.getItem('synaptix-chats-v2'))[0].messages;
            const remaining = pair[0].expires - Date.now();
            return !values.includes(key) && pair.length === 2 && pair[0].content === question
              && pair[1].content.includes(answer) && pair[1].expires === pair[0].expires
              && remaining > 86300000 && remaining <= 86400000;
        }""", [KEY, QUESTION, MARKER])
        page.reload(wait_until="domcontentloaded")
        page.get_by_role("button", name="AI Assistant", exact=False).click()
        expect(page.locator(".message.assistant b").filter(has_text=MARKER)).to_be_visible()
        expect(proof.locator("mark")).to_have_text(QUOTE)
        expect(page.locator("#beta-access-key")).to_have_value("")
        # Simulate missed cross-tab events while a page was suspended.
        history = page.evaluate("""() => {
            const saved = localStorage.getItem('synaptix-chats-v2');
            localStorage.removeItem('synaptix-chats-v2');
            window.dispatchEvent(new Event('pageshow'));
            return saved;
        }""")
        expect(page.locator(".message")).to_have_count(0)
        page.evaluate("""saved => {
            localStorage.setItem('synaptix-chats-v2', saved);
            window.dispatchEvent(new Event('pageshow'));
        }""", history)
        expect(page.locator(".message.assistant b").filter(has_text=MARKER)).to_be_visible()
        assert len(mock_calls) == 1
        # A new chat leaves the last one in the list, and opening it again shows it.
        chats = page.get_by_role("navigation", name="Your chats")
        page.get_by_role("button", name="New chat", exact=False).click()
        expect(page.locator(".message")).to_have_count(0)
        assert page.evaluate("JSON.parse(localStorage.getItem('synaptix-chats-v2')).length") == 1
        if name == "mobile":
            chats.get_by_role("button", name="Your chats (1)").click()
        chats.locator(".chat-open").click()
        expect(page.locator(".message")).to_have_count(2)
        if name == "mobile":
            chats.get_by_role("button", name="Your chats (1)").click()
        chats.get_by_role("button", name="Delete chat:", exact=False).click()
        expect(page.locator(".message")).to_have_count(0)
        expect(chats).to_have_count(0)
        assert page.evaluate("localStorage.getItem('synaptix-chats-v2')") is None

        page.reload(wait_until="domcontentloaded")
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        nav = page.locator(".mobile-nav" if name == "mobile" else ".magazine-nav")
        nav.get_by_role("button", name="Saved", exact=False).click()
        expect(page.get_by_role("button", name=TITLE, exact=True)).to_be_visible()
        check_columns()
        if name == "desktop":
            expect(shortcuts.locator("li")).to_have_count(1)
            expect(shortcuts.locator("li")).to_contain_text(TITLE)
        page.get_by_role("button", name="AI Assistant", exact=False).click()
        expect(page.locator("#beta-access-key")).to_have_value("")
        expect(page.locator(".message")).to_have_count(0)

        # Reduced motion leaves all controls functional, without animation.
        page.emulate_media(reduced_motion="reduce")
        page.get_by_role("button", name="Appearance: dark").click()
        expect(page.locator("#appearance-panel")).to_be_visible()
        assert page.locator("#appearance-panel").evaluate("(el) => getComputedStyle(el).animationName") == "none"
        page.get_by_role("button", name="☀ Light").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        page.keyboard.press("Escape")
        # The mobile layout must not overflow horizontally.
        assert not page_errors, "Unexpected browser runtime error"
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        print(f"{name}: feed, real search, preview, reader, bookmark, mocked chat/citation, theme/system/reload, editorial navigation and motion controls, reduced motion and transient privacy passed")
    finally:
        context.close()


def exercise_reel(browser, options, name):
    """Use a deterministic overflowing feed, with no paid calls."""
    context = browser.new_context(**options)
    page = context.new_page()
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    fixture = [
        {"id": 100 + i, "title": f"Reel fixture {i}", "source": "Synthetic reel",
         "url": f"https://example.invalid/reel-{i}",
         "category": ("Technology", "Programming", "Artificial Intelligence", "Semiconductors", "Space Technology", "Programming", "Consumer Technology", "Technology")[i],
         "companies": [], "technologies": [], "importance": 9 if i == 2 else 5,
         "ai_summary": "Synthetic news summary.", "beginner_explanation": "Synthetic explanation.",
         "why_it_matters": "Synthetic impact.", "published_at": f"2026-12-24T{10+i:02d}:00:00Z",
         "image_url": "https://cdn.arstechnica.net/publisher-fixture.png" if i == 7 else None}
        for i in range(8)
    ]
    fixture[0]["title"] = (
        "A closer look at how long technology headlines travel across narrow screens "
        "without cutting off the final words before the publisher name"
    )

    def intercept(route):
        url = urlsplit(route.request.url)
        if route.request.url == "https://cdn.arstechnica.net/publisher-fixture.png":
            import zlib
            def chunk(kind, data):
                return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
            fixture_png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"\x00\x22\x88\xaa")) + chunk(b"IEND", b"")
            route.fulfill(status=200, content_type="image/png", body=fixture_png)
        elif url.scheme != "http" or url.netloc != "127.0.0.1:3000" or url.path.startswith("/api/chat"):
            route.abort()
        elif url.path == "/api/wire":
            route.fulfill(status=200, json={"headlines":[]})
        elif url.path == "/api/articles":
            route.fulfill(status=200, json={"count": len(fixture), "articles": fixture})
        elif url.path == "/api/articles/search":
            # Explore uses search even for an empty query. Keep this reel
            # scenario separate from the real database tests in exercise().
            assert route.request.method == "POST"
            assert route.request.post_data_json["query"] == ""
            route.fulfill(status=200, json={
                "count": len(fixture), "articles": fixture[::-1], "has_more": False,
            })
        else:
            route.continue_()

    try:
        page.route("**/*", intercept)
        page.emulate_media(reduced_motion="no-preference")
        page.goto(BASE, wait_until="domcontentloaded")
        reel = page.get_by_role("region", name="Rolling news reel")
        rail = reel.locator(".reel-viewport")
        expect(reel).to_be_visible(timeout=30000)
        expect(reel.locator(".reel-heading")).to_have_attribute("title", "Latest indexed news")
        assert reel.evaluate("(el) => getComputedStyle(el).position") == "relative"
        rect = reel.bounding_box()
        front = page.locator(".poster-front").bounding_box()
        assert rect and front and abs(rect["y"] - front["y"] - front["height"]) <= 2
        assert rect["height"] >= (60 if name == "desktop" else 48)
        assert reel.locator(".reel-story-title").first.evaluate(
            "(el) => parseFloat(getComputedStyle(el).fontSize)") >= 15
        assert page.locator(".editorial-masthead").bounding_box()["y"] >= rect["y"] + rect["height"]
        expect(reel.get_by_role("button", name="Open news reel story:", exact=False)).to_have_count(8)
        expect(reel.locator(".reel-story").first).to_contain_text("Reel fixture 7")
        expect(reel).to_have_attribute("data-moving", "true")
        # Compare the fixed label and every visible text run in the same frame.
        # Even the long fixture must scroll through in full, without an ellipsis.
        page.evaluate("document.fonts.ready.then(() => true)")
        metrics = reel.evaluate("""el => {
            const labels = el.querySelectorAll('.reel-heading span:last-child, .reel-story > span');
            return Array.from(labels).filter(n => n.clientWidth).map(n => {
                const r = n.getBoundingClientRect();
                return [r.y + r.height / 2, r.height, n.scrollWidth - n.clientWidth];
            });
        }""")
        assert len(metrics) >= 9
        assert all(abs(y - metrics[0][0]) <= 1 and abs(h - metrics[0][1]) <= 1
                   and overflow <= 1 for y, h, overflow in metrics), metrics
        # The most important recent story opens the page, though others are newer.
        page.evaluate("window.scrollTo({top:0, behavior:'instant'})")
        cover = page.locator(".poster-cover")
        expect(cover.locator(".poster-headline")).to_have_text("Reel fixture 2")
        expect(page.locator(".poster-band")).to_have_count(3)
        # Posters use our own art. Every headline fits inside its poster.
        page.wait_for_function("document.querySelector('.poster-cover img').naturalWidth > 0")
        assert cover.locator("img").evaluate("e => e.currentSrc.endsWith('-small.webp')") == (name == "mobile")
        assert page.locator(".poster").evaluate_all("""all => all.every(poster => {
            const box = poster.getBoundingClientRect(), text = poster.querySelector('.poster-headline').getBoundingClientRect();
            return text.top >= box.top && text.bottom <= box.bottom && text.left >= 0 && text.right <= innerWidth;
        })""")
        # The cover picture stays clear of the topic name.
        assert cover.evaluate("""poster => {
            const art = poster.querySelector('.poster-art').getBoundingClientRect(), topic = poster.querySelector('.poster-topic').getBoundingClientRect();
            return art.bottom <= topic.top + 6 || art.left >= topic.right;
        }""")
        # On every screen the way into the story is visible without scrolling.
        expect(cover.get_by_role("button", name="Read the story", exact=True)).to_be_in_viewport(ratio=1)
        # The sheets drift apart with the pointer, and rest when it leaves.
        if name == "desktop":
            page.mouse.move(1300, 300)
            page.wait_for_function("e => parseFloat(e.style.getPropertyValue('--dx')) > .5", arg=cover.element_handle())
            page.mouse.move(300, 20)
            page.wait_for_function("e => parseFloat(e.style.getPropertyValue('--dx')) === 0", arg=cover.element_handle())
        # The edition runs by itself, and stops when asked.
        page.get_by_role("button", name="60-second edition", exact=True).click()
        edition = page.get_by_role("dialog", name="60-second edition")
        expect(edition.get_by_role("status")).to_have_text("1 of 6")
        fill = edition.locator(".quick-progress b")
        expect(fill).to_have_css("animation-duration", "10s")
        edition.get_by_role("button", name="Pause", exact=True).click()
        expect(fill).to_have_css("animation-play-state", "paused")
        edition.get_by_role("button", name="Play", exact=True).click()
        expect(edition.get_by_role("status")).to_have_text("2 of 6", timeout=16000)
        if name == "mobile":
            for x, y, wanted in ((0, -160, "3 of 6"), (-160, 0, "4 of 6"), (0, 160, "3 of 6")):
                edition.evaluate("""(e, [x, y]) => {
                    const at = (dx, dy) => new Touch({identifier: 1, target: e, clientX: 200 + dx, clientY: 400 + dy});
                    e.dispatchEvent(new TouchEvent('touchstart', {bubbles: true, touches: [at(0, 0)], changedTouches: [at(0, 0)]}));
                    e.dispatchEvent(new TouchEvent('touchend', {bubbles: true, touches: [], changedTouches: [at(x, y)]}));
                }""", [x, y])
                expect(edition.get_by_role("status")).to_have_text(wanted)
        edition.get_by_role("button", name="Close 60-second edition").click()
        expect(edition).to_have_count(0)
        # The clicked picture is the one that grows into the page.
        page.evaluate("""() => {
            const start = document.startViewTransition.bind(document);
            document.startViewTransition = update => {
                window.grew = document.querySelector('[style*=view-transition-name]')?.dataset.storyArt;
                return start(update);
            };
        }""")
        page.get_by_role("button", name="Reel fixture 2", exact=True).click()
        expect(page.locator(".reader").get_by_role("heading", name="Reel fixture 2")).to_be_visible()
        assert page.evaluate("window.grew") == "102"
        expect(page.locator(".reader-photo")).to_have_count(0)
        page.get_by_role("button", name="Back to feed", exact=False).click()
        # Only allowlisted publisher images are photos, always credited and without a referrer.
        page.get_by_role("button", name="Reel fixture 7", exact=True).click()
        photo = page.locator(".reader-photo img")
        expect(photo).to_have_attribute("src", "https://cdn.arstechnica.net/publisher-fixture.png")
        expect(photo).to_have_attribute("referrerpolicy", "no-referrer")
        page.get_by_role("button", name="Back to feed", exact=False).click()
        # No OS voice dependency or external audio service in CI.
        page.evaluate("""() => {
            window.speechSynthesis.getVoices = () => [{lang:"en-US",localService:true}];
            window.SpeechSynthesisUtterance = class { constructor(text) {this.text = text;} };
            window.speechSynthesis.speak = u => { window.testUtterance = u; window.firstPhrase = u.text; u.onboundary({charIndex:0, charLength:5, name:"word"}); };
            window.speechSynthesis.cancel = () => { window.stopped = true; };
        }""")
        page.get_by_role("button", name="Listen to top stories").click()
        assert "Reel fixture 2" in page.evaluate("window.firstPhrase")
        expect(page.locator(".spoken-caption mark")).to_have_text("Story")
        page.evaluate("""() => {
            const index = window.firstPhrase.indexOf('fixture');
            window.testUtterance.onboundary({charIndex:index-1, charLength:0, name:"word"});
        }""")
        expect(page.locator(".spoken-caption mark")).to_have_text("fixture")
        page.evaluate("""() => {
            window.testUtterance.onboundary({charIndex:-1, charLength:4, name:"word"});
            window.testUtterance.onboundary({charIndex:0, charLength:4, name:"sentence"});
        }""")
        expect(page.locator(".spoken-caption mark")).to_have_text("fixture")
        page.get_by_role("button", name="Stop top stories audio").click()
        expect(page.locator(".spoken-caption")).to_have_count(0)
        assert page.evaluate("window.stopped")
        page.evaluate("""() => {
            window.testUtterance.onboundary({charIndex:0, charLength:5, name:"word"});
            window.testUtterance.onend();
        }""")
        expect(page.locator(".spoken-caption")).to_have_count(0)
        expect(page.get_by_role("button", name="Listen to top stories")).to_be_visible()
        page.wait_for_function("(el) => el.scrollLeft > 7", arg=rail.element_handle())
        expect(reel.locator(".reel-toggle")).to_have_count(0)
        expect(reel.get_by_role("button", name="Pause news reel")).to_have_count(0)

        if name == "desktop":
            rail.hover(position={"x": 30, "y": 20})
            # The cursor slows the wire down without stopping it.
            expect(reel).to_have_attribute("data-moving", "true")
            expect(reel).to_have_attribute("data-pace", "slow")
            page.wait_for_timeout(1300)
            travel = """async strip => {
                const at = () => strip.getBoundingClientRect().left, x = at(), t = performance.now();
                await new Promise(done => setTimeout(done, 1000));
                return (x - at()) / (performance.now() - t) * 1000;
            }"""
            slow = rail.locator(".reel-track").evaluate(travel)
            assert 6 < slow < 20, f"Slow wire speed: {slow}"
            page.mouse.move(2, 2)
            expect(reel).to_have_attribute("data-pace", "normal")
            # Measure the rendered strip, not just its rounded native offset.
            samples = rail.locator(".reel-track").evaluate("""async strip => {
                const xs = [];
                for (let i=0; i<16; i++) {
                    await new Promise(requestAnimationFrame);
                    xs.push(strip.getBoundingClientRect().left);
                }
                return xs;
            }""")
            assert any(0.01 < a - b < 0.99 for a, b in zip(samples, samples[1:])), samples
            page.mouse.move(2, 2)
            expect(reel).to_have_attribute("data-pace", "normal")
            initial = rail.evaluate("(el) => el.scrollLeft")
            page.wait_for_function("([el, start]) => el.scrollLeft > start + 16",
                                   arg=[rail.element_handle(), initial])

        # A story's picture grows into its page, and returns to its place on the way back.
        page.evaluate("""() => {
            const start = document.startViewTransition.bind(document);
            window.pictures = [];
            document.startViewTransition = update => {
                const transition = start(update);
                transition.updateCallbackDone.then(() => window.pictures.push(
                    [...document.querySelectorAll('[data-story-art]')].filter(e => e.style.viewTransitionName === 'story-picture').length));
                window.lastTransition = transition.finished;
                return transition;
            };
        }""")
        for count, leave in enumerate((page.go_back, page.get_by_role("button", name="Back to feed", exact=False).click), 1):
            page.locator(".front-feed .card-headline").first.click()
            expect(page.locator(".reader")).to_be_visible()
            page.evaluate("window.lastTransition")
            leave()
            expect(page.locator(".reader")).to_have_count(0)
            page.wait_for_function("n => window.pictures.length === n", arg=count * 2)
            assert page.evaluate("window.pictures.at(-1)") == 1, "The picture must return to the list"
            page.evaluate("window.lastTransition")
            assert page.locator('[data-story-art][style*="view-transition-name"]').count() == 0

        # Keyboard users can read without chasing a moving target.
        page.locator(".poster-front button").last.focus()
        page.keyboard.press("Tab")
        expect(rail).to_be_focused()
        expect(reel).to_have_attribute("data-moving", "false")
        initial = rail.evaluate("(el) => el.scrollLeft")
        page.wait_for_timeout(300)
        assert abs(rail.evaluate("(el) => el.scrollLeft") - initial) <= 1

        # The user preference is independent of the OS motion preference.
        appearance = page.get_by_role("button", name="Appearance: system")
        appearance.click()
        motion = page.get_by_role("checkbox", name="Animate headlines")
        motion.uncheck()
        expect(reel).to_have_attribute("data-moving", "false")
        expect(reel.locator(".reel-repeat")).to_have_count(0)
        page.reload(wait_until="domcontentloaded")
        expect(reel).to_have_attribute("data-moving", "false")
        appearance.click()
        expect(motion).not_to_be_checked()
        motion.check()
        page.keyboard.press("Escape")
        expect(reel).to_have_attribute("data-moving", "true")

        # Move close to the end of one cycle; the seamless repeat should wrap.
        rail.evaluate("""(el) => {
            el.scrollLeft = el.querySelector('.reel-group').getBoundingClientRect().width - 5;
        }""")
        page.wait_for_function("(el) => el.scrollLeft < 100", arg=rail.element_handle())

        page.emulate_media(reduced_motion="reduce")
        expect(reel).to_have_attribute("data-moving", "false")
        # Without motion the edition waits for the reader.
        page.get_by_role("button", name="60-second edition", exact=True).click()
        expect(edition).to_be_visible()
        expect(edition.locator(".quick-progress b")).to_have_count(0)
        expect(edition.get_by_role("button", name="Pause", exact=True)).to_have_count(0)
        page.keyboard.press("Escape")
        expect(edition).to_have_count(0)
        expect(reel.locator(".reel-repeat")).to_have_count(0)
        expect(reel.get_by_role("button", name="Pause news reel")).to_have_count(0)
        initial = rail.evaluate("(el) => el.scrollLeft")
        page.wait_for_timeout(350)
        assert abs(rail.evaluate("(el) => el.scrollLeft") - initial) <= 1
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        rail.evaluate("(el) => { el.scrollLeft = 0; }")
        reel.get_by_role("button", name="Open news reel story: Reel fixture 7", exact=True).click()
        expect(page.locator(".reader").get_by_role("heading", name="Reel fixture 7")).to_be_visible()
        expect(reel).to_have_count(0)
        page.get_by_role("button", name="Back to feed", exact=False).click()
        index = page.get_by_role("complementary", name="Headline shortcuts")
        expect(index).to_have_count(0)
        expect(page.locator(".front-feed .right-rail")).to_have_count(0)
        expect(page.locator(".front-feed .news-card")).to_have_count(4)
        expect(page.locator(".daily-insights input")).to_have_count(1)
        expect(page.locator(".daily-insights + .front-feed")).to_have_count(1)
        expect(page.get_by_role("heading", name="Top covered topics", exact=True)).to_have_count(0)
        if name == "desktop":
            # The shortcut rail and impact ranking belong to Explore.
            page.locator(".magazine-nav").get_by_role("button", name="Explore", exact=True).click()
            expect(index).to_be_visible()
            expect(index.locator("li").first).to_contain_text("Reel fixture 7")
            index.get_by_role("button", name="Impact", exact=True).click()
            expect(index.locator("li").first).to_contain_text("Reel fixture 2")
            expect(index.locator("li").first).to_contain_text("9/10")
            for width in (1440, 1920):
                page.set_viewport_size({"width": width, "height": 900})
                page.locator(".dashboard").evaluate("(el) => el.scrollIntoView({block:'start', behavior:'instant'})")
                left, center, right = [page.locator(selector).bounding_box() for selector in
                                       (".headline-rail", ".dashboard .feed", ".dashboard .right-rail")]
                assert left["x"] < width * .09 and right["x"] + right["width"] > width * .91
                assert left["x"] + left["width"] < center["x"]
                assert center["x"] + center["width"] < right["x"]
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
                for selector in (".headline-rail", ".dashboard .right-rail"):
                    assert page.locator(selector).evaluate("(el) => getComputedStyle(el).position") == "sticky"
            index.locator("li button").first.click()
            expect(page.locator(".reader").get_by_role("heading", name="Reel fixture 2")).to_be_visible()
        else:
            expect(page.locator(".headline-rail")).to_be_hidden()
        page.route("**/api/wire", lambda r: r.fulfill(status=200, json={"headlines":[{
            "source":"OpenAI", "title":"Direct publisher headline", "url":"https://openai.com/news/",
            "published_at":"2026-12-24T11:00:00Z"}]}))
        page.goto(BASE, wait_until="domcontentloaded")
        expect(reel.locator(".reel-story-title").first).to_have_text("Direct publisher headline")
        expect(reel.locator(".reel-heading")).to_have_text("Live wire")
        assert not errors, "Unexpected news reel browser error"
        print(f"{name}: inline news wire, hover easing, seamless loop, keyboard and motion preferences, publisher images and story art, reduced motion and reader navigation passed")
    finally:
        context.close()


def exercise_navigation(browser, options, name):
    """Page addresses, Back, keeping one's place, illustrations and the empty search."""
    context = browser.new_context(**options, reduced_motion="reduce")
    page = context.new_page()
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    fixture = [
        {"id": 200 + i, "title": f"Navigation fixture {i}", "source": "Synthetic source",
         "url": f"https://example.invalid/navigation-{i}", "category": "Robotics" if i % 4 == 3 else "Artificial Intelligence",
         "companies": ["Aurora & Co"] if i < 3 else [], "technologies": [], "importance": 5,
         "ai_summary": "Synthetic news summary.", "beginner_explanation": "Synthetic explanation.",
         "why_it_matters": "Synthetic impact.", "published_at": f"2026-12-{24 - i // 20}T{23 - i % 20:02d}:00:00Z", "image_url": None}
        for i in range(30)
    ]

    def intercept(route):
        url = urlsplit(route.request.url)
        if url.scheme != "http" or url.netloc != "127.0.0.1:3000" or url.path.startswith("/api/chat"):
            route.abort()
        elif url.path == "/api/wire":
            route.fulfill(status=200, json={"headlines": []})
        elif url.path == "/api/articles":
            route.fulfill(status=200, json={"count": len(fixture), "articles": fixture})
        elif url.path == "/api/articles/search":
            wanted = route.request.post_data_json
            found = [a for a in fixture if wanted["query"].lower() in a["title"].lower()
                     and wanted["category"] in ("All", a["category"])
                     and (not wanted["company"] or wanted["company"] in a["companies"])]
            route.fulfill(status=200, json={"count": len(found), "articles": found, "has_more": False})
        else:
            route.continue_()

    try:
        page.route("**/*", intercept)
        refetched = []
        page.on("request", lambda request: refetched.append(request.url)
                if "_rsc=" in request.url and urlsplit(request.url).path == "/" else None)
        page.goto(BASE, wait_until="domcontentloaded")
        expect(page.locator(".poster-cover")).to_be_visible(timeout=30000)
        # Stories side by side never share an illustration.
        expect(page.locator(".poster-front .poster-art")).to_have_count(4)
        prints = page.locator(".poster-front .poster-art").evaluate_all("all => all.map(c => c.dataset.print)")
        assert all(a != b for a, b in zip(prints, prints[1:])), prints
        # Keyboard readers can go straight to the news.
        page.keyboard.press("Tab")
        expect(page.locator(".skip-link")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#content")).to_be_focused()
        nav = page.locator(".mobile-nav" if name == "mobile" else ".magazine-nav")
        nav.get_by_role("button", name="Explore", exact=True).click()
        expect(page).to_have_url(BASE + "/?view=explore")
        topic = page.locator(".category-tabs").get_by_role("button", name="Robotics", exact=True)
        topic.click()
        expect(page).to_have_url(BASE + "/?view=explore&topic=Robotics")
        expect(page.locator(".news-card")).to_have_count(7)
        # The browser restores the position after a reload, so let that finish first.
        page.reload(wait_until="load")
        expect(page.get_by_role("heading", name="Explore", exact=True)).to_be_visible()
        expect(topic).to_have_attribute("aria-pressed", "true")
        page.go_back()
        expect(page).to_have_url(BASE + "/?view=explore")
        expect(page.locator(".news-card")).to_have_count(24)
        expect(page.get_by_role("button", name="Load more stories")).to_be_visible()
        # Reading a story keeps one's place in the list, with either way back.
        for leave in (page.go_back, page.get_by_role("button", name="Back to feed", exact=False).click):
            headline = page.get_by_role("button", name="Navigation fixture 9", exact=True).last
            headline.scroll_into_view_if_needed()
            page.wait_for_function("scrollY > 200")
            page.wait_for_timeout(200)
            place = page.evaluate("scrollY")
            assert place > 200
            headline.click()
            expect(page.locator(".reader").get_by_role("heading", name="Navigation fixture 9")).to_be_visible()
            assert page.evaluate("scrollY") == 0
            leave()
            expect(page.locator(".news-card")).to_have_count(24)
            page.wait_for_function("y => Math.abs(scrollY - y) <= 2", arg=place)
        # A search is kept when returning to it, and never appears in the address.
        search = page.get_by_role("textbox", name="Search news")
        search.fill("fixture 1")
        expect(page.locator(".news-card")).to_have_count(11)
        page.locator(".news-card .story-read").first.click()
        expect(page.locator(".reader")).to_be_visible()
        page.go_back()
        expect(search).to_have_value("fixture 1")
        expect(page.locator(".news-card")).to_have_count(11)
        assert "fixture" not in page.url
        search.fill("no such story")
        expect(page.get_by_role("heading", name="No stories found for “no such story”")).to_be_visible()
        page.get_by_role("button", name="Show all stories").click()
        expect(page.locator(".news-card")).to_have_count(24)
        # A company named in a story leads to its other coverage.
        page.get_by_role("button", name="Navigation fixture 1", exact=True).last.click()
        page.locator(".reader").get_by_role("button", name="Aurora & Co", exact=True).click()
        expect(page.locator(".news-card")).to_have_count(3)
        assert page.url.endswith("?view=explore&company=Aurora+%26+Co")
        # A story opened from the chat leads back to the chat.
        page.locator(".news-card .story-ask").first.click()
        expect(page).to_have_url(BASE + "/?view=ask")
        expect(page.get_by_role("button", name="Explain this story in simple terms.", exact=False)).to_be_in_viewport()
        page.locator(".context-story").click()
        page.get_by_role("button", name="Back to chat", exact=False).click()
        box = page.get_by_placeholder("Ask a technology question...")
        box.fill("first line")
        box.press("Shift+Enter")
        box.press_sequentially("second line")
        expect(box).to_have_value("first line\nsecond line")
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        # Back after a reload is handled here alone: the router fetches nothing
        # and so cannot move the page later, and other pages still work.
        assert not refetched, refetched
        page.goto(BASE + "/story/1", wait_until="load")
        page.get_by_role("button", name="Back to feed", exact=False).click()
        expect(page.locator(".poster-cover")).to_be_visible()
        page.reload(wait_until="load")
        expect(page.locator(".poster-cover")).to_be_visible()
        page.go_back()
        expect(page.locator(".reader").get_by_role("heading", name=TITLE)).to_be_visible()
        nav.get_by_role("button", name="Companies", exact=True).click()
        expect(page).to_have_url(BASE + "/?view=companies")
        page.get_by_role("link", name="Privacy", exact=True).click()
        expect(page.get_by_role("heading", name="Privacy", exact=True)).to_be_visible()
        page.go_back()
        expect(page.get_by_role("heading", name="Companies", exact=True)).to_be_visible()
        page.go_back()
        expect(page.locator(".reader").get_by_role("heading", name=TITLE)).to_be_visible()
        # The text size changes the story and is remembered.
        words = page.locator(".reader-section p").first
        measure = "e => parseFloat(getComputedStyle(e).fontSize)"
        normal = words.evaluate(measure)
        slider = page.get_by_role("slider", name="Text size")
        slider.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'instant'})")
        box = slider.bounding_box()
        page.mouse.move(box["x"] + box["width"] / 4, box["y"] + box["height"] / 2)
        page.mouse.down()
        page.mouse.move(box["x"] + 2, box["y"] + box["height"] / 2, steps=4)
        assert words.evaluate(measure) < normal, "Text must follow the slider while dragging"
        page.mouse.move(box["x"] + box["width"] - 2, box["y"] + box["height"] / 2, steps=6)
        page.mouse.up()
        largest = words.evaluate(measure)
        assert largest > normal * 1.5
        page.reload(wait_until="load")
        expect(slider).to_have_value("160")
        assert words.evaluate(measure) == largest
        assert page.evaluate("document.documentElement.scrollWidth") <= page.viewport_size["width"]
        slider.press("ArrowLeft")
        expect(slider).to_have_value("155")
        slider.fill("100")
        assert words.evaluate(measure) == normal
        # A printed story leaves out the menus and buttons.
        page.emulate_media(media="print")
        expect(words).to_be_visible()
        for hidden in (".magazine-header", ".mobile-nav", ".reader-actions", ".reading-options", ".site-footer"):
            expect(page.locator(hidden)).to_be_hidden()
        page.emulate_media(media="screen")
        # Back to top appears only well down a page.
        top = page.get_by_role("button", name="Back to top", exact=True)
        nav.get_by_role("button", name="Explore", exact=True).click()
        expect(page.locator(".news-card")).to_have_count(24)
        expect(top).to_have_count(0)
        page.evaluate("window.scrollTo(0, innerHeight * 2)")
        top.click()
        page.wait_for_function("scrollY === 0")
        expect(top).to_have_count(0)
        assert page.evaluate("document.activeElement.id") == "content"

        # A greeting is answered on the page, without a chat request.
        sent = []
        page.on("request", lambda request: sent.append(request.url)
                if urlsplit(request.url).path.startswith("/api/chat") else None)
        page.goto(BASE + "/?view=ask", wait_until="load")
        page.locator("#beta-access-key").fill(KEY)
        page.get_by_placeholder("Ask a technology question...").fill("hey")
        page.get_by_role("button", name="Send question").click()
        expect(page.locator(".message.assistant")).to_contain_text("Hello!")
        assert not sent, sent

        # The same holds for a visit that starts on another page.
        page.goto(BASE + "/privacy", wait_until="load")
        page.get_by_role("link", name="Synaptix").first.click()
        nav.get_by_role("button", name="Explore", exact=True).click()
        expect(page).to_have_url(BASE + "/?view=explore")
        nav.get_by_role("button", name="Companies", exact=True).click()
        expect(page).to_have_url(BASE + "/?view=companies")
        refetched.clear()
        page.go_back()
        expect(page.get_by_role("heading", name="Explore", exact=True)).to_be_visible()
        page.wait_for_timeout(300)
        assert not refetched, refetched
        assert context.request.get(BASE + "/manifest.webmanifest").json()["short_name"] == "Synaptix"
        for path in ("/icon-192.png", "/icon-512.png", "/opengraph-image.jpg"):
            assert context.request.get(BASE + path).headers["content-type"].startswith("image/"), path
        assert not errors, errors
        print(f"{name}: page addresses, reload, Back, kept place and search, illustrations, empty search, company links and chat return passed")
    finally:
        context.close()


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            desktop = {"viewport": {"width": 1440, "height": 900}}
            mobile = {k: v for k, v in p.devices["iPhone 13"].items() if k != "default_browser_type"}
            exercise(browser, desktop, "desktop")
            exercise(browser, mobile, "mobile")
            exercise_reel(browser, desktop, "desktop")
            exercise_reel(browser, mobile, "mobile")
            exercise_navigation(browser, desktop, "desktop")
            exercise_navigation(browser, mobile, "mobile")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
