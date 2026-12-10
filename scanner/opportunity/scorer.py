def calculate_opportunity(scan_result: dict) -> int:
    """
    Scores how likely this company is to become a client.
    Higher = better prospect.

    Criteria (user-defined):
      Site ruim (score >= 61)  → +40
      Site regular (41-60)     → +20
      Instagram encontrado     → +20
      WhatsApp encontrado      → +20
      Formulário encontrado    → +10
      Telefone encontrado      → +10
      Email encontrado         → +10
    """
    score = 0

    # Site offline (or dead Google free site): the clearest need there is.
    # No contacts can be read from a dead page, so don't let that sink it.
    if scan_result.get("site_down"):
        return 70

    # Bad site = they need our services
    tech = scan_result.get("score", 0)
    if tech >= 61:
        score += 40
    elif tech >= 41:
        score += 20
    elif tech >= 21:
        score += 10

    # Social media = they value digital, are reachable
    platforms = {s["platform"] for s in scan_result.get("social_links", [])}
    if "instagram" in platforms:
        score += 20
    if "facebook" in platforms:
        score += 5

    # Check what conversion elements were found
    # (absence adds to tech score; presence detected as inverse)
    problem_checks = {p["check"] for p in scan_result.get("problems", [])}

    if "Conversão - Sem WhatsApp" not in problem_checks:
        score += 20  # has WhatsApp = reachable
    if "Conversão - Sem formulário de contato" not in problem_checks:
        score += 10  # has form = values lead capture

    if scan_result.get("phones"):
        score += 10
    if scan_result.get("emails"):
        score += 10

    return min(score, 100)
