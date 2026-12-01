"""Bootstrap checks: package version, tooling configuration, CI workflow and licence."""

from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from pathlib import Path

import waf_from_scratch

ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = ROOT / "pyproject.toml"
CI = ROOT / ".github" / "workflows" / "ci.yml"


def _pyproject() -> dict:
    with PYPROJECT.open("rb") as fh:
        return tomllib.load(fh)


def _ci() -> str:
    return CI.read_text(encoding="utf-8")


def test_version() -> None:
    assert waf_from_scratch.__version__ == "0.1.0.dev0"


def test_ruff_flags_unused_import(tmp_path: Path) -> None:
    sample = tmp_path / "unused.py"
    sample.write_text("import os\n", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "ruff", "check", "--config", str(PYPROJECT), str(sample)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert result.returncode != 0
    assert "F401" in result.stdout + result.stderr


def test_ci_mentions_matrix_and_commands() -> None:
    text = _ci()
    for needle in [
        "ubuntu-latest",
        "macos-latest",
        "windows-latest",
        '"3.11"',
        '"3.13"',
        "pytest",
        "ruff check",
        "ruff format --check",
    ]:
        assert needle in text, needle


def test_ci_is_locked_down() -> None:
    text = _ci()
    assert re.search(r"^permissions:\s*\n\s+contents:\s*read\s*$", text, re.M)
    assert "pull_request_target" not in text
    assert "secrets." not in text
    uses = re.findall(r"^\s*-?\s*uses:\s*(\S+)", text, re.M)
    assert uses
    for action in uses:
        assert action.startswith("actions/"), action


def test_license_and_pyproject_metadata() -> None:
    assert (ROOT / "LICENSE").read_text(encoding="utf-8").startswith("MIT License")
    project = _pyproject()["project"]
    assert project["license"] == {"text": "MIT"}
    assert project["requires-python"] == ">=3.11"


def test_dependencies_are_minimal() -> None:
    project = _pyproject()["project"]
    assert project["dependencies"] == []
    assert project["optional-dependencies"] == {"dev": ["pytest", "ruff"]}
