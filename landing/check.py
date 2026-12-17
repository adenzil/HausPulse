"""Run against the local preview or a deployed landing site."""
from argparse import ArgumentParser

from playwright.sync_api import sync_playwright

parser = ArgumentParser(description=__doc__)
parser.add_argument("url", nargs="?", default="http://localhost:4217/")
URL = parser.parse_args().url.rstrip("/") + "/"


def check(page, width):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(URL, wait_until="networkidle")
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    film = page.locator("video")
    assert not film.is_visible()
    assert film.evaluate("v => v.paused && v.readyState === 0")
    watch = page.get_by_role("link", name="Watch the film")
    for escape in (True, False):
        watch.click()
        page.wait_for_function("document.querySelector('video').currentTime > 0")
        assert film.is_visible()
        assert film.evaluate(
            "v => v.duration === 74 && v.videoWidth === 1920 && v.clientWidth <= innerWidth"
        )
        page.wait_for_function(
            """() => {
                const captions = document.querySelector('video').textTracks[0]
                return captions?.mode === 'showing' && captions.cues?.length === 21
                    && Array.from(captions.cues).some(cue => cue.text.includes('Atlas Vector Search'))
            }"""
        )
        if escape:
            page.keyboard.press("Escape")
        else:
            page.get_by_label("Close video").click()
        page.wait_for_function("""() => {
            const v = document.querySelector('video')
            return v.paused && v.currentTime === 0
        }""")
        assert not film.is_visible()
        assert watch.evaluate("a => document.activeElement === a")
    page.locator("header .dark").click()
    assert page.url.endswith("#demo")
    page.set_default_timeout(3000)
    def click(label):
        page.get_by_role("button", name=label, exact=True).click()

    assert page.get_by_text("Undo").is_disabled()
    page.locator(".queue button").last.click()
    click("Open Hot water")
    assert page.get_by_role("alert").is_visible()
    assert "5 left" in page.locator(".queue").inner_text()
    click("Open Lift")
    assert not page.get_by_role("alert").count()
    click("Open Hot water")
    for _ in range(3):
        click("Link to Hot water")
    assert not page.locator(".brief").count()
    click("Generate draft")
    assert "Meldungen: 4" in page.locator(".brief").inner_text()
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    click("Approve draft")
    click("Undo")
    assert not page.locator(".brief").count()
    click("Link to Hot water")
    click("Generate draft")
    click("Approve draft")
    click("Resolve water incident")
    assert page.get_by_text("Undo").is_disabled()
    click("Try again")
    assert "5 left" in page.locator(".queue").inner_text()
    page.locator("#faq summary").first.click()
    assert page.locator("details[open]").count() == 1
    page.locator("#faq summary").first.click()
    assert not page.locator("details[open]").count()
    if width <= 650:
        assert not page.locator("nav").is_visible()
        page.get_by_label("Toggle navigation").click()
    page.locator("nav").get_by_text("How it works").click()
    page.wait_for_url(URL + "how-it-works/")
    page.reload(wait_until="networkidle")
    assert page.locator("li").count() == 8
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    for chart in ("workflow", "technical", "ai"):
        area = page.locator("#" + chart)
        area.locator("summary").first.click()
        assert area.locator("details[open]").count() == 1
        area.get_by_text("Expand all").click()
        assert not area.locator("details:not([open])").count()
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        area.get_by_text("Collapse all").click()
        assert not area.locator("details[open]").count()
    page.locator("main .dark").click()
    page.wait_for_url(URL + "#demo")
    assert not errors, errors
    print(width, "passed")


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    for size in (320, 390, 768, 840, 1440):
        check(browser.new_page(viewport={"width": size, "height": 900}), size)
    static = browser.new_page(java_script_enabled=False)
    static.goto(URL)
    assert static.locator("h1").is_visible()
    assert static.get_by_role("link", name="Watch the film").get_attribute("href") == "/hauspulse.mp4"
    media = static.request.get(URL + "hauspulse.mp4", headers={"Range": "bytes=0-31"})
    assert media.status == 206 and media.headers["content-type"].startswith("video/mp4")
    assert len(media.body()) == 32 and media.headers["content-range"].startswith("bytes 0-31/")
    unsatisfiable = static.request.get(URL + "hauspulse.mp4", headers={"Range": "bytes=999999999-"})
    assert unsatisfiable.status == 416 and unsatisfiable.headers["content-range"].startswith("bytes */")
    static.goto(URL + "how-it-works/")
    assert static.locator("li").count() == 8
    print("Static HTML passed")
