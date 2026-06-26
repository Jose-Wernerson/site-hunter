import re
import time
import requests
from bs4 import BeautifulSoup

# Domains to skip — directories, social networks, aggregators
SKIP_DOMAINS = {
    "facebook.com", "instagram.com", "linkedin.com", "twitter.com", "x.com",
    "youtube.com", "tiktok.com", "pinterest.com", "whatsapp.com",
    "mercadolivre.com.br", "olx.com.br", "shopee.com.br", "amazon.com.br",
    "americanas.com.br", "magazineluiza.com.br", "submarino.com.br",
    "google.com", "google.com.br", "bing.com", "duckduckgo.com", "yahoo.com",
    "wikipedia.org", "reddit.com", "medium.com", "github.com",
    "yelp.com", "tripadvisor.com.br", "tripadvisor.com",
    "guiamais.com.br", "telelistas.net", "apontador.com.br",
    "encontrei.com.br", "empresascnpj.com", "cnpj.biz", "cnpj.info",
    "jusbrasil.com.br", "reclameaqui.com.br",
    "ifood.com.br", "rappi.com.br", "uber.com",
    "gov.br", "org.br",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9",
}


def search_companies(segmento: str, cidade: str, max_results: int = 20, source: str = "duckduckgo") -> list:
    """
    Searches for business domains.
    source: "duckduckgo" | "maps" | "both"
    """
    if source == "maps":
        from lead_discovery.maps_searcher import search_maps
        return search_maps(segmento, cidade, max_results)

    if source == "both":
        from lead_discovery.maps_searcher import search_maps
        ddg = _search_duckduckgo(segmento, cidade, max_results)
        maps = search_maps(segmento, cidade, max_results)
        seen = set(ddg)
        combined = list(ddg)
        for d in maps:
            if d not in seen:
                seen.add(d)
                combined.append(d)
        return combined[:max_results]

    return _search_duckduckgo(segmento, cidade, max_results)


def _search_duckduckgo(segmento: str, cidade: str, max_results: int = 20) -> list:
    """
    Searches DuckDuckGo for "{segmento} {cidade}", extracts business domains.
    Returns list of clean domain strings.
    """
    query = f"{segmento} {cidade}"
    domains = []
    seen = set()

    # DuckDuckGo supports multiple pages via 's' offset parameter (0, 30, 60...)
    for page_offset in range(0, min(max_results * 2, 90), 30):
        try:
            r = requests.post(
                "https://html.duckduckgo.com/html/",
                data={"q": query, "kl": "br-pt", "s": str(page_offset)},
                headers=HEADERS,
                timeout=15,
            )
            soup = BeautifulSoup(r.text, "html.parser")

            for el in soup.select(".result__url"):
                raw = el.get_text(strip=True)
                domain = _extract_domain(raw)
                if domain and domain not in seen and not _should_skip(domain):
                    seen.add(domain)
                    domains.append(domain)
                    if len(domains) >= max_results:
                        return domains

            # Stop early if no results on this page
            if not soup.select(".result__url"):
                break

            time.sleep(1.5)

        except Exception:
            break

    return domains


def _extract_domain(raw: str) -> str:
    """
    Parses "domain.com.br › page › subpage" → "domain.com.br"
    """
    # Take part before › or /
    part = raw.split("›")[0].split("/")[0].strip()
    # Remove www.
    part = re.sub(r"^www\.", "", part, flags=re.IGNORECASE)
    # Validate: must have a dot and only valid chars
    if re.match(r"^[a-zA-Z0-9]([a-zA-Z0-9\-\.]+)[a-zA-Z0-9]$", part) and "." in part:
        return part.lower()
    return ""


def _should_skip(domain: str) -> bool:
    for skip in SKIP_DOMAINS:
        if domain == skip or domain.endswith("." + skip):
            return True
    return False
