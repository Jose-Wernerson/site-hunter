import re
import requests
from bs4 import BeautifulSoup


def detect_technology(soup: BeautifulSoup, response: requests.Response, session: requests.Session, base_url: str) -> dict:
    """
    Returns: {cms, version, problems}
    Detects CMS, e-commerce platforms, page builders, and JS frameworks.
    """
    html = response.text
    html_low = html.lower()
    headers = {k.lower(): v.lower() for k, v in response.headers.items()}

    cms = None
    version = None
    problems = []

    # ── Hosted / SaaS platforms ────────────────────────────────────────────
    if _sig(html_low, ["wixstatic.com", "x-wix-published-version"]) or "x-wix-request-id" in headers:
        cms = "Wix"

    elif _sig(html_low, ["squarespace.com", "sqsp.net"]) or "static1.squarespace.com" in html_low:
        cms = "Squarespace"

    elif _sig(html_low, ["webflow.com", 'data-wf-page', 'data-wf-site']):
        cms = "Webflow"

    elif _sig(html_low, ["cdn.shopify.com", "myshopify.com", "shopify.theme"]):
        cms = "Shopify"

    # ── Brazilian e-commerce ───────────────────────────────────────────────
    elif _sig(html_low, ["vteximg.com.br", "vtexcommercestable.com.br", "vtex.com", "__rendered_state__"]):
        cms = "VTEX"

    elif _sig(html_low, ["nuvemshop.com.br", "tiendanube.com", "d26lpennugtm8s.cloudfront.net"]):
        cms = "Nuvemshop"

    elif _sig(html_low, ["lojaintegrada.com.br", "d1fwqk0zhmpqgf.cloudfront.net"]):
        cms = "Loja Integrada"

    elif _sig(html_low, ["tray.com.br", "traycommerce", "trayanimation"]):
        cms = "Tray Commerce"

    # ── Open-source CMS ────────────────────────────────────────────────────
    elif _is_wordpress(html, html_low, headers, session, base_url):
        cms = "WordPress"
        version = _wp_version(html, session, base_url)
        if version and _old_version(version, min_major=6):
            problems.append(_outdated_problem("WordPress", version, "Atualize para a versão mais recente para corrigir vulnerabilidades de segurança."))

    elif _is_joomla(html_low, headers):
        cms = "Joomla"
        version = _regex_version(html, r'joomla[!\s]+([\d.]+)', re.IGNORECASE)
        if version and _old_version(version, min_major=4):
            problems.append(_outdated_problem("Joomla", version, "Joomla 3.x chegou ao fim de vida. Atualize para Joomla 4+."))

    elif _is_drupal(html_low, headers):
        cms = "Drupal"
        version = _regex_version(headers.get("x-generator", ""), r'drupal\s*([\d.]+)', re.IGNORECASE)

    elif _is_magento(html_low, soup):
        cms = "Magento"
        version = _magento_version(html_low)
        if version and version.startswith("1."):
            problems.append(_outdated_problem("Magento", version, "Magento 1 chegou ao fim de vida em 2020. Migre para Magento 2."))

    elif _sig(html_low, ["prestashop", "prestashop.js", "/modules/prestashop"]):
        cms = "PrestaShop"
        version = _regex_version(html, r'prestashop\s*([\d.]+)', re.IGNORECASE)

    elif _sig(html_low, ["catalog/view/theme/", "opencart", "route=common/home"]):
        cms = "OpenCart"

    elif _sig(html_low, ["/ghost/api/", "ghost.io", "ghost-url"]) or "ghost" in headers.get("x-powered-by", ""):
        cms = "Ghost"

    elif _sig(html_low, ["typo3", "typo3temp", "typo3conf"]) or "typo3" in headers.get("x-generator", ""):
        cms = "TYPO3"

    elif _sig(html_low, ["blogspot.com", "blogger.com/static", "blogger.googleusercontent"]):
        cms = "Blogger"

    # ── Marketing / landing page builders (BR) ────────────────────────────
    elif _sig(html_low, ["hotmart.com", "members.hotmart", "hotmart.product"]):
        cms = "Hotmart"

    elif _sig(html_low, ["rdstation.com.br", "rdstaticfiles.com", "rds.land"]):
        cms = "RD Station"

    elif _sig(html_low, ["klickpages.com.br", "klickfunnels"]):
        cms = "Klickpages"

    elif _sig(html_low, ["leadlovers.com", "leadlovers.site"]):
        cms = "Leadlovers"

    elif _sig(html_low, ["ubembed.com", "unbounce.com", "ub-emb"]):
        cms = "Unbounce"

    # ── JS Frameworks (fallback) ───────────────────────────────────────────
    elif "__next_data__" in html_low or "_next/static/" in html_low:
        cms = "Next.js"

    elif "__nuxt__" in html_low or "_nuxt/" in html_low:
        cms = "Nuxt.js"

    elif _sig(html_low, ["ng-version", 'ng-app', "angular.min.js", "angular.js"]):
        cms = "Angular"

    elif _sig(html_low, ["vue.min.js", "vue.runtime", "__vue__", "data-v-app"]):
        cms = "Vue.js"

    elif _sig(html_low, ["react-dom", "data-reactroot", "_reactfiber"]):
        cms = "React"

    # ── WordPress addons ───────────────────────────────────────────────────
    if cms == "WordPress":
        addons = _wp_addons(html_low)
        if addons:
            cms = "WordPress + " + " + ".join(addons)

    # ── Version-agnostic problems ──────────────────────────────────────────
    # Exposed admin/login pages (universal risk)
    if cms and cms.startswith("WordPress"):
        _check_exposed_path(session, base_url, "/wp-admin/", "WordPress", problems)
    if cms == "Joomla":
        _check_exposed_path(session, base_url, "/administrator/", "Joomla", problems)

    return {"cms": cms, "version": version, "problems": problems}


# ── Signal helpers ─────────────────────────────────────────────────────────────

def _sig(html_low: str, keywords: list) -> bool:
    """True if ANY keyword appears in html_low."""
    return any(kw in html_low for kw in keywords)


def _regex_version(text: str, pattern: str, flags=0) -> str | None:
    m = re.search(pattern, text, flags)
    return m.group(1) if m else None


def _old_version(version: str, min_major: int) -> bool:
    try:
        return int(version.split(".")[0]) < min_major
    except Exception:
        return False


def _outdated_problem(cms_name: str, version: str, suggestion: str) -> dict:
    return {
        "check": f"Tecnologia - {cms_name} desatualizado",
        "score": 20,
        "description": f"{cms_name} versão {version} detectada. Versão antiga com vulnerabilidades conhecidas.",
        "suggestion": suggestion,
    }


WP_LOGIN_MARKERS = ('id="loginform"', 'name="log"', "user_login", "wp-submit")
ADMIN_MARKERS = {
    "WordPress": WP_LOGIN_MARKERS,
    "Joomla": ("mod-login", 'name="username"', "com_login"),
}


def _check_exposed_path(session, base_url: str, path: str, cms_name: str, problems: list) -> None:
    try:
        r = session.get(f"{base_url}{path}", timeout=6, allow_redirects=True)
        markers = ADMIN_MARKERS.get(cms_name, ())
        if r.status_code == 200 and any(m in r.text.lower() for m in markers):
            problems.append({
                "check": f"Segurança - Painel {cms_name} exposto",
                "score": 10,
                "description": f"Painel administrativo do {cms_name} acessível publicamente.",
                "suggestion": f"Restrinja o acesso a {path} por IP ou adicione proteção extra (2FA, firewall).",
            })
    except Exception:
        pass


# ── Platform-specific detectors ────────────────────────────────────────────────

def _is_wordpress(html: str, html_low: str, headers: dict, session, base_url: str) -> bool:
    if _sig(html_low, ["/wp-content/", "/wp-includes/", "wp-json", 'content="wordpress']):
        return True
    try:
        r = session.get(f"{base_url}/wp-login.php", timeout=8, allow_redirects=False)
        # SPAs (Next.js, Vercel rewrites) answer 200 for any path, so require
        # the real WordPress login form, or a redirect that points to wp-*
        body = r.text.lower() if r.status_code == 200 else ""
        if r.status_code == 200 and any(m in body for m in WP_LOGIN_MARKERS):
            return True
        location = r.headers.get("location", "").lower()
        if r.status_code in (301, 302) and ("wp-login" in location or "wp-admin" in location):
            return True
    except Exception:
        pass
    return False


def _is_joomla(html_low: str, headers: dict) -> bool:
    return (
        _sig(html_low, ["/media/jui/", "/media/system/js/", "/components/com_", "joomla"])
        or headers.get("x-content-encoded-by", "").startswith("joomla")
    )


def _is_drupal(html_low: str, headers: dict) -> bool:
    return (
        _sig(html_low, ["/sites/default/files/", "drupal.settings", "drupal.behaviors"])
        or "drupal" in headers.get("x-generator", "")
        or "x-drupal-cache" in headers
        or "x-drupal-dynamic-cache" in headers
    )


def _is_magento(html_low: str, soup: BeautifulSoup) -> bool:
    return _sig(html_low, [
        "mage.cookies", "mage.config", "/mage/", "\"mage/", "mage.translate",
        "/skin/frontend/", "/static/frontend/", "requirejs-config.js",
        "magento", "varien/",
    ])


def _wp_version(html: str, session, base_url: str) -> str | None:
    v = _regex_version(html, r'content="WordPress\s+([\d.]+)"', re.IGNORECASE)
    if v:
        return v
    try:
        r = session.get(f"{base_url}/readme.html", timeout=6)
        if r.status_code == 200:
            return _regex_version(r.text, r"Version\s+([\d.]+)")
    except Exception:
        pass
    return None


def _magento_version(html_low: str) -> str | None:
    # Magento 1 signals
    if _sig(html_low, ["/skin/frontend/", "varien/", "mage.cookies"]):
        return "1.x"
    # Magento 2 signals
    if _sig(html_low, ["/static/frontend/", "requirejs-config.js", "/mage/translate", "\"mage/translate"]):
        return "2.x"
    return None


def _wp_addons(html_low: str) -> list:
    """Detect WordPress plugins/page builders."""
    addons = []
    if "woocommerce" in html_low:
        addons.append("WooCommerce")
    if _sig(html_low, ["elementor-section", "elementor/assets/", "elementor-widget"]):
        addons.append("Elementor")
    elif _sig(html_low, ["et_pb_section", "et_pb_row", "divi"]):
        addons.append("Divi")
    elif _sig(html_low, ["fl-builder-", "fl-module", "beaver-builder"]):
        addons.append("Beaver Builder")
    elif _sig(html_low, ["wpb_wrapper", "vc_row", "wpbakery"]):
        addons.append("WPBakery")
    return addons
