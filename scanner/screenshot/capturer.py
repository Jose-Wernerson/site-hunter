import os
import re

SCREENSHOTS_DIR = os.path.join(
    os.path.dirname(__file__), "..", "..", "static", "screenshots"
)


def take_screenshot(url: str, domain: str, timeout_ms: int = 8000) -> str | None:
    """
    Takes a headless screenshot of the URL.
    Returns web-accessible path (/static/screenshots/...) or None on failure.
    Each call creates its own Playwright context — safe to call from threads.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None

    os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
    safe_name = re.sub(r"[^\w\-.]", "_", domain)
    file_path = os.path.join(SCREENSHOTS_DIR, f"{safe_name}.png")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.set_default_timeout(timeout_ms)
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            page.wait_for_timeout(1500)
            page.screenshot(path=file_path, full_page=False)
            browser.close()
        return f"/static/screenshots/{safe_name}.png"
    except Exception:
        return None
