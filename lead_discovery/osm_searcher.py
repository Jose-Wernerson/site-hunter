"""
Business discovery via OpenStreetMap (free, official public APIs, no key).

1. Nominatim resolves the city to an OSM area.
2. Overpass lists businesses of that type inside the area that have a website.

Usage policies: identify the app in the User-Agent and keep requests light
(https://operations.osmfoundation.org/policies/nominatim/).
"""
import re
import sys
import time
import unicodedata

import requests

from lead_discovery.searcher import _should_skip

UA = "site-hunter/1.0 (+https://github.com/Jose-Wernerson/site-hunter)"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
# Public Overpass instances listed on the OSM wiki, tried in order
OVERPASS_INSTANCES = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]

COUNTRY = {"br": "Brasil", "us": "United States", "pt": "Portugal"}

# Common business segments (PT/EN, without accents) -> OSM tags
SEGMENT_TAGS = {
    "dentista": ['"amenity"="dentist"', '"healthcare"="dentist"'],
    "odontologia": ['"amenity"="dentist"', '"healthcare"="dentist"'],
    "dentist": ['"amenity"="dentist"', '"healthcare"="dentist"'],
    "clinica": ['"amenity"="clinic"', '"healthcare"="clinic"'],
    "clinic": ['"amenity"="clinic"', '"healthcare"="clinic"'],
    "medico": ['"amenity"="doctors"', '"healthcare"="doctor"'],
    "doctor": ['"amenity"="doctors"', '"healthcare"="doctor"'],
    "fisioterapia": ['"healthcare"="physiotherapist"'],
    "psicologo": ['"healthcare"="psychotherapist"'],
    "veterinario": ['"amenity"="veterinary"'],
    "veterinary": ['"amenity"="veterinary"'],
    "farmacia": ['"amenity"="pharmacy"'],
    "pharmacy": ['"amenity"="pharmacy"'],
    "otica": ['"shop"="optician"'],
    "advogado": ['"office"="lawyer"'],
    "advocacia": ['"office"="lawyer"'],
    "lawyer": ['"office"="lawyer"'],
    "contabilidade": ['"office"="accountant"'],
    "contador": ['"office"="accountant"'],
    "accountant": ['"office"="accountant"'],
    "imobiliaria": ['"office"="estate_agent"'],
    "real estate": ['"office"="estate_agent"'],
    "restaurante": ['"amenity"="restaurant"'],
    "restaurant": ['"amenity"="restaurant"'],
    "pizzaria": ['"amenity"="restaurant"]["cuisine"~"pizza"', '"amenity"="fast_food"]["cuisine"~"pizza"'],
    "lanchonete": ['"amenity"="fast_food"'],
    "cafe": ['"amenity"="cafe"'],
    "bar": ['"amenity"="bar"', '"amenity"="pub"'],
    "padaria": ['"shop"="bakery"'],
    "bakery": ['"shop"="bakery"'],
    "academia": ['"leisure"="fitness_centre"'],
    "gym": ['"leisure"="fitness_centre"'],
    "pilates": ['"leisure"="fitness_centre"]["sport"~"pilates"'],
    "salao de beleza": ['"shop"="hairdresser"', '"shop"="beauty"'],
    "salao": ['"shop"="hairdresser"', '"shop"="beauty"'],
    "cabeleireiro": ['"shop"="hairdresser"'],
    "barbearia": ['"shop"="hairdresser"'],
    "estetica": ['"shop"="beauty"'],
    "beauty": ['"shop"="beauty"', '"shop"="hairdresser"'],
    "pet shop": ['"shop"="pet"'],
    "petshop": ['"shop"="pet"'],
    "hotel": ['"tourism"="hotel"'],
    "pousada": ['"tourism"="guest_house"', '"tourism"="hostel"'],
    "oficina": ['"shop"="car_repair"'],
    "mecanica": ['"shop"="car_repair"'],
    "auto repair": ['"shop"="car_repair"'],
    "autopecas": ['"shop"="car_parts"'],
    "escola": ['"amenity"="school"'],
    "faculdade": ['"amenity"="college"', '"amenity"="university"'],
    "floricultura": ['"shop"="florist"'],
    "loja de roupas": ['"shop"="clothes"'],
    "roupas": ['"shop"="clothes"'],
    "moveis": ['"shop"="furniture"'],
    "material de construcao": ['"shop"="hardware"', '"shop"="doityourself"'],
    "construcao": ['"shop"="hardware"', '"shop"="doityourself"'],
    "vidracaria": ['"craft"="glaziery"'],
    "serralheria": ['"craft"="metal_construction"'],
    "supermercado": ['"shop"="supermarket"'],
    "mercado": ['"shop"="supermarket"', '"shop"="convenience"'],
    "concessionaria": ['"shop"="car"'],
    "arquiteto": ['"office"="architect"'],
    "seguros": ['"office"="insurance"'],
    "agencia de viagens": ['"shop"="travel_agency"'],
}

WEBSITE_KEYS = ("website", "contact:website", "url", "brand:website")


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", text.lower()).strip()


def _tag_filters(segmento: str) -> list:
    seg = _norm(segmento)
    if seg in SEGMENT_TAGS:
        return SEGMENT_TAGS[seg]
    # Longest whole-word match first ("barbearia" must not match "bar")
    for key in sorted(SEGMENT_TAGS, key=len, reverse=True):
        if re.search(rf"\b{re.escape(key)}\b", seg):
            return SEGMENT_TAGS[key]
    # Unknown segment: match the business name (case-insensitive)
    safe = re.sub(r'[\\"]', "", segmento)
    return [f'"name"~"{safe}",i']


def _resolve_area(cidade: str, pais: str, session: requests.Session) -> int | None:
    """City name -> Overpass area id (3600000000 + relation id)."""
    r = session.get(NOMINATIM, params={
        "q": f"{cidade}, {COUNTRY.get(pais, '')}",
        "format": "json", "limit": 5, "featuretype": "city",
    }, timeout=20)
    r.raise_for_status()
    for place in r.json():
        if place.get("osm_type") == "relation":
            return 3600000000 + int(place["osm_id"])
    return None


def _domain(url: str) -> str:
    url = url.strip().split()[0] if url.strip() else ""
    url = re.sub(r"^[a-z]+://", "", url, flags=re.I)
    host = url.split("/")[0].split("?")[0].split(":")[0]
    host = re.sub(r"^www\.", "", host, flags=re.I).lower()
    return host if "." in host else ""


def _overpass(query: str, session: requests.Session) -> dict:
    """Run the query on the first public instance that answers (busy servers
    often return 429/502/503/504)."""
    errors = []
    for url in OVERPASS_INSTANCES:
        for attempt in range(2):
            try:
                r = session.post(url, data={"data": query}, timeout=90)
                if r.status_code in (429, 502, 503, 504):
                    errors.append(f"{url.split('/')[2]}: HTTP {r.status_code}")
                    time.sleep(3 * (attempt + 1))
                    continue
                r.raise_for_status()
                return r.json()
            except (requests.RequestException, ValueError) as exc:
                errors.append(f"{url.split('/')[2]}: {exc.__class__.__name__}")
                break
        print(f"[site-hunter] Overpass ocupado em {url.split('/')[2]}, tentando outro...", file=sys.stderr)
    raise RuntimeError("Nenhum servidor Overpass respondeu: " + "; ".join(errors))


def search_osm(segmento: str, cidade: str, max_results: int = 20, pais: str = "br") -> list:
    session = requests.Session()
    session.headers.update({"User-Agent": UA})

    area_id = _resolve_area(cidade, pais, session)
    if not area_id:
        raise RuntimeError(f"Cidade não encontrada no OpenStreetMap: {cidade}")
    time.sleep(1)  # Nominatim policy: max 1 request/second

    websites = "|".join(re.escape(k) for k in WEBSITE_KEYS)
    selectors = "".join(
        f'nwr[{flt}](area.a)[~"^({websites})$"~"."];' for flt in _tag_filters(segmento)
    )
    query = f"[out:json][timeout:60];area(id:{area_id})->.a;({selectors});out tags 300;"
    data = _overpass(query, session)

    domains, seen = [], set()
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        for key in WEBSITE_KEYS:
            d = _domain(tags.get(key, ""))
            if d and d not in seen and not _should_skip(d):
                seen.add(d)
                domains.append(d)
                break
        if len(domains) >= max_results:
            break
    return domains
