"""
Smart report generation — prioritizes problems by ROI and business impact.
"""


def generate_report(scan_result: dict) -> dict:
    """
    Takes scan result, generates:
    - Prioritized action list
    - Impact rating
    - Effort to fix
    - Business context
    """
    problems = scan_result.get("problems", [])
    score = scan_result.get("score", 0)
    opp = scan_result.get("opportunity_score", 0)

    # Categorize by type + prioritize by ROI
    priorities = _prioritize_problems(problems)

    return {
        "domain": scan_result["domain"],
        "score": score,
        "opportunity": opp,
        "summary": _generate_summary(score, opp, scan_result.get("site_down", False)),
        "action_plan": priorities,
        "quick_wins": [p for p in priorities if p["effort"] == "low"],
        "total_problems": len(problems),
        "total_score": sum(p.get("score", 0) for p in problems),
    }


def _generate_summary(score: int, opp: int, site_down: bool = False) -> str:
    """Generate human-readable summary."""
    if site_down:
        return ("Site fora do ar. Alto potencial como cliente: a empresa está sem site "
                "funcionando — contato pelo Google Maps ou redes sociais.")
    if score <= 20:
        state = "Site em excelente estado."
    elif score <= 40:
        state = "Site em bom estado, com poucos ajustes."
    elif score <= 60:
        state = "Site regular — algumas melhorias recomendadas."
    elif score <= 80:
        state = "Site ruim — muitos problemas."
    else:
        state = "Site crítico — revisão urgente."

    if opp >= 70:
        potential = "Alto potencial como cliente: empresa ativa e fácil de contatar."
    elif opp >= 40:
        potential = "Potencial médio como cliente."
    else:
        potential = "Baixo potencial como cliente no momento."

    return f"{state} {potential}"


def _prioritize_problems(problems: list) -> list:
    """
    Sort problems by business impact (ROI).
    ROI = impact × frequency / effort
    """
    impact_map = {
        # Segurança = high impact, must fix
        "Segurança": {"impact": 9, "effort": "medium"},
        # SEO = high impact for discovery
        "SEO": {"impact": 8, "effort": "high"},
        # HTTPS = high impact for trust
        "HTTPS": {"impact": 9, "effort": "low"},
        # Mobile = high impact for conversion
        "Mobile": {"impact": 8, "effort": "medium"},
        # Conversão = direct impact on leads
        "Conversão": {"impact": 9, "effort": "low"},
        # Aviso = low priority
        "Aviso": {"impact": 1, "effort": "low"},
    }

    rated = []
    for p in problems:
        check = p["check"]
        category = check.split(" - ")[0]  # "Segurança - HSTS" → "Segurança"

        meta = impact_map.get(category, {"impact": 5, "effort": "high"})
        roi = (meta["impact"] * p.get("score", 5)) / (1 if meta["effort"] == "low" else 2 if meta["effort"] == "medium" else 3)

        rated.append({
            **p,
            "roi": roi,
            "impact": meta["impact"],
            "effort": meta["effort"],
            "category": category,
        })

    # Sort by ROI descending
    rated.sort(key=lambda x: x["roi"], reverse=True)

    return rated


def _build_checklist(problems: list) -> list:
    """Create step-by-step checklist."""
    return [
        {
            "step": i + 1,
            "problem": p["check"],
            "effort": p.get("effort", "unknown"),
            "action": p["suggestion"],
        }
        for i, p in enumerate(problems[:10])  # top 10 only
    ]
