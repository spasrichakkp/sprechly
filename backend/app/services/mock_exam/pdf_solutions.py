"""The solutions part of the Modelltest PDF, only for Teile whose results are revealed.

Per Teil: the points, every item with the learner's answer, the key, why and the
decisive line; the Hören transcripts; the Schreiben rating (criteria I–III, Leitpunkte,
quoted corrections, the learner's letter and an improved version). It reads the same
view the results page gets, so nothing is shown here that the browser could not show.
"""

from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import CondPageBreak, Flowable, KeepTogether, PageBreak, Spacer

from app.schemas.mock_exam import MockPaperView, MockSectionView
from app.services.mock_exam.pdf_layout import CONTENT_WIDTH, grid, heading, para, safe
from app.services.mock_exam.pdf_teile import points, reading

RIGHT = colors.HexColor("#1e7a46")
WRONG = colors.HexColor("#b3261e")
TF = {"r": "richtig", "f": "falsch"}


def answer_text(view: MockSectionView, number: int, letter: str) -> str:
    """The text behind an answer letter, so the solution reads "c) Neue Kurse für Senioren"."""
    if not letter:
        return "–"
    if view.skill == "hoeren":
        return TF.get(letter, letter)
    if letter == "x":
        return "x (keine passende Anzeige)"
    content = view.content or {}
    key = view.section.value
    if key == "lesen_1":
        pool = content.get("headlines")
    elif key == "lesen_3":
        pool = [{"letter": ad["letter"], "text": ad["title"]} for ad in content.get("ads", [])]
    elif key == "sprachbausteine_2":
        pool = content.get("words")
    else:  # Lesen 2 and Sprachbausteine 1: the options of this item
        items = content.get("questions") or content.get("gaps") or []
        pool = next((item.get("options") for item in items if item["number"] == number), None)
    hit = next((o for o in pool or [] if o["letter"] == letter), None)
    return f"{letter}) {hit['text']}" if hit else letter


def _items(view: MockSectionView) -> list[Flowable]:
    rows: list[list[object]] = [[para("Nr.", "cell_bold"), para("Ihre Antwort", "cell_bold"),
                                 para("Lösung", "cell_bold"), para("Ergebnis", "cell_bold")]]
    extra: list = []
    for item in view.results or []:
        row = len(rows)
        mark = "korrekt" if item["correct"] else "Fehler"
        rows.append([para(str(item["number"]), "number"), para(safe(answer_text(view, item["number"], item["given"])), "cell"),
                     para(safe(answer_text(view, item["number"], item["answer"])), "cell_bold"), para(mark, "cell_bold")])
        extra.append(("TEXTCOLOR", (3, row), (3, row), RIGHT if item["correct"] else WRONG))
        note = safe(item.get("explanation", ""))
        if item.get("evidence"):
            note += f"<br/><i>„{safe(item['evidence'])}“</i>"
        if note:
            rows.append(["", para(note, "small"), "", ""])
            extra += [("SPAN", (1, row + 1), (3, row + 1)), ("TOPPADDING", (0, row + 1), (-1, row + 1), 0)]
    widths = [12 * mm, (CONTENT_WIDTH - 32 * mm) / 2, (CONTENT_WIDTH - 32 * mm) / 2, 20 * mm]
    for row in range(1, len(rows)):
        if rows[row][0] == "":  # an explanation row belongs to the item above
            extra.append(("SPAN", (0, row - 1), (0, row)))
    return [grid(rows, widths, header=True, extra=extra)]


def _transcripts(view: MockSectionView) -> list[Flowable]:
    clips = (view.content or {}).get("clips", [])
    if not any(clip.get("lines") for clip in clips):
        return []
    story: list[Flowable] = [para("Hörtexte", "h3")]
    for clip in clips:
        lines = [para(f"<b>{safe(line['speaker'])}:</b> {safe(line['text'])}", "read") for line in clip.get("lines", [])]
        story += [KeepTogether([para(f"<b>{safe(clip['title'])}</b>", "body"), *lines[:2]]), *lines[2:], Spacer(1, 2 * mm)]
    return story


def _writing(view: MockSectionView) -> list[Flowable]:
    report = view.writing
    if report is None:
        return [para("Kein Text abgegeben.", "body")]
    story: list[Flowable] = [para(safe(report.message), "body")] if report.message else []
    if report.criteria:
        rows = [[para("Kriterium", "cell_bold"), para("Note", "cell_bold"), para("Kommentar", "cell_bold")]]
        rows += [[para(safe(c.get("title") or c.get("criterion")), "cell"), para(safe(c.get("grade")), "number"),
                  para(safe(c.get("comment", "")), "cell")] for c in report.criteria]
        rows += [[para(f"Zusatzpunkt: {label}", "cell"), para("+1", "number"), para("", "cell")]
                 for label, awarded in (("sprachliche Vielfalt", report.bonus_variety),
                                        ("inhaltlicher Umfang", report.bonus_scope)) if awarded]
        story += [grid(rows, [50 * mm, 14 * mm, CONTENT_WIDTH - 64 * mm], header=True), Spacer(1, 3 * mm)]
    tasks = (view.content or {}).get("tasks", [])
    task = next((t for t in tasks if t["letter"] == view.answers.get("task", "A")), tasks[0] if tasks else None)
    if report.off_topic:
        story += [para("Thema verfehlt: Der Text passt nicht zur Aufgabe, daher D in allen Kriterien.", "body")]
    if task and report.leitpunkte_covered:
        marks = "".join(
            f"<font color='{'#1e7a46' if done else '#b3261e'}'><b>{'+' if done else '-'}</b></font> {safe(point)}<br/>"
            for point, done in zip(task["leitpunkte"], report.leitpunkte_covered, strict=False)
        )
        if report.own_aspect:
            marks += "<font color='#1e7a46'><b>+</b></font> Eigener Aspekt, passend zur Situation<br/>"
        story += [para("Leitpunkte", "h3"), para(marks, "body")]
    if report.summary:
        story += [para("Rückmeldung", "h3"), para(safe(report.summary), "body")]
    if report.corrections:
        rows = [[para("Ihr Text", "cell_bold"), para("Korrektur", "cell_bold"), para("Warum", "cell_bold")]]
        rows += [[para(safe(c.original), "cell"), para(safe(c.corrected), "cell_bold"), para(safe(c.explanation), "small")]
                 for c in report.corrections]
        third = CONTENT_WIDTH / 3
        story += [para("Korrekturen", "h3"), grid(rows, [third, third, third], header=True)]
    if view.answers.get("text"):
        story += [para(f"Ihr Text <font size=9 color='#5b6472'>({report.word_count} Wörter)</font>", "h3"),
                  *reading(view.answers["text"])]
    if report.improved_version:
        story += [para("Verbesserte Fassung", "h3"), *reading(report.improved_version)]
    return story


def solutions_story(paper: MockPaperView) -> list[Flowable]:
    """Lösungen und Auswertung for every revealed Teil; empty while nothing is scored."""
    shown = [view for view in paper.sections if view.results is not None or view.writing is not None]
    if not shown:
        return []
    story: list[Flowable] = [PageBreak(), para("Auswertung", "kicker"),
                             heading("Lösungen und Auswertung", "teil", 0, "loesungen"), Spacer(1, 2 * mm)]
    if paper.total_score is not None:
        share = round(paper.total_score / paper.max_score * 100) if paper.max_score else 0
        verdict = {True: "bestanden", False: "nicht bestanden"}.get(paper.passed, "Schreiben nicht bewertet")
        story.append(para(f"Ergebnis: <b>{points(paper.total_score)}</b> von {points(paper.max_score)} Punkten "
                          f"({share} %) · bestanden ab {points(paper.pass_score or 0)} · <b>{verdict}</b>", "body"))
    rows = [[para("Prüfungsteil", "cell_bold"), para("Punkte", "cell_bold")]]
    rows += [[para(safe(f"{v.title}: {v.focus}"), "cell"), para(f"{points(v.score or 0)} / {points(v.max_score)}", "cell")]
             for v in shown]
    story += [Spacer(1, 3 * mm), grid(rows, [CONTENT_WIDTH - 40 * mm, 40 * mm], header=True)]
    for view in shown:
        story += [
            CondPageBreak(50 * mm), Spacer(1, 4 * mm),
            heading(f"{view.title}: {view.focus}", "h3", 1, f"loesung-{view.section.value}"),
            para(f"{points(view.score or 0)} von {points(view.max_score)} Punkten", "small"), Spacer(1, 2 * mm),
        ]
        story += _writing(view) if view.skill == "schreiben" else _items(view) + _transcripts(view)
    return story
