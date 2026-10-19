"""Modelltest downloads: the paper as PDF (solutions only once revealed) and the Hören texts as MP3s."""

import io
import re
import zipfile

import pytest
from reportlab import rl_config

from app.content.telc_written import instruction_for
from app.models.mira import ExamLevel
from app.models.mock_exam import MockSection
from app.services.mock_exam import audio, export
from app.services.mock_exam.pdf_layout import plain, safe
from app.services.mock_exam.pdf_teile import clip_file_name, points
from app.services.mock_exam.prompts import solver_prompt
from tests.test_mock_exam import fake_model  # noqa: F401 (fixture)

BASE = "/api/mira/mock-exam/papers"


@pytest.fixture
def readable_pdf(monkeypatch):
    """Uncompressed page streams, so a test can look for words in the PDF."""
    monkeypatch.setattr(rl_config, "pageCompression", 0)


def test_text_is_reduced_to_what_the_standard_fonts_can_draw():
    assert plain("Grüße „so“ – 5 € → weiter ✓") == "Grüße „so“ – 5 € -> weiter +"
    assert plain("Café 😀 x") == "Café ? x"
    assert safe("a < b & c") == "a &lt; b &amp; c"
    assert points(12.5) == "12,5" and points(25.0) == "25"
    assert clip_file_name(MockSection.HOEREN_1, 2, 5) == "Hoeren-Teil-1-Text-3"
    assert clip_file_name(MockSection.HOEREN_2, 0, 1) == "Hoeren-Teil-2-Gespraech"


@pytest.mark.asyncio
async def test_pdf_has_the_teil_and_answer_sheet_and_solutions_only_after_scoring(
    client, fake_model, learner_openrouter_key, readable_pdf  # noqa: F811
):
    await client.post(f"{BASE}", json={"id": "p-pdf", "mode": "practice", "sections": ["lesen_1"]})
    await client.post(f"{BASE}/p-pdf/sections/lesen_1/prepare")

    before = await client.get(f"{BASE}/p-pdf/export/pdf")
    assert before.status_code == 200 and before.headers["content-type"] == "application/pdf"
    disposition = before.headers["content-disposition"]
    assert disposition.startswith('attachment; filename="Sprechly-Uebung-B1-') and disposition.endswith('.pdf"')
    assert before.content.startswith(b"%PDF")
    assert b"Antwortbogen" in before.content and b"Globalverstehen" in before.content
    assert b"Hauptidee" not in before.content and b"Auswertung" not in before.content  # no key before scoring

    await client.post(f"{BASE}/p-pdf/submit", json={"sections": ["lesen_1"]})
    after = (await client.get(f"{BASE}/p-pdf/export/pdf")).content
    assert b"Auswertung" in after and b"Hauptidee" in after

    assert (await client.get(f"{BASE}/p-unknown/export/pdf")).status_code == 404


# "Für eine Situation …", "zwei Situationen": a count the key may not match (a paper has one or two x).
X_COUNT = re.compile(r"(?i)\b(für|genau|nur) (eine|einer|zwei) situation|\b(zwei|drei|\d) situationen")


@pytest.mark.asyncio
async def test_lesen_3_instructions_never_name_how_many_situations_have_no_ad(
    client, fake_model, learner_openrouter_key, readable_pdf  # noqa: F811
):
    for level in ExamLevel:
        assert not X_COUNT.search(instruction_for(MockSection.LESEN_3, level))
        assert not X_COUNT.search(solver_prompt(MockSection.LESEN_3, level))
    await client.post(f"{BASE}", json={"id": "p-pdf-x", "mode": "practice", "sections": ["lesen_3"]})
    paper = (await client.post(f"{BASE}/p-pdf-x/sections/lesen_3/prepare")).json()
    assert not X_COUNT.search(paper["instruction"])
    pdf = (await client.get(f"{BASE}/p-pdf-x/export/pdf")).content.decode("latin-1")
    assert "schreiben Sie x" in pdf and not X_COUNT.search(pdf)


@pytest.mark.asyncio
async def test_hoeren_titles_stay_neutral_in_the_candidate_part_even_after_scoring(
    client, fake_model, learner_openrouter_key, readable_pdf  # noqa: F811
):
    await client.post(f"{BASE}", json={"id": "p-pdf-titles", "mode": "practice", "sections": ["hoeren_1"]})
    await client.post(f"{BASE}/p-pdf-titles/sections/hoeren_1/prepare")
    await client.post(f"{BASE}/p-pdf-titles/submit", json={"sections": ["hoeren_1"]})

    pdf = (await client.get(f"{BASE}/p-pdf-titles/export/pdf")).content
    solutions = pdf.rfind(b"Auswertung")  # the heading of the solutions, after the contents on the cover
    candidate, revealed = pdf[:solutions], pdf[solutions:]
    assert b"Plastikverbot" not in candidate and b"Text 1" in candidate  # the title would answer the item
    assert b"Plastikverbot" in revealed  # shown with the transcript


@pytest.mark.asyncio
async def test_b1_schreiben_pdf_names_no_word_target(client, fake_model, learner_openrouter_key, readable_pdf):  # noqa: F811
    await client.post(f"{BASE}", json={"id": "p-pdf-write", "mode": "practice", "sections": ["schreiben"]})
    await client.post(f"{BASE}/p-pdf-write/sections/schreiben/prepare")
    pdf = (await client.get(f"{BASE}/p-pdf-write/export/pdf")).content
    assert b"Anrede und Gru" in pdf and b"Ziel" not in pdf


@pytest.mark.asyncio
async def test_full_paper_audio_waits_for_the_hand_in(client, fake_model, learner_openrouter_key):  # noqa: F811
    await client.post(f"{BASE}", json={"id": "p-full-audio", "mode": "full"})
    await client.post(f"{BASE}/p-full-audio/sections/hoeren_1/prepare")
    res = await client.get(f"{BASE}/p-full-audio/export/audio")
    assert res.status_code == 409 and res.json()["detail"] == export.AUDIO_AFTER_EXAM


@pytest.mark.asyncio
async def test_practice_audio_downloads_as_mp3_zip_with_a_guide(
    client, monkeypatch, fake_model, learner_openrouter_key  # noqa: F811
):
    rendered: list[str] = []

    async def render(cache_key, clip):
        rendered.append(cache_key)
        return audio._wav([bytes(audio.SAMPLE_RATE)])  # half a second of silence

    monkeypatch.setattr(export, "render_clip", render)
    await client.post(f"{BASE}", json={"id": "p-audio", "mode": "practice", "sections": ["hoeren_2"]})
    await client.post(f"{BASE}/p-audio/sections/hoeren_2/prepare")

    res = await client.get(f"{BASE}/p-audio/export/audio")
    assert res.status_code == 200 and res.headers["content-type"] == "application/zip"
    assert res.headers["content-disposition"].startswith('attachment; filename="Sprechly-Hoertexte-Uebung-B1-')
    archive = zipfile.ZipFile(io.BytesIO(res.content))
    names = [name.split("/", 1)[1] for name in archive.namelist()]
    assert names in (["Hoeren-Teil-2-Gespraech.mp3", "LIESMICH.txt"], ["Hoeren-Teil-2-Gespraech.wav", "LIESMICH.txt"])
    raw = archive.read(archive.namelist()[-1])
    assert raw.startswith(b"\xef\xbb\xbf") and b"\r\n" in raw  # readable in Windows Notepad
    guide = raw.decode("utf-8-sig")
    assert "Aufgaben 46–55" in guide and "zweimal" in guide and "kein offizieller telc-Test" in guide
    assert rendered and rendered[0].startswith("p-audio:hoeren_2:0:")  # the same cache as playing it

    await client.post(f"{BASE}", json={"id": "p-no-audio", "mode": "practice", "sections": ["lesen_2"]})
    empty = await client.get(f"{BASE}/p-no-audio/export/audio")
    assert empty.status_code == 409 and empty.json()["detail"] == export.NO_AUDIO
