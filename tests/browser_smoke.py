"""Optional browser smoke test: pip install playwright; playwright install chromium.
Start a fresh local server on port 8000 (or set MERGELENS_URL).
Optional CHROMIUM_PATH selects a custom executable.
"""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = os.getenv("MERGELENS_URL","http://127.0.0.1:8000")
with sync_playwright() as p:
    kwargs = {"headless":True,"args":["--no-sandbox","--disable-dev-shm-usage"]}
    if os.getenv("CHROMIUM_PATH"): kwargs["executable_path"] = os.environ["CHROMIUM_PATH"]
    browser=p.chromium.launch(**kwargs)
    page=browser.new_page(viewport={"width":1440,"height":1000},accept_downloads=True)
    errors=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.goto(BASE)
    page.get_by_role("heading",name="Release blocked").wait_for()
    if os.getenv("CAPTURE_SCREENSHOTS"):
        page.screenshot(path="docs/dashboard.png",full_page=True)
    page.get_by_role("button",name="Blocking",exact=True).click()
    assert page.locator("tbody tr").count()==2
    page.get_by_role("button",name="Inspect Security scan").click()
    page.get_by_role("dialog").wait_for()
    assert page.get_by_role("dialog").get_by_text("The latest available evidence belongs to a different commit.").is_visible()
    page.keyboard.press("Escape")
    page.get_by_role("button",name="Evaluate release").click()
    page.get_by_text("Evaluation complete. Passport saved to history.").wait_for()
    with page.expect_download() as d:
        page.get_by_role("button",name="Export passport").click()
    data=json.loads(Path(d.value.path()).read_text())
    assert data["verdict"]=="blocked"
    page.get_by_role("button",name="Evaluation history").click()
    page.locator("tbody tr").first.wait_for()
    page.get_by_role("button",name="Release overview").click()
    page.get_by_role("button",name="Release ready",exact=True).click()
    page.get_by_role("heading",name="Ready for release").wait_for()
    page.get_by_role("button",name="Release policy",exact=True).click()
    page.locator(".rule-row").first.locator("input").nth(1).fill("nonexistent-job")
    page.get_by_role("button",name="Apply & evaluate").click()
    page.get_by_role("heading",name="Release blocked").wait_for()
    assert page.get_by_text("1 required check needs attention before deployment.").is_visible()
    assert not errors,errors
    phone=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,device_scale_factor=1)
    phone.goto(BASE)
    phone.get_by_role("heading",name="Release blocked").wait_for()
    if os.getenv("CAPTURE_SCREENSHOTS"):
        phone.screenshot(path="docs/dashboard-mobile.png",full_page=True)
    assert phone.evaluate("document.documentElement.scrollWidth")<=390
    browser.close()
    print("Browser smoke passed: filter, drawer, save, export, history, policy re-evaluation, mobile overflow; no JS errors.")
