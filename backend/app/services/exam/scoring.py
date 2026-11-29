"""Pass mark and grade labels of an evaluated practice round."""

# Points of a practice round (B1 and B2) and its pass mark: 70 % of 75 points, i.e. 53 points.
MAX_SCORE = 75
PASS_PERCENTAGE = 70


PASS_SCORE = 53

# The standard telc B2 oral exam needs at least 60 % (45 of 75 points); the Eurasia practice keeps 70 %.
PASS_PERCENTAGE_TELC = 60
PASS_SCORE_TELC = 45


def pass_mark(telc: bool = False) -> tuple[int, int]:
    """(percentage, points) of the pass mark of a practice round."""
    return (PASS_PERCENTAGE_TELC, PASS_SCORE_TELC) if telc else (PASS_PERCENTAGE, PASS_SCORE)


def practice_grade_label(total_score: int, pass_score: int = PASS_SCORE) -> str:
    if total_score >= 68:
        return "Sehr starke Übung"
    if total_score >= 60:
        return "Starke Übung"
    if total_score >= pass_score:
        return "Persönliches Übungsziel erreicht"
    if total_score >= pass_score - 8:
        return "Gute Grundlage"
    return "Weiter üben"
