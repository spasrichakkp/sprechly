"""Downloads of a Modelltest: the paper as PDF and the Hören texts as MP3 files in a ZIP.

The PDF is built from the same public view the browser gets (keys, explanations and
transcripts only once a Teil is revealed). The audio of a full paper is only given
after it is handed in: before that every play is counted against the telc limit, and a
download would undo it. A practice paper has no play limit on the server, so its
audio can be downloaded at any time. Audio is rendered in memory, never stored.
"""

import asyncio
import io
import zipfile
from dataclasses import dataclass

import numpy as np
import soundfile
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.telc_written import SECTIONS, item_numbers, plays_for
from app.core.errors import ConflictError, ServiceUnavailableError
from app.models.mock_exam import MockExamMode, MockExamStatus, MockSection
from app.schemas.mock_exam import HoerenClip, HoerenContent
from app.services.mock_exam.audio import clip_cache_key, render_clip
from app.services.mock_exam.calls import MockExamError, log_event
from app.services.mock_exam.papers import owned_paper, paper_view, section_content
from app.services.mock_exam.pdf_document import build_pdf, file_stem
from app.services.mock_exam.pdf_teile import PLAYS, clip_file_name

AUDIO_AFTER_EXAM = "Die Hörtexte einer kompletten Prüfung kannst du nach der Abgabe herunterladen."
NO_AUDIO = "Diese Prüfung hat noch keine Hörtexte."
PARALLEL_CLIPS = 3


@dataclass(frozen=True)
class _Clip:
    section: MockSection
    index: int
    count: int
    clip: HoerenClip


async def paper_pdf(db: AsyncSession, user_id: int, paper_id: str) -> tuple[str, bytes]:
    """File name and PDF of the paper as the learner may see it now."""
    paper, rows = await owned_paper(db, user_id, paper_id)
    view = paper_view(paper, rows)
    await db.commit()  # end the read before building the PDF
    data = await asyncio.to_thread(build_pdf, view)
    log_event("mock_exam_pdf", paper=paper_id, size=len(data))
    return f"{file_stem(view)}.pdf", data


def _mp3(wav: bytes) -> tuple[bytes, str]:
    """MP3 is a tenth of the WAV size; WAV stays when this libsndfile cannot write MP3."""
    try:
        samples, rate = soundfile.read(io.BytesIO(wav), dtype="int16")
        buffer = io.BytesIO()
        soundfile.write(buffer, np.asarray(samples), rate, format="MP3", subtype="MPEG_LAYER_III")
        return buffer.getvalue(), "mp3"
    except Exception as err:  # libsndfile without MP3 (older builds)
        log_event("mock_exam_mp3_failed", error_type=type(err).__name__)
        return wav, "wav"


def _guide(stem: str, level: str, entries: list[tuple[_Clip, str]], plays: dict[MockSection, int]) -> str:
    lines = [f"Sprechly · Schriftliche Prüfung telc Deutsch {level} · Hörverstehen", stem, ""]
    current = None
    for clip, name in entries:
        if clip.section is not current:
            current = clip.section
            spec = SECTIONS[clip.section]
            numbers = list(item_numbers(clip.section))
            times = PLAYS.get(plays[clip.section], f"{plays[clip.section]}-mal")
            lines += ["", f"{spec['title']} ({spec['focus']}) · Aufgaben {numbers[0]}–{numbers[-1]} · "
                          f"jeden Text {times} hören"]
        numbers = list(item_numbers(clip.section))
        items = f"Aufgaben {numbers[0]}–{numbers[-1]}" if clip.count == 1 else f"Aufgabe {numbers[clip.index]}"
        lines.append(f"  {name}  ->  {items}")
    lines += ["", "Die Aufgaben stehen im PDF dieser Prüfung.",
              "Übungsmaterial von Sprechly (KI) im telc-Format, kein offizieller telc-Test.", ""]
    return "\r\n".join(lines)


async def paper_audio(db: AsyncSession, user_id: int, paper_id: str) -> tuple[str, bytes]:
    """File name and ZIP of every Hören text of the paper (one MP3 per text and a guide)."""
    paper, rows = await owned_paper(db, user_id, paper_id)
    if paper.mode is MockExamMode.FULL and paper.status is not MockExamStatus.SCORED:
        raise ConflictError(AUDIO_AFTER_EXAM)
    clips: list[_Clip] = []
    plays: dict[MockSection, int] = {}
    for row in rows:
        content = section_content(row)
        if SECTIONS[row.section]["skill"] != "hoeren" or not isinstance(content, HoerenContent):
            continue
        plays[row.section] = plays_for(row.section, paper.level)
        clips += [_Clip(row.section, index, len(content.clips), clip) for index, clip in enumerate(content.clips)]
    stem = file_stem(paper_view(paper, rows))
    stem = stem.replace("Sprechly-", "Sprechly-Hoertexte-", 1)
    level, owner = paper.level.value, paper.id
    await db.commit()  # end the read before the voice services
    if not clips:
        raise ConflictError(NO_AUDIO)

    limit = asyncio.Semaphore(PARALLEL_CLIPS)

    async def one(item: _Clip) -> tuple[bytes, str]:
        async with limit:
            wav = await render_clip(clip_cache_key(owner, item.section, item.index, item.clip), item.clip)
        return await asyncio.to_thread(_mp3, wav)

    try:
        audio = await asyncio.gather(*(one(item) for item in clips))
    except MockExamError as err:
        raise ServiceUnavailableError(err.detail) from err
    buffer = io.BytesIO()
    entries: list[tuple[_Clip, str]] = []
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for item, (data, extension) in zip(clips, audio, strict=True):
            name = f"{clip_file_name(item.section, item.index, item.count)}.{extension}"
            entries.append((item, name))
            archive.writestr(f"{stem}/{name}", data, compress_type=zipfile.ZIP_STORED)
        # CRLF and a BOM, so even an old Windows Notepad shows the umlauts.
        archive.writestr(f"{stem}/LIESMICH.txt", _guide(stem, level, entries, plays).encode("utf-8-sig"))
    log_event("mock_exam_audio_zip", paper=paper_id, clips=len(clips), size=buffer.tell())
    return f"{stem}.zip", buffer.getvalue()
