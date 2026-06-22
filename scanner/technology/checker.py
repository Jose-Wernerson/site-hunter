import re
import requests
from bs4 import BeautifulSoup


def detect_technology(soup: BeautifulSoup, response: requests.Response, session: requests.Session, base_url: str) -> dict:
    """
    Returns: {cms, version, problems}
    """
    html = response.text
    headers = {k.lower(): v for k, v in response.headers.items()}

    cms = None
    version = None
    problems = []

    # WordPress
    if _is_wordpress(html, headers, soup, session, base_url):
        cms = "WordPress"
        version = _get_wordpress_version(html, session, base_url)
        if version and _is_old_wordpress(version):
            problems.append({
                "check": "Tecnologia - WordPress desatualizado",
                "score": 20,
                "description": f"WordPress versão {version} detectada. Versão antiga com vulnerabilidades conhecidas.",
                "suggestion": "Atualize o WordPress para a versão mais recente para corrigir falhas de segurança.",
            })
        elif not version:
            # Could not detect version — flag as potentially old
            pass

    # Joomla
    elif _is_joomla(html, headers):
        cms = "Joomla"
        version = _get_joomla_version(html)

    # Drupal
    elif _is_drupal(html, headers):
        cms = "Drupal"
        version = _get_drupal_version(headers)

    # Shopify
    elif _is_shopify(html, headers):
        cms = "Shopify"

    # WooCommerce (WordPress + WooCommerce)
    if cms == "WordPress" and "woocommerce" in html.lower():
        cms = "WordPress + WooCommerce"

    return {"cms": cms, "version": version, "problems": problems}


def _is_wordpress(html, headers, soup, session, base_url):
    signals = [
        "/wp-content/" in html,
        "/wp-includes/" in html,
        'name="generator" content="WordPress' in html,
        "wp-json" in html,
    ]
    if any(signals):
        return True
    # Check /wp-login.php
    try:
        r = session.get(f"{base_url}/wp-login.php", timeout=8, allow_redirects=False)
        if r.status_code in (200, 302):
            return True
    except Exception:
        pass
    return False


def _get_wordpress_version(html, session, base_url):
    # From meta generator
    match = re.search(r'content="WordPress\s+([\d.]+)"', html, re.IGNORECASE)
    if match:
        return match.group(1)
    # From readme.html
    try:
        r = session.get(f"{base_url}/readme.html", timeout=8)
        if r.status_code == 200:
            m = re.search(r"Version\s+([\d.]+)", r.text)
            if m:
                return m.group(1)
    except Exception:
        pass
    return None


def _is_old_wordpress(version: str) -> bool:
    try:
        parts = [int(x) for x in version.split(".")[:2]]
        # Anything below 6.0 is considered old
        if parts[0] < 6:
            return True
    except Exception:
        pass
    return False


def _is_joomla(html, headers):
    return (
        "/media/jui/" in html
        or "Joomla!" in html
        or "joomla" in html.lower()
        or headers.get("x-content-encoded-by", "").lower().startswith("joomla")
    )


def _get_joomla_version(html):
    match = re.search(r"Joomla!\s*([\d.]+)", html, re.IGNORECASE)
    return match.group(1) if match else None


def _is_drupal(html, headers):
    return (
        "/sites/default/files/" in html
        or "Drupal" in html
        or "drupal" in headers.get("x-generator", "").lower()
        or "drupal" in headers.get("x-drupal-cache", "").lower()
    )


def _get_drupal_version(headers):
    gen = headers.get("x-generator", "")
    match = re.search(r"Drupal\s*([\d.]+)", gen, re.IGNORECASE)
    return match.group(1) if match else None


def _is_shopify(html, headers):
    return (
        "cdn.shopify.com" in html
        or "Shopify" in html
        or "myshopify.com" in html
    )
