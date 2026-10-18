"""Pass mark and grade labels of an evaluated practice round."""

# Points of a practice round (B1 and B2) and its pass mark: 70 % of 75 points, i.e. 53 points.
MAX_SCORE = 75
PASS_PERCENTAGE = 70


PASS_SCORE = 53


def practice_grade_label(total_score: int) -> str:
    if total_score >= 68:
        return "Sehr starke Übung"
    if total_score >= 60:
        return "Starke Übung"
    if total_score >= PASS_SCORE:
        return "Persönliches Übungsziel erreicht"
    if total_score >= 45:
        return "Gute Grundlage"
    return "Weiter üben"
