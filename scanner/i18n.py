"""Output localization.

The scanners emit Portuguese strings (the tool started in the Brazilian
market), and a few of them are used as keys internally (for example the
opportunity scorer looks for "Conversão - Sem WhatsApp"). To avoid touching
that logic, translation happens only at the output boundary: `localize()`
walks the final result and replaces known strings.

Supported languages: "en" (default) and "pt" (no-op).
"""
import re

EXACT = {
    # classifications
    "Excelente": "Excellent", "Boa": "Good", "Regular": "Fair",
    "Ruim": "Poor", "Crítica": "Critical",
    # priorities / category labels
    "Alta": "High", "Média": "Medium", "Baixa": "Low",
    "Acessibilidade": "Accessibility", "Boas Práticas": "Best Practices",
    # access
    "Acesso - Site fora do ar": "Access - Site is down",
    "Site inacessível. Sem resposta HTTP.": "Site unreachable. No HTTP response.",
    "Verifique se o domínio existe e está no ar.": "Check that the domain exists and is online.",
    "Republicar o site ou criar um novo.": "Republish the site or build a new one.",
    "Visitantes e o Google não encontram o site.": "Visitors and Google cannot find the site.",
    "Site gratuito do Google Meu Negócio (.negocio.site/.business.site), desativado pelo Google em 2024. A empresa está sem site.":
        "Free Google Business Profile site (.negocio.site/.business.site), shut down by Google in 2024. The business has no website.",
    "Criar um site próprio e atualizar o link no Perfil da Empresa no Google.":
        "Build a proper website and update the link on the Google Business Profile.",
    "Aviso - Proteção WAF/CDN detectada": "Notice - WAF/CDN protection detected",
    "Site protegido por WAF/CDN (ex: Cloudflare). Análise de conteúdo HTML limitada.":
        "Site is behind a WAF/CDN (e.g. Cloudflare). HTML content analysis is limited.",
    "Resultados de SEO, mobile e conversão podem ser imprecisos para este domínio.":
        "SEO, mobile and conversion results may be inaccurate for this domain.",
    # mobile
    "Mobile - Sem viewport": "Mobile - Missing viewport",
    "Meta viewport ausente. Site pode não ser responsivo para dispositivos móveis.":
        "Viewport meta tag missing. The site may not be responsive on mobile devices.",
    "Adicione: <meta name='viewport' content='width=device-width, initial-scale=1'>":
        "Add: <meta name='viewport' content='width=device-width, initial-scale=1'>",
    # security
    "Segurança - Sem HTTPS": "Security - No HTTPS",
    "Site não possui HTTPS. Dados trafegam sem criptografia.": "Site has no HTTPS. Data travels unencrypted.",
    "Instale um certificado SSL. Let's Encrypt oferece certificados gratuitos.":
        "Install an SSL certificate. Let's Encrypt offers free certificates.",
    "Segurança - SSL Expirado": "Security - SSL expired",
    "Renove o certificado SSL imediatamente.": "Renew the SSL certificate immediately.",
    "Segurança - SSL Expirando": "Security - SSL expiring",
    "Renove o certificado SSL o quanto antes.": "Renew the SSL certificate as soon as possible.",
    "Segurança - SSL Inválido": "Security - SSL invalid",
    "Certificado SSL inválido ou autoassinado.": "SSL certificate is invalid or self-signed.",
    "Instale um certificado SSL válido (ex: Let's Encrypt, gratuito).":
        "Install a valid SSL certificate (e.g. Let's Encrypt, free).",
    "Segurança - HSTS ausente": "Security - HSTS missing",
    "Header Strict-Transport-Security (HSTS) não configurado.": "Strict-Transport-Security (HSTS) header not set.",
    "Adicione: Strict-Transport-Security: max-age=31536000; includeSubDomains":
        "Add: Strict-Transport-Security: max-age=31536000; includeSubDomains",
    "Segurança - CSP ausente": "Security - CSP missing",
    "Content-Security-Policy não configurado. Site vulnerável a XSS.":
        "Content-Security-Policy not set. Site is exposed to XSS.",
    "Configure uma política CSP restritiva no servidor web.": "Configure a restrictive CSP on the web server.",
    "Segurança - X-Frame-Options ausente": "Security - X-Frame-Options missing",
    "X-Frame-Options não configurado. Site pode ser embutido em iframes (clickjacking).":
        "X-Frame-Options not set. The site can be embedded in iframes (clickjacking).",
    "Adicione: X-Frame-Options: SAMEORIGIN": "Add: X-Frame-Options: SAMEORIGIN",
    "Segurança - X-Content-Type-Options ausente": "Security - X-Content-Type-Options missing",
    "X-Content-Type-Options não configurado. Risco de MIME sniffing.":
        "X-Content-Type-Options not set. MIME sniffing risk.",
    "Adicione: X-Content-Type-Options: nosniff": "Add: X-Content-Type-Options: nosniff",
    # SEO
    "SEO - Title": "SEO - Title",
    "Página não possui tag <title>.": "Page has no <title> tag.",
    "Adicione uma tag <title> descritiva com 50-60 caracteres na seção <head>.":
        "Add a descriptive <title> tag of 50-60 characters in <head>.",
    "SEO - Meta Description": "SEO - Meta description",
    "Página não possui meta description.": "Page has no meta description.",
    "Adicione <meta name='description' content='...'> com 150-160 caracteres.":
        "Add <meta name='description' content='...'> with 150-160 characters.",
    "SEO - Heading (H1/H2)": "SEO - Heading (H1/H2)",
    "Página sem H1 ou H2. Estrutura de conteúdo incompleta.": "Page has no H1 or H2. Content structure is incomplete.",
    "Adicione um H1 ou H2 que descreva o conteúdo principal.": "Add an H1 or H2 describing the main content.",
    "Arquivo robots.txt ausente ou inválido.": "robots.txt is missing or invalid.",
    "Crie um arquivo robots.txt na raiz do domínio.": "Create a robots.txt file at the domain root.",
    "Sitemap XML não encontrado.": "XML sitemap not found.",
    "Gere e publique um sitemap.xml. Registre-o no Google Search Console.":
        "Generate and publish a sitemap.xml. Submit it in Google Search Console.",
    # conversion
    "Conversão - Sem formulário de contato": "Conversion - No contact form",
    "Nenhum formulário de contato detectado na página.": "No contact form detected on the page.",
    "Adicione um formulário de contato para capturar leads diretamente no site.":
        "Add a contact form to capture leads directly on the site.",
    "Conversão - Sem WhatsApp": "Conversion - No WhatsApp",
    "Nenhum link ou botão de WhatsApp encontrado.": "No WhatsApp link or button found.",
    "Adicione um botão de WhatsApp (wa.me ou api.whatsapp.com) para facilitar o contato.":
        "Add a WhatsApp button (wa.me or api.whatsapp.com) to make contact easier.",
    "Conversão - Sem CTA": "Conversion - No CTA",
    "Nenhum botão de call-to-action (CTA) encontrado.": "No call-to-action (CTA) button found.",
    "Adicione botões de ação claros: 'Solicitar orçamento', 'Fale conosco', 'Comprar agora'.":
        "Add clear action buttons: 'Request a quote', 'Contact us', 'Buy now'.",
    # technology
    "Atualize para a versão mais recente para corrigir vulnerabilidades de segurança.":
        "Update to the latest version to fix security vulnerabilities.",
    "Joomla 3.x chegou ao fim de vida. Atualize para Joomla 4+.": "Joomla 3.x reached end of life. Upgrade to Joomla 4+.",
    "Magento 1 chegou ao fim de vida em 2020. Migre para Magento 2.": "Magento 1 reached end of life in 2020. Migrate to Magento 2.",
    # report
    "Site fora do ar. Alto potencial como cliente: a empresa está sem site funcionando — contato pelo Google Maps ou redes sociais.":
        "Site is down. High potential as a client: the business has no working website. Reach out via Google Maps or social media.",
    "Site em excelente estado.": "Site is in excellent shape.",
    "Site em bom estado, com poucos ajustes.": "Site is in good shape, needs only minor tweaks.",
    "Site regular — algumas melhorias recomendadas.": "Site is fair — some improvements recommended.",
    "Site ruim — muitos problemas.": "Site is poor — many problems.",
    "Site crítico — revisão urgente.": "Site is critical — urgent review needed.",
    "Alto potencial como cliente: empresa ativa e fácil de contatar.": "High potential as a client: active business, easy to reach.",
    "Potencial médio como cliente.": "Medium potential as a client.",
    "Baixo potencial como cliente no momento.": "Low potential as a client for now.",
    "Segurança": "Security", "Conversão": "Conversion", "Tecnologia": "Technology", "Aviso": "Notice", "Acesso": "Access",
    # lead notes
    "Site do Google desativado em 2024: empresa sem site. Contato pelo Google Maps.":
        "Google free site shut down in 2024: business has no website. Contact via Google Maps.",
    "Site fora do ar. Contato pelo Google Maps ou redes sociais.": "Site is down. Contact via Google Maps or social media.",
    "Domínio inválido. Use o formato exemplo.com.br": "Invalid domain. Use the format example.com",
    "Falha detectada pelo Google Lighthouse.": "Failure detected by Google Lighthouse.",
}

PATTERNS = [
    (r"Certificado SSL expirado há (\d+) dias\.", r"SSL certificate expired \1 days ago."),
    (r"Certificado SSL expira em (\d+) dias\.", r"SSL certificate expires in \1 days."),
    (r"Tecnologia - (.+) desatualizado", r"Technology - \1 outdated"),
    (r"(.+) versão (\S+) detectada\. Versão antiga com vulnerabilidades conhecidas\.",
     r"\1 version \2 detected. Old version with known vulnerabilities."),
    (r"Segurança - Painel (.+) exposto", r"Security - \1 admin panel exposed"),
    (r"Painel administrativo do (.+) acessível publicamente\.", r"\1 admin panel is publicly accessible."),
    (r"Restrinja o acesso a (\S+) por IP ou adicione proteção extra \(2FA, firewall\)\.",
     r"Restrict access to \1 by IP or add extra protection (2FA, firewall)."),
    (r"A página inicial responde HTTP (\d+)\. Visitantes e o Google não encontram o site\.",
     r"The homepage returns HTTP \1. Visitors and Google cannot find the site."),
]
_COMPILED = [(re.compile(p), r) for p, r in PATTERNS]
_CAT_WORDS = {"Segurança": "Security", "Conversão": "Conversion", "Tecnologia": "Technology",
              "Aviso": "Notice", "Acesso": "Access"}

# PageSpeed (Lighthouse) suggestions are keyed by audit id, translated separately.
SUGGESTIONS_EN = {
    "largest-contentful-paint": "Optimize images (WebP/AVIF), use a CDN, reduce server TTFB.",
    "total-blocking-time": "Reduce third-party JavaScript. Use code splitting and web workers.",
    "cumulative-layout-shift": "Set dimensions on images and iframes. Avoid inserting content above the fold.",
    "first-contentful-paint": "Eliminate render-blocking resources. Preload fonts and inline critical CSS.",
    "speed-index": "Optimize the critical rendering path. Minimize CSS/JS above the fold.",
    "render-blocking-resources": "Move JS to the end of body with async/defer. Inline critical CSS.",
    "unused-javascript": "Remove or defer unused JS. Lazy-load components.",
    "unused-css-rules": "Remove unused CSS with PurgeCSS or similar.",
    "uses-optimized-images": "Convert to WebP/AVIF. Compress images losslessly.",
    "uses-responsive-images": "Use srcset and sizes to serve right-sized images per device.",
    "uses-text-compression": "Enable Gzip or Brotli on the web server.",
    "uses-long-cache-ttl": "Set Cache-Control with a long max-age for static assets.",
    "efficient-animated-content": "Replace GIFs with WebM/MP4 video.",
    "uses-rel-preconnect": "Add <link rel='preconnect'> for critical third-party origins.",
    "server-response-time": "High TTFB. Investigate slow server, database or hosting.",
    "meta-description": "Add <meta name='description'> with 150-160 characters.",
    "document-title": "Add a descriptive <title> of 50-60 characters.",
    "viewport": "Add <meta name='viewport' content='width=device-width, initial-scale=1'>.",
    "tap-targets": "Buttons and links should be at least 48x48px with enough spacing.",
    "image-alt": "Add a descriptive alt attribute to every image.",
    "color-contrast": "Ensure a minimum 4.5:1 contrast ratio between text and background.",
    "is-on-https": "Move the site to HTTPS with a valid SSL certificate.",
    "uses-http2": "Configure the server for HTTP/2 or HTTP/3.",
    "no-vulnerable-libraries": "Update JavaScript libraries with known vulnerabilities.",
    "link-text": "Use descriptive link text; avoid 'click here' or 'read more'.",
    "canonical": "Add a canonical tag to avoid duplicate content.",
    "robots-txt": "Fix robots.txt so indexing works correctly.",
    "aria-required-attr": "Fix missing ARIA attributes on interactive elements.",
    "button-name": "Buttons need accessible text or an aria-label.",
    "duplicate-id-active": "Fix duplicate IDs on interactive elements.",
    "crawlable-anchors": "Links need a valid href and descriptive text for indexing.",
    "plugins": "Remove obsolete plugins (Flash, Silverlight); modern browsers don't support them.",
    "doctype": "Add <!DOCTYPE html> at the top of the HTML.",
    "charset": "Declare the charset with <meta charset='UTF-8'>.",
    "geolocation-on-start": "Don't request geolocation automatically on page load.",
    "notification-on-start": "Don't request notification permission automatically on load.",
    "errors-in-console": "Fix JavaScript errors logged in the browser console.",
    "image-aspect-ratio": "Set explicit width and height on images to avoid CLS.",
    "font-display": "Use font-display:swap or optional in @font-face to avoid FOIT.",
    "third-party-summary": "Audit and remove third-party scripts with a high performance cost.",
    "bootup-time": "Reduce JavaScript execution time. Minify or split large bundles.",
    "mainthread-work-breakdown": "Offload heavy main-thread work to web workers or async tasks.",
    "uses-passive-listeners": "Use {passive:true} on scroll/touch listeners for smoother scrolling.",
}


def _suggestion_map() -> dict:
    # Lighthouse suggestions live in the performance checker (Portuguese);
    # pair them with the English versions above by audit id.
    try:
        from scanner.performance.checker import SUGGESTIONS as PT
    except Exception:
        return {}
    return {PT[k]: v for k, v in SUGGESTIONS_EN.items() if k in PT}


EXACT.update(_suggestion_map())


def _tr_str(s: str) -> str:
    if s in EXACT:
        return EXACT[s]
    for rx, repl in _COMPILED:
        if rx.fullmatch(s):
            return rx.sub(repl, s)
    # Lead notes: "check; check; check"
    if "; " in s:
        parts = s.split("; ")
        out = [_tr_str(p) for p in parts]
        if out != parts:
            return "; ".join(out)
    # Composed sentences (report summary = state + potential)
    if " " in s:
        t = s
        for k in _LONG_KEYS:
            if k in t:
                t = t.replace(k, EXACT[k])
        if t != s:
            return t
    # "Category - detail" where only the category is Portuguese
    head, sep, tail = s.partition(" - ")
    if sep and head in _CAT_WORDS:
        return f"{_CAT_WORDS[head]} - {tail}"
    return s


_LONG_KEYS = sorted((k for k in EXACT if len(k) >= 20), key=len, reverse=True)


def localize(obj, lang: str = "en"):
    """Return a copy of obj (dicts/lists/strings) with known strings translated."""
    if lang != "en":
        return obj
    if isinstance(obj, str):
        return _tr_str(obj)
    if isinstance(obj, list):
        return [localize(x, lang) for x in obj]
    if isinstance(obj, dict):
        return {k: localize(v, lang) for k, v in obj.items()}
    return obj
