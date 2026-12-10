import re
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse

from scanner.seo.checker import check_seo
from scanner.security.checker import check_https, check_headers
from scanner.mobile.checker import check_mobile
from scanner.technology.checker import detect_technology
from scanner.conversion.checker import check_conversion
from scanner.scoring.calculator import calculate_score, classify
from scanner.opportunity.scorer import calculate_opportunity
from scanner.screenshot.capturer import take_screenshot
from scanner.performance.checker import check_pagespeed


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
# Visible-text phones must be formatted (separator between the two halves),
# so numeric IDs, timestamps and tracking codes in the HTML are ignored.
PHONE_RE = re.compile(r"(?:\+?55[\s\-.]?)?\(?\d{2}\)?[\s\-.]?(?:9[\s\-.]?)?\d{4}[\s\-.]\d{4}")
PHONE_LINK_RE = re.compile(r"(?:tel:|wa\.me/|api\.whatsapp\.com/send\?phone=|whatsapp\.com/send\?phone=)\+?([\d\s\-().]{8,20})", re.I)
SOCIAL_RE = {
    "facebook": re.compile(r"facebook\.com/[^\s\"'<>]+"),
    "instagram": re.compile(r"instagram\.com/[^\s\"'<>]+"),
    "linkedin": re.compile(r"linkedin\.com/(?:company|in)/[^\s\"'<>]+"),
    "twitter": re.compile(r"(?:twitter|x)\.com/[^\s\"'<>]+"),
    "youtube": re.compile(r"youtube\.com/(?:channel|c|user|@)[^\s\"'<>]+"),
}


DOMAIN_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$")


def clean_domain(raw: str) -> str:
    """'  https://www.Girah.com.br/agenda?x=1 ]' -> 'girah.com.br'"""
    d = raw.strip().strip("[]()<>{}\"'`,;").strip().lower()
    d = re.sub(r"^[a-z]+://", "", d)
    d = re.split(r"[/?#\s]", d, maxsplit=1)[0]
    d = d.split("@")[-1].split(":")[0]
    d = re.sub(r"^www\.", "", d)
    return d.strip("[]()<>{}\"'`,;.").strip()


def scan_domain(domain: str) -> dict:
    domain = clean_domain(domain)

    problems = []
    result = {
        "domain": domain,
        "title": None,
        "description": None,
        "emails": [],
        "phones": [],
        "social_links": [],
        "cms_detected": None,
        "cms_version": None,
    }

    if not DOMAIN_RE.match(domain):
        return {**result, "error": "Domínio inválido. Use o formato exemplo.com.br"}

    session = requests.Session()
    session.headers.update(HEADERS)

    # Determine working URL (prefer HTTPS)
    base_url, response = _resolve_url(domain, session)
    down_problem = None
    if response is None:
        down_problem = {"check": "Acesso - Site fora do ar", "score": 100,
                        "description": "Site inacessível. Sem resposta HTTP.",
                        "suggestion": "Verifique se o domínio existe e está no ar."}
    elif (response.status_code in (404, 410) or response.status_code >= 500) \
            and not _has_waf_signature(response):
        # 5xx from a Cloudflare/WAF challenge is protection, not a dead site
        down_problem = {"check": "Acesso - Site fora do ar", "score": 100,
                        "description": f"A página inicial responde HTTP {response.status_code}. "
                                       "Visitantes e o Google não encontram o site.",
                        "suggestion": "Republicar o site ou criar um novo."}
    if down_problem and re.search(r"\.(negocio|business)\.site$", domain):
        down_problem["description"] = ("Site gratuito do Google Meu Negócio (.negocio.site/.business.site), "
                                       "desativado pelo Google em 2024. A empresa está sem site.")
        down_problem["suggestion"] = "Criar um site próprio e atualizar o link no Perfil da Empresa no Google."
    if down_problem:
        down = {**result, "score": 100, "classification": "Crítica",
                "site_down": True, "problems": [down_problem]}
        down["opportunity_score"] = calculate_opportunity(down)
        return down

    # Security: HTTPS check (uses already-resolved base_url — no extra request)
    https_problems = check_https(domain, base_url)
    problems.extend(https_problems)

    # Security: response headers
    header_problems = check_headers(response)
    problems.extend(header_problems)

    # Detect WAF/CDN challenge page — if detected, skip HTML-based checks
    # to avoid false positives (Cloudflare, AWS WAF, etc.)
    waf_detected = _is_waf_challenge(response)

    # Parse HTML
    soup = BeautifulSoup(response.text, "html.parser")
    html = response.text

    # Extract meta info
    title_tag = soup.find("title")
    result["title"] = title_tag.get_text(strip=True) if title_tag else None

    meta_desc = soup.find("meta", attrs={"name": "description"})
    result["description"] = meta_desc.get("content", "").strip() if meta_desc else None

    # Extract contacts
    result["emails"] = list(set(EMAIL_RE.findall(html)))[:10]
    result["phones"] = _extract_phones(html, soup)
    result["social_links"] = _extract_social(html)

    if waf_detected:
        # Can't trust the HTML — only score what we can confirm from headers/URL
        problems.append({
            "check": "Aviso - Proteção WAF/CDN detectada",
            "score": 0,
            "description": "Site protegido por WAF/CDN (ex: Cloudflare). Análise de conteúdo HTML limitada.",
            "suggestion": "Resultados de SEO, mobile e conversão podem ser imprecisos para este domínio.",
        })
    else:
        # SEO check
        seo_problems = check_seo(domain, soup, base_url, session)
        problems.extend(seo_problems)

        # Mobile check
        mobile_problems = check_mobile(soup)
        problems.extend(mobile_problems)

        # Conversion check
        conversion_problems = check_conversion(soup, html)
        problems.extend(conversion_problems)

    # Technology detection works on headers + HTML patterns — run regardless
    tech_data = detect_technology(soup, response, session, base_url)
    result["cms_detected"] = tech_data["cms"]
    result["cms_version"] = tech_data["version"]
    problems.extend(tech_data["problems"])

    # PageSpeed Insights — enriches problems with Core Web Vitals + Lighthouse audits
    ps = check_pagespeed(base_url)
    problems.extend(ps["problems"])

    score = calculate_score(problems)
    score = min(score, 100)

    result["score"] = score
    result["classification"] = classify(score)
    result["problems"] = problems
    result["pagespeed_scores"] = ps["scores"]
    result["opportunity_score"] = calculate_opportunity(result)
    result["screenshot_path"] = take_screenshot(base_url, domain)

    return result


def _resolve_url(domain: str, session: requests.Session):
    for scheme in ("https", "http"):
        url = f"{scheme}://{domain}"
        try:
            r = session.get(url, timeout=15, verify=False, allow_redirects=True)
            # requests falls back to ISO-8859-1 when the header has no charset,
            # which garbles accents (e.g. "CaÃ§ambas"). Trust the content instead.
            if not r.encoding or r.encoding.lower() in ("iso-8859-1", "latin-1", "ascii"):
                r.encoding = _detect_encoding(r.content)
            # Use the final URL after redirects
            final = r.url
            parsed = urlparse(final)
            base = f"{parsed.scheme}://{parsed.netloc}"
            return base, r
        except Exception:
            continue
    return None, None


def _detect_encoding(content: bytes) -> str:
    """<meta charset> first, then UTF-8 if it decodes cleanly, then Windows-1252.
    Never guesses exotic encodings (mac_roman etc.) that garble accents."""
    m = re.search(rb"""<meta[^>]+charset=["']?([A-Za-z0-9_\-]+)""", content[:8192], re.I)
    if m:
        enc = m.group(1).decode("ascii", "ignore")
        try:
            "".encode(enc)
            return enc
        except LookupError:
            pass
    try:
        content.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return "cp1252"


def _has_waf_signature(response: requests.Response) -> bool:
    """Concrete evidence of a WAF/CDN challenge (header or challenge page).
    Unlike _is_waf_challenge, a bare 403/503 status is not enough: an offline
    or suspended site also answers 503."""
    headers_lower = {k.lower() for k in response.headers}
    if "cf-mitigated" in headers_lower:
        return True
    text_lower = response.text.lower()
    signatures = ["just a moment", "checking your browser", "cloudflare ray id",
                  "ddos protection by cloudflare", "security check to access",
                  "attention required! | cloudflare"]
    return len(response.text) < 15000 and any(sig in text_lower for sig in signatures)


def _is_waf_challenge(response: requests.Response) -> bool:
    """
    Detects Cloudflare, AWS WAF, or other CDN challenge pages.
    These return minimal HTML that would cause false positives in SEO/mobile/conversion checks.
    """
    # Status codes typical of challenges
    if response.status_code in (403, 429, 503):
        return True

    text_lower = response.text.lower()
    html_len = len(response.text)

    # Very short HTML (< 4KB) with WAF signatures
    waf_signatures = [
        "just a moment",
        "checking your browser",
        "cloudflare ray id",
        "cf-ray",
        "ddos protection by cloudflare",
        "please enable cookies",
        "security check to access",
        "browser check",
        "captcha",
    ]
    if html_len < 15000 and any(sig in text_lower for sig in waf_signatures):
        return True

    # Cloudflare-specific headers
    headers_lower = {k.lower() for k in response.headers}
    if "cf-mitigated" in headers_lower:
        return True

    return False


def _extract_social(html: str) -> list:
    found = []
    seen = set()
    for platform, pattern in SOCIAL_RE.items():
        count = 0
        for m in pattern.findall(html):
            url = f"https://{m}" if not m.startswith("http") else m
            key = url.lower().rstrip("/")
            if key in seen:
                continue
            seen.add(key)
            found.append({"platform": platform, "url": url})
            count += 1
            if count >= 2:
                break
    return found


def _format_phone(digits: str) -> str | None:
    """Normalize Brazilian numbers to '(DD) 9XXXX-XXXX'. Returns None if invalid."""
    if digits.startswith("55") and len(digits) in (12, 13):
        digits = digits[2:]
    if len(digits) not in (10, 11) or digits[0] == "0":
        return None
    ddd, num = digits[:2], digits[2:]
    if len(num) == 9 and num[0] != "9":
        return None
    return f"({ddd}) {num[:-4]}-{num[-4:]}"


def _extract_phones(html: str, soup: BeautifulSoup) -> list:
    """Phones from tel:/WhatsApp links first, then formatted numbers in visible text."""
    candidates = [m for m in PHONE_LINK_RE.findall(html)]
    candidates += PHONE_RE.findall(soup.get_text(" "))
    phones, seen = [], set()
    for raw in candidates:
        formatted = _format_phone(re.sub(r"\D", "", raw))
        if formatted and formatted not in seen:
            seen.add(formatted)
            phones.append(formatted)
    return phones[:10]
