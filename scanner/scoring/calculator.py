def calculate_score(problems: list) -> int:
    return sum(p.get("score", 0) for p in problems)


def classify(score: int) -> str:
    if score <= 20:
        return "Excelente"
    elif score <= 40:
        return "Boa"
    elif score <= 60:
        return "Regular"
    elif score <= 80:
        return "Ruim"
    else:
        return "Crítica"
