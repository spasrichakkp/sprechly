"""The Aufgabenheft part of the Modelltest PDF: one section per Teil and the Antwortbogen.

Everything is drawn from the public view of a Teil (``MockSectionView``), so the PDF
never shows more than the browser may see: no keys and no Hören transcripts before
the Teil is scored (those go into the solutions, ``pdf_solutions.py``).
"""

import re
from typing import Any

from reportlab.lib.units import mm
from reportlab.platypus import CondPageBreak, Flowable, KeepTogether, Spacer

from app.models.mock_exam import MockSection
from app.schemas.mock_exam import MockSectionView
from app.services.mock_exam.pdf_layout import (
    CONTENT_WIDTH,
    INK,
    SOFT,
    WritingLines,
    box,
    bullet,
    grid,
    heading,
    multiline,
    para,
    safe,
)
from app.services.mock_exam.views import neutral_clip_title

GAP = re.compile(r"\[(\d{1,2})\]")
FORMALITY = {"informell": "persönlich (du)", "halbformell": "halbformell (Sie)", "formell": "formell (Sie)"}
PLAYS = {1: "einmal", 2: "zweimal"}
NOT_READY = "Dieser Teil ist noch nicht erstellt. Öffne die Schriftliche Prüfung in Sprechly, dann schreibt Mira ihn."


def points(value: float) -> str:
    """German number: 25 or 12,5."""
    return f"{value:g}".replace(".", ",")


def clip_file_name(section: MockSection, index: int, clips: int) -> str:
    """The name of a Hören text in the audio download (without extension)."""
    teil = section.value.rsplit("_", 1)[-1]
    return f"Hoeren-Teil-{teil}-Gespraech" if clips == 1 else f"Hoeren-Teil-{teil}-Text-{index + 1}"


def item_range(view: MockSectionView) -> str:
    if not view.item_count:
        return f"{points(view.max_score)} Punkte"
    last = view.first_item + view.item_count - 1
    return f"Aufgaben {view.first_item}–{last} · {points(view.max_score)} Punkte"


def reading(text: str, style: str = "read") -> list[Flowable]:
    """A model text as paragraphs: blank lines start one, single line breaks are kept."""
    blocks = [block for block in re.split(r"\n\s*\n", str(text or "").strip()) if block.strip()]
    return [para(multiline(block), style) for block in blocks]


def _gapped(text: str) -> list[Flowable]:
    def marked(block: str) -> str:
        parts = GAP.split(block)  # text, number, text, number, …
        return "".join(
            f"<b>({part})</b>&nbsp;__________" if index % 2 else safe(part) for index, part in enumerate(parts)
        ).replace("\n", "<br/>")

    blocks = [block for block in re.split(r"\n\s*\n", str(text or "").strip()) if block.strip()]
    return [para(marked(block.strip()), "read") for block in blocks]


def _blank_cells(rows: int, first_col: int, last_col: int) -> list:
    """Make the answer cells of a table look like boxes to tick or fill in."""
    return [("BOX", (col, row), (col, row), 0.8, INK) for row in range(1, rows) for col in range(first_col, last_col + 1)]


def _lesen_1(content: dict[str, Any]) -> list[Flowable]:
    headlines = grid(
        [[para(safe(h["letter"]), "letter"), para(safe(h["text"]), "cell")] for h in content["headlines"]],
        [10 * mm, CONTENT_WIDTH - 10 * mm],
    )
    story: list[Flowable] = [para("Überschriften", "h3"), headlines, para("Texte", "h3")]
    for text in content["texts"]:
        row = grid(
            [[para(str(text["number"]), "number"), reading(text["text"]), para("Überschrift:", "small")]],
            [10 * mm, CONTENT_WIDTH - 38 * mm, 28 * mm],
        )
        story += [KeepTogether([row]), Spacer(1, 3 * mm)]
    return story


def _lesen_2(content: dict[str, Any]) -> list[Flowable]:
    story: list[Flowable] = [para(safe(content["title"]), "read_title"), *reading(content["text"]), para("Aufgaben", "h3")]
    for question in content["questions"]:
        rows = [["", para(safe(o["letter"]), "letter"), para(safe(o["text"]), "cell")] for o in question["options"]]
        options = grid([[para(str(question["number"]), "number"), para(safe(question["stem"]), "cell_bold"), ""], *rows],
                       [10 * mm, 8 * mm, CONTENT_WIDTH - 18 * mm],
                       extra=[("SPAN", (1, 0), (2, 0)), *_blank_cells(len(rows) + 1, 0, 0)])
        story += [KeepTogether([options]), Spacer(1, 3 * mm)]
    return story


def _lesen_3(content: dict[str, Any]) -> list[Flowable]:
    rows = [[para("Nr.", "cell_bold"), para("Situation", "cell_bold"), para("Anzeige", "cell_bold")]]
    rows += [[para(str(s["number"]), "number"), para(safe(s["text"]), "cell"), ""] for s in content["situations"]]
    story: list[Flowable] = [
        para("Situationen", "h3"),
        grid(rows, [12 * mm, CONTENT_WIDTH - 34 * mm, 22 * mm], header=True, extra=_blank_cells(len(rows), 2, 2)),
        para("Wenn zu einer Situation keine Anzeige passt, schreiben Sie x.", "small"),
        CondPageBreak(60 * mm),
        para("Anzeigen", "h3"),
    ]
    cards = [[para(f"<b>{safe(ad['letter'])}</b> · <b>{safe(ad['title'])}</b>", "cell"), *reading(ad["text"], "cell")]
             for ad in content["ads"]]
    pairs = [cards[index:index + 2] + ([""] if index + 1 >= len(cards) else []) for index in range(0, len(cards), 2)]
    story.append(grid(pairs, [CONTENT_WIDTH / 2, CONTENT_WIDTH / 2]))
    return story


def _sprachbausteine_1(content: dict[str, Any]) -> list[Flowable]:
    story: list[Flowable] = [para(safe(content["title"]), "read_title")] if content.get("title") else []
    story += _gapped(content["text"])
    width = (CONTENT_WIDTH - 14 * mm) / 3
    rows = [[para("Lücke", "cell_bold"), para("a", "letter"), para("b", "letter"), para("c", "letter")]]
    rows += [[para(str(gap["number"]), "number"), *[para(safe(o["text"]), "cell") for o in gap["options"][:3]],
              *[""] * (3 - len(gap["options"][:3]))] for gap in content["gaps"]]
    story += [CondPageBreak(50 * mm), para("Welches Wort passt?", "h3"),
              grid(rows, [14 * mm, width, width, width], header=True)]
    return story


def _sprachbausteine_2(content: dict[str, Any]) -> list[Flowable]:
    words = content["words"]
    cells = [[para(safe(w["letter"]), "letter"), para(safe(w["text"]), "cell")] for w in words]
    rows = [sum(cells[index:index + 3], []) for index in range(0, len(cells), 3)]
    rows = [row + [""] * (6 - len(row)) for row in rows]
    column = (CONTENT_WIDTH - 24 * mm) / 3
    story: list[Flowable] = [para("Wörter", "h3"), grid(rows, [8 * mm, column] * 3), Spacer(1, 4 * mm)]
    if content.get("title"):
        story.append(para(safe(content["title"]), "read_title"))
    return story + _gapped(content["text"])


def _hoeren(view: MockSectionView) -> list[Flowable]:
    content = view.content or {}
    clips = content.get("clips", [])
    times = PLAYS.get(view.plays, f"{view.plays}-mal")
    story: list[Flowable] = [para(f"Sie hören jeden Text <b>{times}</b>. Die Audiodateien sind im Audio-Download "
                                  "(ZIP) dieser Prüfung.", "small")]
    for clip in clips:
        name = clip_file_name(view.section, clip["index"], len(clips))
        statements = [s for s in content.get("statements", []) if s["clip"] == clip["index"]]
        rows = [[para("Nr.", "cell_bold"), para("Aussage", "cell_bold"), para("richtig", "cell_bold"),
                 para("falsch", "cell_bold")]]
        rows += [[para(str(s["number"]), "number"), para(safe(s["text"]), "cell"), "", ""] for s in statements]
        table = grid(rows, [12 * mm, CONTENT_WIDTH - 50 * mm, 19 * mm, 19 * mm], header=True,
                     extra=_blank_cells(len(rows), 2, 3))
        # Always the neutral title here, even once scored: the real one is in the solutions with the transcript.
        neutral = neutral_clip_title(clip["index"], len(clips))
        title = f"{safe(neutral)} <font size=8.5 color='#5b6472'>· Audiodatei: {safe(name)}</font>"
        story += [KeepTogether([para(title, "h3"), table])]
    return story


def _schreiben(view: MockSectionView) -> list[Flowable]:
    content = view.content or {}
    tasks = content.get("tasks", [])
    story: list[Flowable] = []
    for task in tasks:
        label = f"Aufgabe {task['letter']}: " if len(tasks) > 1 else ""
        story += [
            para(f"{safe(label)}{safe(task['title'])}", "h3"),
            box([para(multiline(task["situation"]), "read")]),
            Spacer(1, 3 * mm),
            para(safe(task["task"]), "body"),
            para(f"Form: {safe(FORMALITY.get(task['formality'], task['formality']))}", "small"),
            Spacer(1, 2 * mm),
            para(f"{safe(content.get('leitpunkte_rule', 'Schreiben Sie etwas zu allen vier Punkten'))}:", "cell_bold"),
            *[bullet(safe(point)) for point in task["leitpunkte"]],
        ]
    words = content.get("min_words")  # None at B1: telc gives no word count
    choose = "Wählen Sie Aufgabe A oder B. " if len(tasks) > 1 else ""
    target = f"Ziel: etwa {words} Wörter. " if words else ""
    story += [CondPageBreak(90 * mm), para("Ihr Text", "h3"),
              para(f"{choose}{target}Vergessen Sie {safe(content.get('frame', 'Ort, Datum, Anrede und Gruß'))} nicht.",
                   "small"),
              Spacer(1, 4 * mm), WritingLines(24)]
    return story


BUILDERS = {
    MockSection.LESEN_1: _lesen_1,
    MockSection.LESEN_2: _lesen_2,
    MockSection.LESEN_3: _lesen_3,
    MockSection.SPRACHBAUSTEINE_1: _sprachbausteine_1,
    MockSection.SPRACHBAUSTEINE_2: _sprachbausteine_2,
}


def teil_story(view: MockSectionView, toc_level: int) -> list[Flowable]:
    """One Teil: its heading, telc instruction and material (or a note that it is not written yet)."""
    story: list[Flowable] = [
        para(safe(item_range(view)), "kicker"),
        heading(f"{view.title}: {view.focus}", "teil", toc_level, f"teil-{view.section.value}"),
        Spacer(1, 2 * mm),
        box([para(safe(view.instruction), "body")]),
        Spacer(1, 2 * mm),
    ]
    if not view.content:
        return story + [para(NOT_READY, "body")]
    if view.skill == "hoeren":
        return story + _hoeren(view)
    if view.section is MockSection.SCHREIBEN:
        return story + _schreiben(view)
    return story + BUILDERS[view.section](view.content)


def answer_sheet(views: list[MockSectionView]) -> list[Flowable]:
    """Antwortbogen: one row of boxes per Teil, to fill in when the paper is printed."""
    story: list[Flowable] = []
    for view in views:
        if not view.item_count:
            continue
        numbers = list(range(view.first_item, view.first_item + view.item_count))
        cell = (CONTENT_WIDTH - 36 * mm) / 10
        label = view.section.value.replace("_", " ").title().replace("Hoeren", "Hören")
        rows = [[para(f"<b>{safe(label)}</b>", "cell"), *[para(str(n), "number") for n in numbers]],
                ["", *[""] * len(numbers)]]
        table = grid(rows, [36 * mm] + [cell] * len(numbers), heights=[None, 11 * mm], extra=[
            ("SPAN", (0, 0), (0, 1)), ("BACKGROUND", (1, 0), (-1, 0), SOFT),
        ])
        story += [table, Spacer(1, 3 * mm)]
    return story
