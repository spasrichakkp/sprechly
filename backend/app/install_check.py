"""Checks a fresh install: every package imports, MP3 export and PDF export work.

Run by `scripts/setup.sh` and `scripts\\setup.cmd` after the dependencies are installed:
    python -m app.install_check      (from backend/)
Output is ASCII so any Windows console shows it. Exit code 1 when something is missing.
"""

import importlib
import io
import sys

PACKAGES = (
    "fastapi", "uvicorn", "sqlalchemy", "aiosqlite", "pydantic_settings", "cryptography", "httpx",
    "loguru", "edge_tts", "deepgram", "pipecat", "onnxruntime", "livekit", "numpy", "soundfile",
    "soxr", "reportlab",
)
SUPPORTED = ((3, 11), (3, 13))


def _python() -> tuple[bool, str]:
    version = sys.version_info[:2]
    ok = SUPPORTED[0] <= version <= SUPPORTED[1]
    return ok, f"Python {sys.version.split()[0]}" + ("" if ok else " (3.11-3.13 expected)")


def _packages() -> tuple[bool, str]:
    missing = []
    for name in PACKAGES:
        try:
            importlib.import_module(name)
        except Exception as err:  # an import can fail with more than ImportError (missing DLL)
            missing.append(f"{name} ({type(err).__name__}: {err})")
    if missing:
        return False, "missing packages: " + "; ".join(missing)
    return True, f"{len(PACKAGES)} packages import"


def _mp3() -> tuple[bool, str]:
    """Modelltest audio downloads; without MP3 they fall back to WAV, so this only warns."""
    import numpy as np
    import soundfile

    try:
        buffer = io.BytesIO()
        soundfile.write(buffer, np.zeros(2400, dtype="int16"), 24000, format="MP3", subtype="MPEG_LAYER_III")
        return True, f"MP3 export (libsndfile {soundfile.__libsndfile_version__})"
    except Exception as err:
        return True, f"WARNING: no MP3 ({type(err).__name__}); Hoertexte download as WAV"


def _pdf() -> tuple[bool, str]:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    page = canvas.Canvas(buffer, pagesize=A4)
    page.drawString(72, 720, "Prüfung ä ö ü ß")
    page.save()
    ok = buffer.getvalue().startswith(b"%PDF")
    return ok, "PDF export" if ok else "PDF export failed"


def main() -> int:
    failed = False
    for check in (_python, _packages, _mp3, _pdf):
        try:
            ok, message = check()
        except Exception as err:
            ok, message = False, f"{check.__name__.strip('_')}: {type(err).__name__}: {err}"
        failed |= not ok
        print(f"  [{'OK' if ok else 'FAILED'}] {message}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
