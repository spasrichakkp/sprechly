"""Shared building blocks of the Modelltest PDF: text cleaning, styles, page frame.

The PDF uses the standard PDF fonts (Helvetica for headings and tasks, Times for the
reading texts, like a printed telc booklet), so nothing is embedded and no font file
is needed on any system. Those fonts cover Windows-1252 (umlauts, ß, „…“, – …); every
other character is replaced before it reaches reportlab. Every page has a running
header, the honesty note and "Seite n von m"; headings feed the table of contents and
the PDF bookmarks.
"""

import unicodedata
from collections.abc import Callable
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    PageTemplate,
    Paragraph,
    Table,
    TableStyle,
)

INK = colors.HexColor("#1d2433")
MUTED = colors.HexColor("#5b6472")
ACCENT = colors.HexColor("#1f6f78")
SOFT = colors.HexColor("#eef4f5")
LINE = colors.HexColor("#c4ced2")
MARGIN = 18 * mm
PAGE_WIDTH, PAGE_HEIGHT = A4
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN
HONESTY = "Übungsmaterial von Sprechly (KI) im telc-Format, kein offizieller telc-Test und kein Zertifikat."

_REPLACE = {"→": "->", "←": "<-", "✓": "+", "✗": "-", " ": " ", " ": " ", "­": "", "‑": "-",
            "−": "-", "‐": "-"}


def plain(text: object) -> str:
    """The text in characters the standard fonts can draw (Windows-1252)."""
    out = []
    for char in unicodedata.normalize("NFC", str(text or "")):
        char = _REPLACE.get(char, char)
        try:
            char.encode("cp1252")
            out.append(char)
        except UnicodeEncodeError:
            out.append(unicodedata.normalize("NFKD", char).encode("ascii", "ignore").decode() or "?")
    return "".join(out)


def safe(text: object) -> str:
    """Model text for a Paragraph: cleaned and escaped (Paragraph reads a small markup)."""
    return escape(plain(text))


def multiline(text: object) -> str:
    """Line breaks of the text kept as <br/>."""
    return "<br/>".join(safe(line) for line in str(text or "").strip().splitlines())


def _style(name: str, **values: object) -> ParagraphStyle:
    base = {"fontName": "Helvetica", "fontSize": 10, "leading": 14, "textColor": INK}
    return ParagraphStyle(name, **{**base, **values})


STYLES = {
    "kicker": _style("kicker", fontName="Helvetica-Bold", fontSize=9, textColor=ACCENT, leading=12),
    "title": _style("title", fontName="Helvetica-Bold", fontSize=24, leading=30, spaceAfter=6),
    "subtitle": _style("subtitle", fontSize=12, leading=17, textColor=MUTED, spaceAfter=14),
    "block": _style("block", fontName="Helvetica-Bold", fontSize=11, textColor=ACCENT, leading=14, spaceAfter=2),
    "teil": _style("teil", fontName="Helvetica-Bold", fontSize=17, leading=22, spaceAfter=2),
    "meta": _style("meta", fontSize=9.5, textColor=MUTED, spaceAfter=8),
    "h3": _style("h3", fontName="Helvetica-Bold", fontSize=11.5, leading=15, spaceBefore=10, spaceAfter=5),
    "body": _style("body"),
    "small": _style("small", fontSize=8.5, leading=11.5, textColor=MUTED),
    "read": _style("read", fontName="Times-Roman", fontSize=11.5, leading=16, spaceAfter=6),
    "read_title": _style("read_title", fontName="Times-Bold", fontSize=14, leading=18, spaceAfter=6),
    "cell": _style("cell", fontSize=9.5, leading=12.5),
    "cell_bold": _style("cell_bold", fontName="Helvetica-Bold", fontSize=9.5, leading=12.5),
    "letter": _style("letter", fontName="Helvetica-Bold", fontSize=10, leading=13, textColor=ACCENT, alignment=TA_CENTER),
    "number": _style("number", fontName="Helvetica-Bold", fontSize=10.5, leading=14, alignment=TA_CENTER),
    "bullet": _style("bullet", leftIndent=14, bulletIndent=3, spaceAfter=2),
    "toc0": _style("toc0", fontName="Helvetica-Bold", fontSize=10.5, leading=16),
    "toc1": _style("toc1", fontSize=10, leading=14, leftIndent=14),
}


def para(text: str, style: str = "body") -> Paragraph:
    """A Paragraph from markup that is already safe (use ``safe()`` on model text)."""
    return Paragraph(text, STYLES[style])


def bullet(text: str) -> Paragraph:
    """A list item with a bullet (markup already safe)."""
    return Paragraph(text, STYLES["bullet"], bulletText="\u2022")


def heading(text: str, style: str, level: int, key: str) -> Paragraph:
    """A heading that becomes an entry of the table of contents and a PDF bookmark."""
    paragraph = Paragraph(safe(text), STYLES[style])
    paragraph.toc_entry = (level, plain(text), key)
    return paragraph


def box(flowables: list[Flowable], *, fill: colors.Color = SOFT, border: colors.Color = LINE) -> Table:
    """Flowables in a tinted box (instructions, the stimulus of a letter)."""
    table = Table([[flowables]], colWidths=[CONTENT_WIDTH])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), fill),
        ("BOX", (0, 0), (-1, -1), 0.6, border),
        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return table


def grid(
    rows: list[list[object]], widths: list[float], *, header: bool = False, extra: list | None = None,
    heights: list[float | None] | None = None,
) -> Table:
    """A ruled table; ``header`` shades the first row (and repeats it on the next page)."""
    table = Table(rows, colWidths=widths, rowHeights=heights, repeatRows=1 if header else 0, hAlign="LEFT")
    style = [
        ("GRID", (0, 0), (-1, -1), 0.5, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), SOFT))
    table.setStyle(TableStyle(style + (extra or [])))
    return table


class WritingLines(Flowable):
    """Ruled lines to write on; splits over pages."""

    def __init__(self, count: int, gap: float = 9 * mm) -> None:
        super().__init__()
        self.count, self.gap, self.width = count, gap, CONTENT_WIDTH

    def wrap(self, avail_width: float, avail_height: float) -> tuple[float, float]:
        self.width = avail_width
        return avail_width, self.count * self.gap

    def split(self, avail_width: float, avail_height: float) -> list[Flowable]:
        fits = int(avail_height // self.gap)
        if fits < 1 or fits >= self.count:
            return []
        return [WritingLines(fits, self.gap), WritingLines(self.count - fits, self.gap)]

    def draw(self) -> None:
        self.canv.setStrokeColor(LINE)
        self.canv.setLineWidth(0.5)
        for index in range(self.count):
            self.canv.line(0, index * self.gap, self.width, index * self.gap)


def numbered_canvas(header: str) -> Callable[..., canvas.Canvas]:
    """A canvas that draws the running header and "Seite n von m" once all pages exist."""

    class NumberedCanvas(canvas.Canvas):
        def __init__(self, *args: object, **kwargs: object) -> None:
            super().__init__(*args, **kwargs)
            self._pages: list[dict] = []

        def showPage(self) -> None:  # noqa: N802 (reportlab API)
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self) -> None:
            for state in self._pages:
                self.__dict__.update(state)
                self._decorate(len(self._pages))
                super().showPage()
            super().save()

        def _decorate(self, total: int) -> None:
            page = self.getPageNumber()
            self.saveState()
            self.setFont("Helvetica", 8)
            self.setFillColor(MUTED)
            if page > 1:
                self.drawString(MARGIN, PAGE_HEIGHT - 11 * mm, plain(header))
                self.drawRightString(PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 11 * mm, "Sprechly")
                self.setStrokeColor(LINE)
                self.line(MARGIN, PAGE_HEIGHT - 12.5 * mm, PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 12.5 * mm)
            self.drawString(MARGIN, 10 * mm, plain(HONESTY))
            self.drawRightString(PAGE_WIDTH - MARGIN, 10 * mm, f"Seite {page} von {total}")
            self.restoreState()

    return NumberedCanvas


class ExamDocument(BaseDocTemplate):
    """A4 with one frame; headings with ``toc_entry`` fill the contents and the bookmarks."""

    def __init__(self, target: object, *, title: str) -> None:
        super().__init__(
            target, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=MARGIN + 2 * mm,
            bottomMargin=MARGIN, title=plain(title), author="Sprechly", subject=plain(HONESTY),
        )
        frame = Frame(MARGIN, MARGIN, CONTENT_WIDTH, PAGE_HEIGHT - 2 * MARGIN - 2 * mm, id="body",
                      leftPadding=0, rightPadding=0)
        self.addPageTemplates([PageTemplate(id="page", frames=[frame])])

    def afterFlowable(self, flowable: Flowable) -> None:  # noqa: N802 (reportlab API)
        entry = getattr(flowable, "toc_entry", None)
        if not entry:
            return
        level, text, key = entry
        self.canv.bookmarkPage(key)
        self.canv.addOutlineEntry(text, key, level=level, closed=False)
        self.notify("TOCEntry", (level, text, self.page, key))
