"""Acceptance tests for spec 001: project bootstrap (black box, from the spec only)."""

from __future__ import annotations

import ast
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PYPROJECT = ROOT / "pyproject.toml"
CI = ROOT / ".github" / "workflows" / "ci.yml"
LICENSE = ROOT / "LICENSE"
CLAUDE = ROOT / "CLAUDE.md"
PKG_INIT = ROOT / "src" / "waf_from_scratch" / "__init__.py"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def pyproject() -> dict:
    with PYPROJECT.open("rb") as fh:
        return tomllib.load(fh)


def run(args, cwd=ROOT, env=None):
    return subprocess.run(
        args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=120, env=env
    )


def ruff(*args, cwd=ROOT):
    return run([sys.executable, "-m", "ruff", *args], cwd=cwd)


def claude_stack_section() -> str:
    text = read(CLAUDE)
    m = re.search(r"^##\s+Stack and commands\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    assert m, "CLAUDE.md has no 'Stack and commands' section"
    return m.group(1)


def ci_text() -> str:
    assert CI.is_file(), ".github/workflows/ci.yml missing"
    return read(CI)


# ---------------------------------------------------------------- AC-1


def test_ac1_version_importable_from_src():
    """AC-1: importing waf_from_scratch prints 0.1.0.dev0 and exits 0."""
    assert PKG_INIT.is_file()
    import os

    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    r = run(
        [sys.executable, "-c", "import waf_from_scratch; print(waf_from_scratch.__version__)"],
        env=env,
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "0.1.0.dev0"


def test_ac1_version_literal_and_no_side_effects():
    """AC-1 edge: version is a plain string literal; importing prints nothing."""
    tree = ast.parse(read(PKG_INIT))
    values = [
        n.value.value
        for n in tree.body
        if isinstance(n, ast.Assign)
        and any(getattr(t, "id", "") == "__version__" for t in n.targets)
        and isinstance(n.value, ast.Constant)
    ]
    assert values == ["0.1.0.dev0"]
    import os

    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    r = run([sys.executable, "-c", "import waf_from_scratch"], env=env)
    assert r.returncode == 0 and r.stdout == ""


def test_ac1_src_layout_and_no_lab():
    """AC-1 edge: src layout used, lab/ not created, no stray top-level package."""
    assert (ROOT / "src" / "waf_from_scratch").is_dir()
    assert not (ROOT / "lab").exists()
    assert not (ROOT / "waf_from_scratch").exists()


def test_ac1_editable_install_in_clean_venv(tmp_path):
    """AC-1: pip install -e in a clean venv then import (offline: no deps, no isolation)."""
    venv = tmp_path / "venv"
    r = run([sys.executable, "-m", "venv", "--system-site-packages", str(venv)])
    assert r.returncode == 0, r.stderr
    py = venv / ("Scripts" if sys.platform == "win32" else "bin") / "python"
    if run([str(py), "-c", "import setuptools"]).returncode != 0:
        pytest.skip("setuptools not importable in the nested venv; offline build impossible")
    wheel_probe = "\n".join(
        [
            "try:",
            "    import wheel",
            "except ImportError:",
            "    import setuptools.command.bdist_wheel",
        ]
    )
    if run([str(py), "-c", wheel_probe]).returncode != 0:
        pytest.skip("no offline wheel build support in the nested venv")
    r = run(
        [
            str(py),
            "-m",
            "pip",
            "install",
            "-e",
            ".",
            "--no-deps",
            "--no-build-isolation",
            "--disable-pip-version-check",
        ]
    )
    assert r.returncode == 0, r.stdout + r.stderr
    r = run(
        [str(py), "-c", "import waf_from_scratch; print(waf_from_scratch.__version__)"],
        cwd=tmp_path,
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "0.1.0.dev0"


# ---------------------------------------------------------------- AC-2


def test_ac2_pytest_collects_bootstrap_test():
    """AC-2: pytest collects at least one test, including tests/test_bootstrap.py."""
    assert (ROOT / "tests" / "test_bootstrap.py").is_file()
    cfg = pyproject()["tool"]["pytest"]["ini_options"]
    assert cfg["testpaths"] == ["tests"]
    r = run([sys.executable, "-m", "pytest", "--collect-only", "-q", "tests/test_bootstrap.py"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "test_bootstrap.py::" in r.stdout


def test_ac2_bootstrap_test_asserts_version():
    """AC-2 edge: the bootstrap test really references the expected version."""
    assert "0.1.0.dev0" in read(ROOT / "tests" / "test_bootstrap.py")


# ---------------------------------------------------------------- AC-3


def test_ac3_ruff_check_clean():
    """AC-3: ruff check . exits 0."""
    r = ruff("check", ".")
    assert r.returncode == 0, r.stdout + r.stderr


def test_ac3_ruff_format_clean():
    """AC-3: ruff format --check . exits 0."""
    r = ruff("format", "--check", ".")
    assert r.returncode == 0, r.stdout + r.stderr


def test_ac3_ruff_config_has_required_rules():
    """AC-3 edge: ruff config selects at least E, F, I, B and sets a line length."""
    cfg = pyproject()["tool"]["ruff"]
    selected = set(cfg.get("lint", {}).get("select", cfg.get("select", [])))
    assert {"E", "F", "I", "B"} <= selected
    assert isinstance(cfg.get("line-length"), int)


# ---------------------------------------------------------------- AC-4


@pytest.mark.parametrize(
    "name,content",
    [
        ("unused.py", "import os\n"),
        ("unused_crlf.py", "import os\r\n"),
        ("unused_from.py", "from sys import path\n"),
    ],
)
def test_ac4_ruff_flags_unused_import(tmp_path, name, content):
    """AC-4: ruff check exits non-zero on an unused import, with the repo config."""
    f = tmp_path / name
    f.write_bytes(content.encode("utf-8"))
    r = ruff("check", "--config", str(PYPROJECT), str(f))
    assert r.returncode != 0, r.stdout
    assert "F401" in r.stdout + r.stderr


def test_ac4_ruff_accepts_clean_file(tmp_path):
    """AC-4 edge: a clean file passes with the same config (lint is not always failing)."""
    f = tmp_path / "ok.py"
    f.write_text('"""Doc."""\n\nimport os\n\nprint(os.name)\n', encoding="utf-8")
    r = ruff("check", "--config", str(PYPROJECT), str(f))
    assert r.returncode == 0, r.stdout + r.stderr


# ---------------------------------------------------------------- AC-5


@pytest.mark.parametrize(
    "needle",
    [
        "ubuntu-latest",
        "macos-latest",
        "windows-latest",
        "3.11",
        "3.13",
        "pytest",
        "ruff check",
        "ruff format --check",
    ],
)
def test_ac5_ci_mentions(needle):
    """AC-5: ci.yml mentions the OS matrix, Python versions and commands."""
    assert needle in ci_text()


def test_ac5_ci_triggers_and_steps():
    """AC-5 edge: triggers push and pull_request; checkout, setup-python, editable install."""
    t = ci_text()
    assert re.search(r"^\s*push\s*:", t, re.M)
    assert re.search(r"^\s*pull_request\s*:", t, re.M)
    assert "actions/checkout" in t
    assert "actions/setup-python" in t
    assert 'pip install -e ".[dev]"' in t or "pip install -e '.[dev]'" in t


def test_ac5_python_versions_quoted():
    """AC-5 edge: versions are quoted strings so YAML does not turn 3.10-style into floats."""
    t = ci_text()
    assert re.search(r"""["']3\.11["']""", t)
    assert re.search(r"""["']3\.13["']""", t)


# ---------------------------------------------------------------- AC-6


def test_ac6_license_starts_with_mit():
    """AC-6: LICENSE starts with 'MIT License'."""
    assert read(LICENSE).startswith("MIT License")


def test_ac6_license_holder_and_year():
    """AC-6 edge: holder 'waf-from-scratch contributors', year 2026."""
    text = read(LICENSE)
    assert "waf-from-scratch contributors" in text
    assert "2026" in text
    assert "Permission is hereby granted, free of charge" in text


def test_ac6_pyproject_license_and_python():
    """AC-6: pyproject declares MIT and requires-python == '>=3.11'."""
    proj = pyproject()["project"]
    assert proj["requires-python"] == ">=3.11"
    lic = proj["license"]
    lic_str = lic if isinstance(lic, str) else str(lic.get("text", lic))
    assert "MIT" in lic_str
    assert proj["name"].replace("_", "-") == "waf-from-scratch"
    assert proj.get("version", "0.1.0.dev0") == "0.1.0.dev0" or "version" in proj.get("dynamic", [])


# ---------------------------------------------------------------- AC-7


def test_ac7_claude_no_placeholder():
    """AC-7: Stack and commands section has no '<command>' placeholder."""
    sec = claude_stack_section()
    assert "<command>" not in sec
    assert "no code" not in sec.lower()


def test_ac7_claude_has_ci_commands():
    """AC-7: section contains install, lint and test commands as used in ci.yml."""
    sec = claude_stack_section()
    t = ci_text()
    for cmd in ['pip install -e ".[dev]"', "ruff check .", "ruff format --check .", "pytest"]:
        assert cmd in sec, cmd
        assert cmd in t, cmd


# ---------------------------------------------------------------- AC-8


def _require_main_ref():
    """Skip when git, a local `main` ref, or a diff against main is unavailable."""
    try:
        v = run(["git", "rev-parse", "--verify", "--quiet", "main"])
        head = run(["git", "rev-parse", "HEAD"])
    except (FileNotFoundError, OSError):
        pytest.skip("git is not available")
    if v.returncode != 0:
        pytest.skip("no local 'main' ref (shallow CI checkout): cannot diff against main")
    if v.stdout.strip() == head.stdout.strip():
        pytest.skip("HEAD equals main: nothing to compare")


def test_ac8_protected_files_unchanged():
    """AC-8: design, README and .claude/ unchanged; roadmap only R-00 Status cell may differ."""
    _require_main_ref()
    r = run(["git", "diff", "--name-only", "main...HEAD"])
    r2 = run(["git", "status", "--porcelain"])
    assert r.returncode == 0, r.stderr
    changed = r.stdout.split() + [ln[3:] for ln in r2.stdout.splitlines()]
    forbidden = [
        p for p in changed if p in ("docs/design.md", "README.md") or p.startswith(".claude/")
    ]
    assert forbidden == []


def _row_without_status(line: str) -> str:
    cells = line.strip().strip("|").split("|")
    return "|".join(c.strip() for c in cells[:-1])


def test_ac8_roadmap_only_r00_status_changes():
    """AC-8: in docs/roadmap.md the only allowed change is the Status cell of the R-00 row."""
    _require_main_ref()
    r = run(["git", "diff", "-U0", "main", "--", "docs/roadmap.md"])
    assert r.returncode == 0, r.stderr
    removed, added = [], []
    for ln in r.stdout.splitlines():
        if ln.startswith(("---", "+++", "@@", "diff ", "index ")):
            continue
        if ln.startswith("-"):
            removed.append(ln[1:])
        elif ln.startswith("+"):
            added.append(ln[1:])
    assert len(removed) == len(added), (removed, added)
    for old, new in zip(removed, added, strict=True):
        assert old.startswith("| R-00 |") and new.startswith("| R-00 |"), (old, new)
        assert _row_without_status(old) == _row_without_status(new), (old, new)


# ---------------------------------------------------------------- SEC-1


def test_sec1_runtime_dependencies_empty():
    """SEC-1: [project] dependencies is an empty list."""
    assert pyproject()["project"].get("dependencies") == []


def test_sec1_dev_extra_exact():
    """SEC-1: dev extra is exactly pytest and ruff (names only, any version spec)."""
    extras = pyproject()["project"]["optional-dependencies"]
    assert set(extras) == {"dev"}
    names = sorted(
        re.split(r"[<>=!~\[; ]", d.strip(), maxsplit=1)[0].lower() for d in extras["dev"]
    )
    assert names == ["pytest", "ruff"]


def test_sec1_build_backend_not_runtime():
    """SEC-1 edge: setuptools only in build-system, not in dependencies or extras."""
    data = pyproject()
    assert any("setuptools" in r for r in data["build-system"]["requires"])
    blob = str(data["project"].get("dependencies")) + str(
        data["project"].get("optional-dependencies")
    )
    assert "setuptools" not in blob


# ---------------------------------------------------------------- SEC-2


def test_sec2_permissions_contents_read_top_level():
    """SEC-2: workflow-level permissions: contents: read."""
    t = ci_text()
    m = re.search(r"^permissions:\s*\n((?:[ \t]+.*\n?)+)", t, re.M)
    assert m, "no top-level permissions block"
    assert re.search(r"^\s+contents:\s*read\s*$", m.group(1), re.M)
    assert "write" not in m.group(1)


def test_sec2_no_pull_request_target_or_secrets():
    """SEC-2: no pull_request_target, no secrets. reference, no write permission anywhere."""
    t = ci_text()
    assert "pull_request_target" not in t
    assert "secrets." not in t
    assert not re.search(r":\s*write\b", t)
    assert "workflow_run" not in t


# ---------------------------------------------------------------- SEC-3


def test_sec3_all_uses_are_official_actions():
    """SEC-3: every uses: line starts with actions/."""
    uses = re.findall(r"^\s*-?\s*uses:\s*(\S+)", ci_text(), re.M)
    assert uses, "no uses: lines found"
    for u in uses:
        assert u.strip("'\"").startswith("actions/"), u


def test_sec3_uses_are_versioned_and_known():
    """SEC-3 edge: only checkout and setup-python, each with an explicit ref (no floating)."""
    uses = [u.strip("'\"") for u in re.findall(r"^\s*-?\s*uses:\s*(\S+)", ci_text(), re.M)]
    for u in uses:
        name, _, ref = u.partition("@")
        assert name in ("actions/checkout", "actions/setup-python"), u
        assert ref and ref not in ("main", "master"), u


# ---------------------------------------------------------------- SEC-4


def test_sec4_denylist_hook_passes_on_repo():
    """SEC-4: scripts/check_denylist.py passes (it may be a no-op without a private list)."""
    script = ROOT / "scripts" / "check_denylist.py"
    assert script.is_file()
    r = run([sys.executable, str(script), "staged"])
    assert r.returncode == 0, r.stdout + r.stderr


def test_sec4_no_secret_like_strings_in_new_files():
    """SEC-4 edge: new files hold no private keys, tokens or real-looking emails."""
    files = [PYPROJECT, CI, LICENSE, PKG_INIT, ROOT / "tests" / "test_bootstrap.py"]
    patterns = [
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        r"gh[pousr]_[A-Za-z0-9]{20,}",
        r"AKIA[0-9A-Z]{16}",
        r"(?i)(api[_-]?key|password|token)\s*[:=]\s*['\"][^'\"]{8,}",
    ]
    for f in files:
        assert f.is_file(), f
        text = read(f)
        for p in patterns:
            assert not re.search(p, text), (f, p)
        for email in re.findall(r"[\w.+-]+@([\w.-]+\.\w+)", text):
            assert email.endswith(("example.com", "example.org", "users.noreply.github.com")), (
                f,
                email,
            )


def test_sec4_gitignore_entries():
    """SEC-4 edge: .gitignore keeps scratch/ and tooling caches ignored."""
    lines = {ln.strip() for ln in read(ROOT / ".gitignore").splitlines()}
    for e in [
        "scratch/",
        "__pycache__/",
        ".pytest_cache/",
        ".ruff_cache/",
        "*.egg-info/",
        "build/",
        "dist/",
        ".venv/",
    ]:
        assert e in lines, e


# ---------------------------------------------------------------- SEC-5


def test_sec5_bootstrap_test_imports_no_network_modules():
    """SEC-5: tests/test_bootstrap.py and the package import no network modules."""
    banned = {
        "socket",
        "http",
        "urllib",
        "requests",
        "httpx",
        "ssl",
        "ftplib",
        "smtplib",
        "asyncio",
        "socketserver",
        "xmlrpc",
        "telnetlib",
    }
    for f in [ROOT / "tests" / "test_bootstrap.py", PKG_INIT]:
        tree = ast.parse(read(f))
        for n in ast.walk(tree):
            mods = []
            if isinstance(n, ast.Import):
                mods = [a.name for a in n.names]
            elif isinstance(n, ast.ImportFrom) and n.module:
                mods = [n.module]
            for m in mods:
                assert m.split(".")[0] not in banned, (f, m)


def test_sec5_ci_has_no_network_fetch_steps():
    """SEC-5 edge: CI does not curl/wget/pipe-to-shell anything."""
    t = ci_text()
    assert not re.search(r"\b(curl|wget|Invoke-WebRequest|iwr)\b", t)
