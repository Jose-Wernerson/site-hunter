"""
Google Maps scraper using Playwright (no API key required).
Runs headless Chromium (server-safe, no display needed).
"""
import re
from urllib.parse import quote, urlparse

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

from lead_discovery.searcher import SKIP_DOMAINS, _should_skip

MAPS_BASE = "https://www.google.com/maps/search/"

# External link selectors for the detail panel, tried in order
WEBSITE_SELECTORS = [
    'a[data-item-id="authority"]',
    'a[aria-label*="site" i]',
    'a[aria-label*="website" i]',
]


def search_maps(segmento: str, cidade: str, max_results: int = 20, pais: str = "br") -> list:
    """
    Searches Google Maps for '{segmento} {cidade}', returns business domain list.
    Runs headless Chromium — no Google API key needed.
    pais: "br" | "us" | "pt" (affects locale/language of browser context)
    """
    query = f"{segmento} {cidade}"
    domains = []
    seen = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--lang=pt-BR",
            ],
        )
        locale_map = {"br": "pt-BR", "us": "en-US", "pt": "pt-PT"}
        ctx = browser.new_context(
            locale=locale_map.get(pais, "pt-BR"),
            viewport={"width": 1280, "height": 900},
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )

        try:
            page = ctx.new_page()
            page.goto(MAPS_BASE + quote(query), wait_until="domcontentloaded", timeout=30000)

            # Dismiss cookie consent dialog if present
            for btn_text in ["Aceitar tudo", "Aceitar", "Accept all", "Accept"]:
                try:
                    page.click(f'button:has-text("{btn_text}")', timeout=3000)
                    break
                except PWTimeout:
                    continue

            # Wait for results feed
            try:
                page.wait_for_selector('div[role="feed"]', timeout=20000)
            except PWTimeout:
                return []

            # Scroll the results panel to load more listings
            _scroll_feed(page, target=max_results * 2)

            # Collect place detail URLs from the result cards
            place_links = _collect_place_links(page, limit=max_results * 2)

            # Visit each place page in a new tab and extract the website
            for href in place_links:
                if len(domains) >= max_results:
                    break

                domain = _extract_from_place(ctx, href)
                if domain and domain not in seen and not _should_skip(domain):
                    seen.add(domain)
                    domains.append(domain)

        finally:
            browser.close()

    return domains


def _scroll_feed(page, target: int = 40) -> None:
    """Scroll the Maps results feed until we have enough items or no more load."""
    try:
        feed = page.locator('div[role="feed"]')
        prev_count = 0
        for _ in range(20):
            count = page.locator(".Nv2PK").count()
            if count >= target or count == prev_count:
                break
            prev_count = count
            feed.evaluate("el => el.scrollBy(0, 700)")
            page.wait_for_timeout(1200)
    except Exception:
        pass


def _collect_place_links(page, limit: int) -> list:
    """Collect Google Maps place URLs from the search results list."""
    links = []
    seen_hrefs = set()

    for el in page.locator(".Nv2PK a[href*='/maps/place/']").all():
        try:
            href = el.get_attribute("href", timeout=1000)
            if href and href not in seen_hrefs:
                seen_hrefs.add(href)
                # Normalize relative paths
                if href.startswith("/"):
                    href = "https://www.google.com" + href
                links.append(href)
                if len(links) >= limit:
                    break
        except Exception:
            continue

    return links


def _extract_from_place(ctx, url: str) -> str:
    """Open a place detail page in a new tab and extract the business website domain."""
    detail = ctx.new_page()
    try:
        detail.goto(url, wait_until="domcontentloaded", timeout=20000)
        detail.wait_for_timeout(2000)

        for selector in WEBSITE_SELECTORS:
            try:
                el = detail.locator(selector).first
                if el.count() and el.is_visible(timeout=2000):
                    href = el.get_attribute("href", timeout=2000)
                    if href:
                        return _domain_from_url(href)
            except Exception:
                continue

        # Fallback: any external link in the detail panel that isn't Google
        try:
            for el in detail.locator('a[href^="http"]').all():
                href = el.get_attribute("href", timeout=500) or ""
                if href and not _is_google_url(href):
                    domain = _domain_from_url(href)
                    if domain:
                        return domain
        except Exception:
            pass

    except Exception:
        pass
    finally:
        detail.close()

    return ""


def _domain_from_url(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower()
        host = re.sub(r"^www\.", "", host)
        if "." in host and len(host) > 3:
            return host
    except Exception:
        pass
    return ""


def _is_google_url(url: str) -> bool:
    try:
        host = urlparse(url).netloc.lower()
        return any(g in host for g in ("google.", "goo.gl", "maps.app", "googleapis"))
    except Exception:
        return True
