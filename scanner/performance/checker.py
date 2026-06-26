import os
import re
import requests

PAGESPEED_API = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"

FAIL_THRESHOLD = 0.9  # audits below this score are flagged

CATEGORY_LABELS = {
    "performance": "Performance",
    "seo": "SEO (Lighthouse)",
    "accessibility": "Acessibilidade",
    "best-practices": "Boas Práticas",
}

PENALTY = {"Alta": 20, "Média": 10, "Baixa": 5}

# Weight thresholds for performance category priority
WEIGHT_HIGH = 20  # LCP=25, TBT=30, CLS=25
WEIGHT_MED = 8    # SI=10, FCP=10

SUGGESTIONS = {
    "largest-contentful-paint": "Otimize imagens (WebP/AVIF), use CDN, reduza TTFB do servidor.",
    "total-blocking-time": "Reduza JavaScript de terceiros. Use code splitting e web workers.",
    "cumulative-layout-shift": "Defina dimensões em imagens e iframes. Evite conteúdo inserido acima do fold.",
    "first-contentful-paint": "Elimine recursos bloqueantes. Use preload para fontes e CSS crítico.",
    "speed-index": "Otimize Critical Rendering Path. Minimize CSS/JS acima do fold.",
    "render-blocking-resources": "Mova JS para final do body com async/defer. Inline CSS crítico.",
    "unused-javascript": "Remova ou adie JS não utilizado. Implemente lazy loading de componentes.",
    "unused-css-rules": "Remova CSS não utilizado com PurgeCSS ou equivalente.",
    "uses-optimized-images": "Converta para WebP/AVIF. Comprima imagens sem perda de qualidade.",
    "uses-responsive-images": "Use srcset e sizes para servir imagens no tamanho correto por dispositivo.",
    "uses-text-compression": "Habilite Gzip ou Brotli no servidor web.",
    "uses-long-cache-ttl": "Configure Cache-Control com max-age longo para assets estáticos.",
    "efficient-animated-content": "Substitua GIFs por vídeo WebM/MP4.",
    "uses-rel-preconnect": "Adicione <link rel='preconnect'> para origens críticas externas.",
    "server-response-time": "TTFB alto. Investigue lentidão no servidor, banco de dados ou hosting.",
    "meta-description": "Adicione <meta name='description'> com 150–160 caracteres.",
    "document-title": "Adicione <title> descritivo com 50–60 caracteres.",
    "viewport": "Adicione <meta name='viewport' content='width=device-width, initial-scale=1'>.",
    "tap-targets": "Botões e links devem ter no mínimo 48×48px com espaçamento adequado.",
    "image-alt": "Adicione atributo alt descritivo em todas as imagens.",
    "color-contrast": "Garanta contraste mínimo de 4.5:1 entre texto e fundo.",
    "is-on-https": "Migre o site para HTTPS com certificado SSL válido.",
    "uses-http2": "Configure o servidor para usar HTTP/2 ou HTTP/3.",
    "no-vulnerable-libraries": "Atualize bibliotecas JavaScript com vulnerabilidades conhecidas.",
    "link-text": "Use texto descritivo em links, evite 'clique aqui' ou 'saiba mais'.",
    "canonical": "Adicione tag canonical para evitar conteúdo duplicado.",
    "robots-txt": "Corrija o arquivo robots.txt para permitir indexação correta.",
    "aria-required-attr": "Corrija atributos ARIA ausentes em elementos interativos.",
    "button-name": "Botões devem ter texto acessível ou aria-label.",
    "duplicate-id-active": "Corrija IDs duplicados em elementos interativos da página.",
    "crawlable-anchors": "Links devem ter href válido e texto descritivo para indexação.",
    "plugins": "Remova plugins obsoletos (Flash, Silverlight). Não são suportados em navegadores modernos.",
    "doctype": "Adicione <!DOCTYPE html> no início do HTML.",
    "charset": "Defina charset com <meta charset='UTF-8'>.",
    "geolocation-on-start": "Não solicite geolocalização automaticamente ao carregar a página.",
    "notification-on-start": "Não solicite permissão de notificação automaticamente ao carregar.",
    "errors-in-console": "Corrija erros JavaScript registrados no console do navegador.",
    "image-aspect-ratio": "Defina width e height explícitos em imagens para evitar CLS.",
    "font-display": "Use font-display:swap ou optional em @font-face para evitar FOIT.",
    "third-party-summary": "Audite e remova scripts de terceiros com alto custo de performance.",
    "bootup-time": "Reduza o tempo de execução de JavaScript. Minimize ou divida bundles grandes.",
    "mainthread-work-breakdown": "Distribua trabalho pesado da main thread com web workers ou tarefas assíncronas.",
    "uses-passive-listeners": "Use {passive:true} em event listeners de scroll/touch para melhor scroll.",
}

_MD_LINK_RE = re.compile(r'\[([^\]]+)\]\([^)]+\)')
_BACKTICK_RE = re.compile(r'`([^`]+)`')


def _clean(text: str) -> str:
    text = _MD_LINK_RE.sub(r'\1', text)
    text = _BACKTICK_RE.sub(r'\1', text)
    sentences = text.split('. ')
    cleaned = '. '.join(sentences[:2]).strip(' .')
    return cleaned + '.' if cleaned else ''


def check_pagespeed(url: str) -> dict:
    """
    Calls PageSpeed Insights API (mobile strategy).

    Requires PAGESPEED_API_KEY env var. Returns empty result when missing or on error.

    Returns:
        {
            "problems": list,   # standard problem format + priority/impact/source fields
            "scores": dict,     # {"performance": int, "seo": int, ...} — 0-100
        }
    """
    api_key = os.getenv("PAGESPEED_API_KEY", "")
    if not api_key:
        return {"problems": [], "scores": {}}

    try:
        r = requests.get(
            PAGESPEED_API,
            params={"url": url, "key": api_key, "strategy": "mobile"},
            timeout=30,
        )
        if r.status_code != 200:
            return {"problems": [], "scores": {}}
        data = r.json()
    except Exception:
        return {"problems": [], "scores": {}}

    lhr = data.get("lighthouseResult", {})
    audits = lhr.get("audits", {})
    categories = lhr.get("categories", {})

    # Build performance audit weight map from auditRefs
    perf_weights: dict[str, int] = {
        ref["id"]: ref.get("weight", 0)
        for ref in categories.get("performance", {}).get("auditRefs", [])
    }

    # Category-level scores (0-100)
    scores: dict[str, int] = {
        cat_id.replace("-", "_"): round(cat_data["score"] * 100)
        for cat_id, cat_data in categories.items()
        if cat_data.get("score") is not None
    }

    problems: list[dict] = []

    for cat_id, cat_data in categories.items():
        cat_label = CATEGORY_LABELS.get(cat_id, cat_id)

        for ref in cat_data.get("auditRefs", []):
            audit_id = ref["id"]
            audit = audits.get(audit_id, {})

            if audit.get("scoreDisplayMode") in ("notApplicable", "manual", "informative", "not_applicable"):
                continue

            audit_score = audit.get("score")
            if audit_score is None or audit_score >= FAIL_THRESHOLD:
                continue

            display_value = audit.get("displayValue", "")
            raw_desc = audit.get("description", "")
            description = _clean(raw_desc) if raw_desc else "Falha detectada pelo Google Lighthouse."
            suggestion = SUGGESTIONS.get(audit_id, description)

            if cat_id == "performance":
                weight = perf_weights.get(audit_id, 0)
                priority = "Alta" if weight >= WEIGHT_HIGH else ("Média" if weight >= WEIGHT_MED else "Baixa")
            else:
                priority = "Alta" if audit_score < 0.5 else ("Média" if audit_score < 0.8 else "Baixa")

            problems.append({
                "check": f"{cat_label} — {audit.get('title', audit_id)}",
                "score": PENALTY[priority],
                "description": description,
                "suggestion": suggestion,
                "priority": priority,
                "impact": display_value,
                "source": "pagespeed",
            })

    return {"problems": problems, "scores": scores}
