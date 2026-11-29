"""The install scripts: every script has its Windows twin, the Windows ones stay ASCII, and the
self-check that both setup scripts run passes in a working environment."""

from pathlib import Path

from app import install_check

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def test_every_script_has_a_windows_twin_in_ascii():
    for script in SCRIPTS.glob("*.sh"):
        for twin in (script.with_suffix(".ps1"), script.with_suffix(".cmd")):
            assert twin.exists(), f"{twin.name} is missing"
            twin.read_bytes().decode("ascii")  # Windows PowerShell 5.1 reads a file without BOM as ANSI


def test_windows_setup_installs_uv_python_and_the_packages_itself():
    setup = (SCRIPTS / "setup.ps1").read_text(encoding="ascii")
    assert "astral.sh/uv/install.ps1" in setup and "uv-$arch-pc-windows-msvc.zip" in setup
    assert "@('python', 'install', $pyRequest)" in setup
    assert "'-r', 'backend\\requirements.txt'" in setup and "app.install_check" in setup


def test_install_check_passes_here(capsys):
    assert install_check.main() == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 4 and all(line.strip().startswith("[OK]") for line in lines)
    assert any("PDF export" in line for line in lines)


def test_one_click_launchers_install_then_start_or_restart():
    root = SCRIPTS.parent
    mac = root / "Sprechly.command"
    assert mac.stat().st_mode & 0o111, "Sprechly.command must be executable to open with a double-click"
    assert "scripts/launch.sh" in mac.read_text(encoding="utf-8")
    assert "scripts\\launch.ps1" in (root / "Sprechly.cmd").read_bytes().decode("ascii")
    for launcher in (SCRIPTS / "launch.sh", SCRIPTS / "launch.ps1"):
        text = launcher.read_text(encoding="utf-8")
        assert "setup." in text and "pip install" in text and "requirements.txt" in text
        assert "app.install_check" in text and "start-mira." in text and "/health" in text
    # setup writes the stamp the launchers compare, so the self-check is not repeated after it
    for setup in (SCRIPTS / "setup.sh", SCRIPTS / "setup.ps1"):
        assert ".sprechly-requirements.sha256" in setup.read_text(encoding="utf-8")
