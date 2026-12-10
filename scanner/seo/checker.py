import re
import requests
from bs4 import BeautifulSoup


def check_seo(domain: str, soup: BeautifulSoup, base_url: str, session: requests.Session) -> list:
    problems = []

    # Title — required, no fallback
    title_tag = soup.find("title")
    if not title_tag or not title_tag.get_text(strip=True):
        problems.append({
            "check": "SEO - Title",
            "score": 10,
            "description": "Página não possui tag <title>.",
            "suggestion": "Adicione uma tag <title> descritiva com 50-60 caracteres na seção <head>.",
        })

    # Meta description — accept og:description as fallback
    meta_desc = soup.find("meta", attrs={"name": "description"})
    desc_content = None
    if meta_desc:
        desc_content = meta_desc.get("content", "").strip()

    if not desc_content:
        og_desc = soup.find("meta", attrs={"property": "og:description"})
        if og_desc:
            desc_content = og_desc.get("content", "").strip()

    if not desc_content:
        problems.append({
            "check": "SEO - Meta Description",
            "score": 10,
            "description": "Página não possui meta description.",
            "suggestion": "Adicione <meta name='description' content='...'> com 150-160 caracteres.",
        })

    # H1 — nice to have, not required for homepage
    # Many homepages use H2 or CSS-styled headings instead
    h1_tags = soup.find_all("h1")
    h2_tags = soup.find_all("h2")

    # Only penalize if no H1 AND no H2
    if not h1_tags and not h2_tags:
        problems.append({
            "check": "SEO - Heading (H1/H2)",
            "score": 5,
            "description": "Página sem H1 ou H2. Estrutura de conteúdo incompleta.",
            "suggestion": "Adicione um H1 ou H2 que descreva o conteúdo principal.",
        })

    # robots.txt — optional, don't penalize if CDN blocks it
    robots_ok = _check_file(session, base_url, "/robots.txt", "User-agent")
    if robots_ok is False:  # only penalize if we confirmed it's missing (not CDN block)
        problems.append({
            "check": "SEO - robots.txt",
            "score": 5,
            "description": "Arquivo robots.txt ausente ou inválido.",
            "suggestion": "Crie um arquivo robots.txt na raiz do domínio.",
        })

    # sitemap — optional. Check sitemaps declared in robots.txt first,
    # then the usual paths (WordPress, Yoast, next-sitemap, etc.)
    sitemap_paths = _sitemaps_from_robots(session, base_url) + [
        "/sitemap.xml", "/sitemap_index.xml", "/sitemap-index.xml", "/sitemap-0.xml",
    ]
    sitemap_results = []
    for path in dict.fromkeys(sitemap_paths):
        res = _check_file(session, base_url, path, r"<urlset|<sitemapindex")
        sitemap_results.append(res)
        if res:
            break

    # Only penalize if every attempt confirmed it's missing (not blocked/timeout)
    if sitemap_results and all(r is False for r in sitemap_results):
        problems.append({
            "check": "SEO - Sitemap",
            "score": 5,
            "description": "Sitemap XML não encontrado.",
            "suggestion": "Gere e publique um sitemap.xml. Registre-o no Google Search Console.",
        })

    return problems


def _sitemaps_from_robots(session: requests.Session, base_url: str) -> list:
    """Sitemap URLs declared in robots.txt ('Sitemap: https://...')."""
    try:
        r = session.get(f"{base_url}/robots.txt", timeout=8, verify=False)
        if r.status_code != 200:
            return []
        return re.findall(r"^\s*sitemap:\s*(\S+)", r.text, re.IGNORECASE | re.MULTILINE)[:5]
    except Exception:
        return []


def _check_file(session: requests.Session, base_url: str, path: str, signature: str) -> bool | None:
    """
    Check if file exists and contains signature.
    Returns: True if found, False if confirmed missing, None if CDN blocks (don't penalize).
    """
    try:
        url = path if path.startswith("http") else f"{base_url}{path}"
        r = session.get(url, timeout=8, verify=False)
        # CDN challenge or block
        if r.status_code in (403, 429, 503):
            return None
        # File not found
        if r.status_code != 200:
            return False
        # Check signature
        if re.search(signature, r.text, re.IGNORECASE):
            return True
        return False
    except Exception:
        # Timeout or connection error — don't penalize
        return None
