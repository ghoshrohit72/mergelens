"""Optional live UI smoke test. Start a trusted local app with ENABLE_GITHUB_IMPORT=true.

Install Playwright/Chromium and run from the repository root. Uses a disposable
local database because evaluating creates a passport. The public GitHub API
needs connectivity and has rate limits. No credentials are handled by the UI.
"""
import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = os.getenv("MERGELENS_URL", "http://127.0.0.1:8000")
REPO = os.getenv("MERGELENS_TEST_REPOSITORY", "ghoshrohit72/mergelens")
BRANCH = os.getenv("MERGELENS_TEST_BRANCH", "main")
WORKFLOW = os.getenv("MERGELENS_TEST_WORKFLOW", "ci.yml")

with sync_playwright() as p:
    kwargs = {"headless": True, "args": ["--no-sandbox", "--disable-dev-shm-usage"]}
    if os.getenv("CHROMIUM_PATH"):
        kwargs["executable_path"] = os.environ["CHROMIUM_PATH"]
    browser = p.chromium.launch(**kwargs)
    page = browser.new_page(viewport={"width": 1440, "height": 1000}, accept_downloads=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE)
    page.get_by_role("heading", name="Release blocked").wait_for()
    page.get_by_role("button", name="Repository integration").click()
    page.get_by_role("heading", name="Repository integration").wait_for()
    page.get_by_role("button", name="GitLab CI").click()
    page.get_by_label("Project ID or namespace/project").wait_for()
    page.get_by_role("button", name="GitHub Actions").click()
    page.get_by_label("GitHub repository URL or owner/repo").fill(REPO)
    page.get_by_label("Branch", exact=True).fill(BRANCH)
    page.get_by_label("Workflow filename or ID").fill(WORKFLOW)
    with page.expect_response(lambda r: r.url.endswith("/api/import/github"), timeout=90000) as event:
        page.get_by_role("button", name="Import evidence").click()
    response = event.value
    assert response.ok, response.text()
    imported = response.json()
    assert imported["bundle"]["source"] == "github"
    assert imported["bundle"]["workflow"] == WORKFLOW
    page.get_by_text("GitHub data", exact=True).wait_for()
    page.get_by_role("heading", name="Release overview").wait_for()
    page.get_by_role("columnheader", name="Workflow run").wait_for()
    matching = next((c for c in imported["passport"]["checks"] if c["evidence"]), None)
    if matching:
        page.get_by_role("button", name="Inspect " + matching["label"]).click()
        page.get_by_role("dialog").wait_for()
        assert page.get_by_text("Run attempt", exact=True).is_visible()
        assert page.get_by_role("link", name="Open GitHub job").get_attribute("href").startswith("https://github.com/")
        page.keyboard.press("Escape")
    page.get_by_role("button", name="Evaluate release").click()
    page.get_by_text("Evaluation complete. Passport saved to history.").wait_for()
    with page.expect_download() as event:
        page.get_by_role("button", name="Export passport").click()
    passport = json.loads(Path(event.value.path()).read_text())
    assert passport["input"]["source"] == "github"
    assert passport["input"]["target_commit"] == imported["bundle"]["target_commit"]
    assert passport["input"]["workflow"] == WORKFLOW
    page.get_by_role("button", name="Evaluation history").click()
    assert page.get_by_text(REPO, exact=False).first.is_visible()
    assert not errors, errors
    browser.close()
    print(f"Live GitHub browser smoke passed: {REPO}, {passport['verdict']}, {passport['counts']}")
