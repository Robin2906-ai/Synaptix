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
    progress_seen = []
    skeleton_seen = []
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.dismiss())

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
            # Generation is really in flight: progress is indeterminate.
            expect(page.get_by_role("progressbar", name="Generating response")).to_be_visible(timeout=5000)
            progress_seen.append(1)
            route.fulfill(status=200, json={"answer": [
                "**" + MARKER + "** [Article 1]",
                [{"number": 1, "article_id": 1, "title": TITLE, "source": "CI fixture",
                  "url": "https://example.invalid/aurora", "category": "Semiconductors", "distance": 0.1}],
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
        assert page.locator("body").evaluate("(el) => getComputedStyle(el).backgroundColor") == "rgb(19, 24, 32)"
        # Accessible direct appearance choices, OS following, reload persistence.
        page.get_by_role("button", name="Appearance: dark").click()
        menu = page.locator("#appearance-panel")
        expect(menu).to_be_visible()
        assert menu.evaluate("(el) => {const r=el.getBoundingClientRect();return r.left>=0 && r.right<=innerWidth+1;}")
        page.emulate_media(color_scheme="dark")
        menu.get_by_role("button", name="☀ Light").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        assert page.locator("body").evaluate("(el) => getComputedStyle(el).backgroundColor") == "rgb(246, 247, 249)"
        menu.get_by_role("button", name="Follow system").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        page.emulate_media(color_scheme="light")
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        menu.get_by_role("button", name="☾ Dark").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        page.keyboard.press("Escape")
        expect(menu).to_have_count(0)
        if name == "desktop":
            magnetic = page.get_by_role("button", name="Ask Synaptix", exact=False)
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
        # The signal map and coverage meters use actual indexed fixture data.
        atlas = page.get_by_role("region", name="Technology signal map")
        expect(atlas).to_be_visible()
        expect(atlas.locator(".signal-core strong")).to_have_text("2")
        # The tactile lens is a real, accessible all-stories shortcut.
        hub = atlas.get_by_role("button", name="Browse all 2 indexed stories")
        expect(hub).to_be_visible()
        if name == "desktop":
            hero = page.locator(".home-hero")
            hero.hover(position={"x": 40, "y": 45})
            page.wait_for_function("(el) => !!el.style.getPropertyValue('--hero-light-x')", arg=hero.element_handle())
            page.mouse.move(2, 2)
            page.wait_for_function("(el) => !el.style.getPropertyValue('--hero-light-x')", arg=hero.element_handle())
        hub.click()
        expect(page.get_by_role("heading", name="Explore", exact=True)).to_be_visible()
        expect(page.locator(".category-tabs").get_by_role("button", name="All", exact=True)).to_have_attribute("aria-pressed", "true")
        expect(page.get_by_role("button", name=TITLE, exact=True)).to_be_visible()
        expect(page.get_by_role("button", name=OTHER, exact=True)).to_be_visible()
        page.locator(".mobile-nav" if name == "mobile" else ".sidebar").get_by_role("button", name="Home", exact=False).click()
        expect(atlas).to_be_visible()
        # Coverage panels are intentionally hidden on small phones; the signal
        # atlas covers the same topic navigation there.
        if name == "desktop":
            expect(page.locator(".coverage-meter i").first).to_be_visible()
            assert page.locator(".coverage-meter i").first.evaluate("(el) => el.style.width") == "100%"
        # Featured carousel selects actual stories and restores the original,
        # without auto-changing the article under the reader.
        featured = page.locator(".featured-card .card-headline")
        original_title = featured.inner_text()
        page.get_by_role("button", name="Next featured story").click()
        expect(featured).not_to_have_text(original_title)
        expect(page.locator(".featured-position")).to_have_text("2 / 2")
        page.get_by_role("button", name="Previous featured story").click()
        expect(featured).to_have_text(original_title)
        if name == "desktop":
            card = page.locator(".featured-card")
            card.hover(position={"x": 60, "y": 45})
            page.wait_for_function("(el) => !!el.style.getPropertyValue('--glow-x')", arg=card.element_handle())
            page.mouse.move(2, 2)

        # A map node is a real filtered search, not an inert decoration.
        atlas.get_by_role("button", name="Explore Semiconductors", exact=False).click()
        expect(page.locator(".category-tabs").get_by_role("button", name="Semiconductors", exact=True)).to_have_attribute("aria-pressed", "true")
        expect(page.get_by_role("button", name=TITLE, exact=True)).to_be_visible()
        expect(page.get_by_role("button", name=OTHER, exact=True)).to_have_count(0)
        page.locator(".mobile-nav" if name == "mobile" else ".sidebar").get_by_role("button", name="Home", exact=False).click()
        expect(page.get_by_role("region", name="Technology signal map")).to_be_visible()
        # Category pill settles onto the actual active category.
        category = page.locator(".category-tabs").get_by_role("button", name="Semiconductors", exact=True)
        category.click()
        expect(category).to_have_attribute("aria-pressed", "true")
        expect(page.get_by_role("button", name=OTHER, exact=True)).to_have_count(0)
        page.wait_for_timeout(450)
        assert category.evaluate("(b) => Math.abs(b.getBoundingClientRect().left-b.parentElement.querySelector('.tab-pill').getBoundingClientRect().left)<2")
        page.locator(".category-tabs").get_by_role("button", name="All", exact=True).click()
        expect(page.get_by_role("button", name=OTHER, exact=True)).to_be_visible()
        heart = page.locator(".featured-card").get_by_role("button", name="Bookmark article")
        heart.click()
        expect(page.locator(".featured-card .liquid-heart")).to_have_attribute("data-active", "true")
        page.locator(".featured-card").get_by_role("button", name="Remove bookmark").click()
        expect(page.locator(".featured-card .liquid-heart")).to_have_attribute("data-active", "false")
        # Search really expands and still uses the database.
        search_field = page.locator(".global-search")
        old_width = search_field.bounding_box()["width"]
        page.get_by_role("textbox", name="Search news").focus()
        page.wait_for_timeout(420)
        assert search_field.bounding_box()["width"] > old_width + 5
        page.get_by_role("textbox", name="Search news").fill("Aurora processor")
        expect(page.locator(".article-preview").get_by_role("heading", name=TITLE)).to_be_visible()
        expect(page.get_by_role("button", name=OTHER, exact=True)).to_have_count(0)
        page.locator(".article-preview").get_by_role("button", name="Open story").click()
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
        expect(page.get_by_label("Referenced article").get_by_role("heading", name=TITLE)).to_be_visible()
        page.locator("#beta-access-key").fill(KEY)
        page.get_by_placeholder("Ask a technology question...").fill(QUESTION)
        page.get_by_role("button", name="Send question").click()
        expect(page.locator(".message.assistant b").filter(has_text=MARKER)).to_be_visible()
        expect(page.locator(".source-list").get_by_role("button", name=TITLE, exact=False)).to_be_visible()
        assert len(mock_calls) == 1 and progress_seen
        expect(page.get_by_role("progressbar", name="Generating response")).to_have_count(0)

        # No conversation or invitation key written into browser storage.
        assert page.evaluate("""([key, question, answer]) => {
            const values = JSON.stringify({...localStorage, ...sessionStorage});
            return ![key, question, answer].some(value => values.includes(value));
        }""", [KEY, QUESTION, MARKER])
        # Short release does not clear chat (confirmation is dismissed).
        reset = page.locator(".hold-confirm")
        reset.scroll_into_view_if_needed()
        box = reset.bounding_box()
        assert box
        page.mouse.move(box["x"] + box["width"]/2, box["y"] + box["height"]/2)
        page.mouse.down()
        expect(reset).to_have_attribute("data-holding", "true")
        page.mouse.up()
        expect(reset).to_have_attribute("data-holding", "false")
        expect(page.locator(".message")).to_have_count(2)
        # Long press confirms exactly once.
        page.mouse.down()
        page.wait_for_timeout(950)
        page.mouse.up()
        expect(page.locator(".message")).to_have_count(0)

        page.reload(wait_until="domcontentloaded")
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        nav = page.locator(".mobile-nav" if name == "mobile" else ".sidebar")
        nav.get_by_role("button", name="Saved", exact=False).click()
        expect(page.get_by_role("button", name=TITLE, exact=True)).to_be_visible()
        nav.get_by_role("button", name="AI Assistant", exact=False).click()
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
        print(f"{name}: feed, real search, preview, reader, bookmark, mocked chat/citation, theme/system/reload, ten motion interactions, reduced motion and transient privacy passed")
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
         "companies": [], "technologies": [], "importance": 5,
         "ai_summary": "Synthetic news summary.", "beginner_explanation": "Synthetic explanation.",
         "why_it_matters": "Synthetic impact.", "published_at": f"2026-12-24T{10+i:02d}:00:00Z"}
        for i in range(8)
    ]

    def intercept(route):
        url = urlsplit(route.request.url)
        if url.scheme != "http" or url.netloc != "127.0.0.1:3000" or url.path.startswith("/api/chat"):
            route.abort()
        elif url.path == "/api/articles":
            route.fulfill(status=200, json={"count": len(fixture), "articles": fixture})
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
        assert reel.evaluate("(el) => getComputedStyle(el).position") == "fixed"
        assert page.locator(".home-hero").evaluate("(el) => getComputedStyle(el, '::before').backgroundImage.includes('radial-gradient')")
        rect = reel.bounding_box()
        assert rect
        if name == "mobile":
            nav = page.locator(".mobile-nav").bounding_box()
            assert nav and abs(rect["y"] + rect["height"] - nav["y"]) <= 2
        else:
            assert abs(rect["y"] + rect["height"] - page.evaluate("window.innerHeight")) <= 1
            assert rect["x"] >= page.locator(".sidebar").bounding_box()["width"] - 1
        expect(reel.get_by_role("button", name="Open news reel story:", exact=False)).to_have_count(8)
        expect(reel.locator(".reel-story").first).to_contain_text("Reel fixture 7")
        expect(reel).to_have_attribute("data-moving", "true")
        hero_art = page.locator(".hero-motion-art")
        expect(hero_art).to_have_attribute("data-animating", "true")
        first_frame = hero_art.evaluate("(el) => el.toDataURL()")
        page.wait_for_timeout(300)
        assert hero_art.evaluate("(el) => el.toDataURL()") != first_frame
        # Feed visuals are actually present, with offscreen cards idle.
        expect(page.locator(".story-motion-art")).to_have_count(len(fixture))
        expect(page.locator(".story-photo, .story-photo-credit, .story-art-panel img")).to_have_count(0)
        assert page.locator(".story-art-panel").evaluate_all(
            "(els) => els.every(el => { const bg = getComputedStyle(el).backgroundImage; return bg.includes('gradient') && !bg.includes('url('); })"
        )
        patterns = page.locator(".story-motion-art").evaluate_all("(els) => els.map(el => el.dataset.pattern)")
        assert set(patterns) == {"field", "lattice", "flow", "circuit", "orbit"}
        expect(page.locator(".story-motion-art").last).to_have_attribute("data-animating", "false")
        page.wait_for_function("(el) => el.scrollLeft > 7", arg=rail.element_handle())
        reel.get_by_role("button", name="Pause news reel").click()
        expect(reel).to_have_attribute("data-moving", "false")
        expect(hero_art).to_have_attribute("data-animating", "false")
        expect(page.locator(".story-motion-art").first).to_have_attribute("data-animating", "false")
        still_frame = hero_art.evaluate("(el) => el.toDataURL()")
        initial = rail.evaluate("(el) => el.scrollLeft")
        page.wait_for_timeout(350)
        assert abs(rail.evaluate("(el) => el.scrollLeft") - initial) <= 1
        assert hero_art.evaluate("(el) => el.toDataURL()") == still_frame
        reel.get_by_role("button", name="Play news reel").click()
        expect(reel).to_have_attribute("data-moving", "true")
        page.wait_for_function("([el, initial]) => el.scrollLeft > initial + 5",
                               arg=[rail.element_handle(), initial])

        if name == "desktop":
            rail.hover(position={"x": 30, "y": 20})
            expect(reel).to_have_attribute("data-moving", "false")
            initial = rail.evaluate("(el) => el.scrollLeft")
            page.wait_for_timeout(300)
            assert abs(rail.evaluate("(el) => el.scrollLeft") - initial) <= 1
            page.mouse.move(2, 2)
            expect(reel).to_have_attribute("data-moving", "true")

        # Move close to the end of one cycle; the seamless repeat should wrap.
        rail.evaluate("""(el) => {
            el.scrollLeft = el.querySelector('.reel-group').getBoundingClientRect().width - 5;
        }""")
        page.wait_for_function("(el) => el.scrollLeft < 100", arg=rail.element_handle())

        page.emulate_media(reduced_motion="reduce")
        expect(reel).to_have_attribute("data-moving", "false")
        assert page.locator(".home-hero").evaluate("(el) => getComputedStyle(el, '::before').animationName") == "none"
        expect(reel.locator(".reel-repeat")).to_have_count(0)
        expect(reel.get_by_role("button", name="Pause news reel")).to_have_count(0)
        expect(hero_art).to_have_attribute("data-animating", "false")
        initial = rail.evaluate("(el) => el.scrollLeft")
        page.wait_for_timeout(350)
        assert abs(rail.evaluate("(el) => el.scrollLeft") - initial) <= 1
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        rail.evaluate("(el) => { el.scrollLeft = 0; }")
        reel.get_by_role("button", name="Open news reel story: Reel fixture 7", exact=True).click()
        expect(page.locator(".reader").get_by_role("heading", name="Reel fixture 7")).to_be_visible()
        expect(reel).to_have_count(0)
        assert not errors, "Unexpected news reel browser error"
        print(f"{name}: fixed news wire, seamless loop, pause/resume, animated artwork, shared pause, reduced motion and reader navigation passed")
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
        finally:
            browser.close()


if __name__ == "__main__":
    main()
