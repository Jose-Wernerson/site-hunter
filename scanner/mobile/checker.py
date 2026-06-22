from bs4 import BeautifulSoup


def check_mobile(soup: BeautifulSoup) -> list:
    """
    Check mobile-friendliness. Only penalize if no viewport.
    If viewport exists, assume site is responsive (minimal check).
    """
    problems = []

    viewport = soup.find("meta", attrs={"name": "viewport"})
    if not viewport or not viewport.get("content", "").strip():
        problems.append({
            "check": "Mobile - Sem viewport",
            "score": 10,
            "description": "Meta viewport ausente. Site pode não ser responsivo para dispositivos móveis.",
            "suggestion": "Adicione: <meta name='viewport' content='width=device-width, initial-scale=1'>",
        })

    return problems
