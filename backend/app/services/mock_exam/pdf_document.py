"""The Modelltest as a printable PDF (A4): cover with contents, every Teil on its own
pages grouped by the telc time blocks, the Antwortbogen, and, once results are
revealed, the solutions. Pure: takes the paper's public view, returns PDF bytes.
"""

import io
from datetime import date, datetime

from reportlab.lib.units import mm
from reportlab.platypus import Flowable, PageBreak, Spacer
from reportlab.platypus.tableofcontents import TableOfContents

from app.models.mock_exam import MockExamMode, MockExamStatus
from app.schemas.mock_exam import MockPaperView, MockSectionView
from app.services.mock_exam.pdf_layout import (
    CONTENT_WIDTH,
    HONESTY,
    STYLES,
    ExamDocument,
    box,
    grid,
    heading,
    numbered_canvas,
    para,
    safe,
)
from app.services.mock_exam.pdf_solutions import solutions_story
from app.services.mock_exam.pdf_teile import answer_sheet, points, teil_story


def paper_date(paper: MockPaperView) -> date:
    started = paper.started_at
    return started.date() if isinstance(started, datetime) else date.today()


def file_stem(paper: MockPaperView) -> str:
    kind = "Schriftliche-Pruefung" if paper.mode is MockExamMode.FULL else "Uebung"
    return f"Sprechly-{kind}-{paper.level.value}-{paper_date(paper).isoformat()}"


def _kind(paper: MockPaperView) -> str:
    if paper.mode is MockExamMode.FULL:
        return "Komplette schriftliche Prüfung"
    return "Übung: " + ", ".join(view.title for view in paper.sections)


def _cover(paper: MockPaperView) -> list[Flowable]:
    if paper.status is MockExamStatus.SCORED and paper.total_score is not None:
        state = f"ausgewertet: {points(paper.total_score)} von {points(paper.max_score)} Punkten"
    else:
        state = "offen (Lösungen erscheinen in diesem PDF erst nach der Abgabe)"
    rows = [
        ["Niveau", f"telc Deutsch {paper.level.value}"],
        ["Art", _kind(paper)],
        ["Erstellt am", paper_date(paper).strftime("%d.%m.%Y")],
        ["Punkte", f"{points(paper.max_score)} · bestanden ab {points(paper.pass_score or 0)}"],
        ["Stand", state],
    ]
    if paper.blocks:
        rows.insert(3, ["Zeit", " · ".join(f"{block['title']} {block['minutes']} Min." for block in paper.blocks)])
    meta = grid([[para(f"<b>{safe(label)}</b>", "cell"), para(safe(value), "cell")] for label, value in rows],
                [32 * mm, CONTENT_WIDTH - 32 * mm])
    contents = TableOfContents(levelStyles=[STYLES["toc0"], STYLES["toc1"]], dotsMinLevel=0)
    return [
        para("SPRECHLY · MODELLTEST", "kicker"),
        Spacer(1, 3 * mm),
        para(f"telc Deutsch {paper.level.value}", "title"),
        para(safe(f"Schriftliche Prüfung · {_kind(paper)}"), "subtitle"),
        meta,
        Spacer(1, 8 * mm),
        para("Inhalt", "h3"),
        contents,
        Spacer(1, 8 * mm),
        box([para(safe(HONESTY), "small")]),
    ]


def _teile(paper: MockPaperView) -> list[Flowable]:
    """Every Teil from a new page; a full paper groups them under its time blocks."""
    by_key = {view.section.value: view for view in paper.sections}
    story: list[Flowable] = []
    if not paper.blocks:
        for view in paper.sections:
            story += [PageBreak(), *teil_story(view, 0)]
        return story
    for block in paper.blocks:
        views = [by_key[key] for key in block["sections"] if key in by_key]
        for index, view in enumerate(views):
            story.append(PageBreak())
            if index == 0:
                title = f"{block['title']} · {block['minutes']} Minuten"
                story.append(heading(title, "block", 0, f"block-{block['id']}"))
            story += teil_story(view, 1)
    return story


def _answer_sheet(views: list[MockSectionView]) -> list[Flowable]:
    rows = answer_sheet(views)
    if not rows:
        return []
    return [
        PageBreak(),
        heading("Antwortbogen", "teil", 0, "antwortbogen"),
        para("Tragen Sie Ihre Lösungen ein: Buchstaben (a–o, x) oder r / f bei Hörverstehen.", "small"),
        Spacer(1, 4 * mm),
        *rows,
    ]


def build_pdf(paper: MockPaperView) -> bytes:
    buffer = io.BytesIO()
    title = f"telc Deutsch {paper.level.value} · Schriftliche Prüfung · {paper_date(paper).strftime('%d.%m.%Y')}"
    document = ExamDocument(buffer, title=title)
    story = _cover(paper) + _teile(paper) + _answer_sheet(paper.sections) + solutions_story(paper)
    document.multiBuild(story, canvasmaker=numbered_canvas(title))
    return buffer.getvalue()
