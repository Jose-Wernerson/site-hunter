import re
from bs4 import BeautifulSoup


def check_conversion(soup: BeautifulSoup, html: str) -> list:
    problems = []

    if not _has_form(soup):
        problems.append({
            "check": "Conversão - Sem formulário de contato",
            "score": 5,
            "description": "Nenhum formulário de contato detectado na página.",
            "suggestion": "Adicione um formulário de contato para capturar leads diretamente no site.",
        })

    if not _has_whatsapp(html):
        problems.append({
            "check": "Conversão - Sem WhatsApp",
            "score": 5,
            "description": "Nenhum link ou botão de WhatsApp encontrado.",
            "suggestion": "Adicione um botão de WhatsApp (wa.me ou api.whatsapp.com) para facilitar o contato.",
        })

    if not _has_cta(soup, html):
        problems.append({
            "check": "Conversão - Sem CTA",
            "score": 5,
            "description": "Nenhum botão de call-to-action (CTA) encontrado.",
            "suggestion": "Adicione botões de ação claros: 'Solicitar orçamento', 'Fale conosco', 'Comprar agora'.",
        })

    return problems


def _has_form(soup: BeautifulSoup) -> bool:
    """Check for contact form (input + submit button)."""
    forms = soup.find_all("form")
    for form in forms:
        inputs = form.find_all(["input", "textarea"])
        # At least one text/email input + a submit button = contact form
        has_text = any(i.get("type", "text") in ("text", "email", "tel", "") for i in inputs)
        has_submit = form.find(["button", "input"], attrs={"type": "submit"}) or \
                     form.find("button")
        if has_text and has_submit:
            return True
    return False


def _has_whatsapp(html: str) -> bool:
    """Detect WhatsApp links/buttons anywhere in HTML or JS."""
    patterns = [
        r"wa\.me/",
        r"api\.whatsapp\.com",
        r"web\.whatsapp\.com",
        r"whatsapp://",
        r"whatsapp",
        r"zap\s*\(",  # Common JS function
        r"openWhatsApp",
    ]
    html_lower = html.lower()
    # Be generous — accept various formats
    return any(re.search(p, html_lower) for p in patterns)


def _has_cta(soup: BeautifulSoup, html: str) -> bool:
    """Detect CTA buttons — in DOM or in JS strings."""
    cta_keywords = [
        "orçamento", "orcamento", "contato", "fale conosco", "solicitar",
        "comprar", "compre", "agendar", "agende", "começar", "comece",
        "cadastrar", "cadastre", "assinar", "assine", "saiba mais",
        "ver planos", "contratar", "quero", "pedir", "agende uma",
        "quote", "contact", "get started", "buy now", "sign up", "learn more",
    ]

    # Check DOM buttons
    buttons = soup.find_all(["a", "button"])
    for btn in buttons:
        text = btn.get_text(strip=True).lower()
        if any(kw in text for kw in cta_keywords):
            return True

    # Check HTML/JS for CTA patterns
    html_lower = html.lower()
    for kw in cta_keywords:
        if kw in html_lower:
            return True

    return False
