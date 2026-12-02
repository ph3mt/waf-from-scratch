# 001: Project bootstrap

Status: accepted
Roadmap item: R-00

## Problem
The repository has no code, no tooling and no CI. Every later item (engine, logging, rules,
lab, proxy) needs a package layout, a test runner, a linter, a CI workflow on the three
supported platforms, a licence and documented commands in `CLAUDE.md`. This item creates only
that foundation, with no WAF behaviour.

## Scope
- Package layout (src layout):
  - `src/waf_from_scratch/__init__.py` exposing `__version__ = "0.1.0.dev0"`.
  - `tests/` with pytest tests.
  - `lab/` is NOT created here (R-04).
- `pyproject.toml`:
  - `requires-python = ">=3.11"`, licence MIT, empty runtime `dependencies`.
  - optional extra `dev` containing exactly `pytest` and `ruff` (no other dependency).
  - pytest configuration (`testpaths = ["tests"]`) and ruff configuration (line length and
    a rule set including at least `E`, `F`, `I`, `B`).
  - Build backend: setuptools (build-time only, not a runtime dependency); see open questions.
- `LICENSE`: MIT text, copyright holder "waf-from-scratch contributors", year 2026.
- `.github/workflows/ci.yml`: triggers on `push` and `pull_request`; matrix of
  `ubuntu-latest`, `macos-latest`, `windows-latest` x Python `3.11`, `3.13`; steps: checkout,
  setup-python, install (`pip install -e ".[dev]"`), lint (`ruff check .` and
  `ruff format --check .`), test (`pytest`). Workflow permissions `contents: read`. No secrets,
  no network calls from tests.
- `tests/test_bootstrap.py`: the trivial test (version) plus the checks listed below.
- `CLAUDE.md` section "Stack and commands": replace the placeholder with the real install,
  lint and test commands (the same ones CI runs) and drop the "no code yet" sentence.
  (CLAUDE.md is not owned by the pm: the developer edits it as this item explicitly requires.)
- `.gitignore` entries needed by the tooling (`__pycache__/`, `.pytest_cache/`, `.ruff_cache/`,
  `*.egg-info/`, `build/`, `dist/`, `.venv/`) while keeping `scratch/` ignored, if not already.

## Out of scope
Any engine, proxy, rules, logging or lab code; type checking (mypy); coverage tooling;
pre-commit configuration; packaging for PyPI; changes to `README.md` (owned by the owner flow,
not by this spec) and to `docs/design.md`.

## Acceptance criteria
### Functional
- **AC-1**: After `pip install -e ".[dev]"` in a clean virtual environment on Python 3.11 or
  newer, `python -c "import waf_from_scratch; print(waf_from_scratch.__version__)"` prints
  `0.1.0.dev0` and exits 0.
- **AC-2**: `pytest` run from the repository root exits 0 and collects at least one test
  (the version test in `tests/test_bootstrap.py`, which asserts `__version__ == "0.1.0.dev0"`).
- **AC-3**: `ruff check .` and `ruff format --check .` exit 0 on the repository.
- **AC-4**: `ruff check .` exits non-zero on a file containing an unused import (tested by
  running ruff on a temporary file created by the test in `tmp_path`, using the repository's
  config), proving lint is actually enforced.
- **AC-5**: `tests/test_bootstrap.py` parses `.github/workflows/ci.yml` as text and asserts it
  mentions `ubuntu-latest`, `macos-latest`, `windows-latest`, `"3.11"`, `"3.13"`, `pytest`,
  `ruff check` and `ruff format --check`.
- **AC-6**: `LICENSE` exists, starts with `MIT License`, and `pyproject.toml` (read with
  `tomllib`) declares the MIT licence and `requires-python` equal to `>=3.11`.
- **AC-7**: `CLAUDE.md` section "Stack and commands" no longer contains the string `<command>`
  and contains the literal install, lint and test commands used in `ci.yml`.
- **AC-8**: Existing files are not broken: `docs/design.md`, `docs/roadmap.md`, `README.md`
  and the `.claude/` directory are unchanged by this item (the roadmap differs only in the R-00
  Status cell). This is a scope check for the R-00 change only, verified in review of that
  change's diff against `main`. It is not a permanent property of the repository: no automated
  test enforces it once this item is merged, and later items that change these files (for
  example the R-01 status in the roadmap, or a README update) do not violate it.

### Security
- **SEC-1**: `pyproject.toml` `[project] dependencies` is an empty list, and the `dev` extra
  contains exactly `pytest` and `ruff` (test reads it with `tomllib`). Any other dependency
  fails the test.
- **SEC-2**: `ci.yml` declares `permissions: contents: read` at workflow level, does not use
  `pull_request_target`, and contains no `secrets.` reference (text assertion in the test).
- **SEC-3**: Third-party GitHub Actions used are limited to official `actions/*` ones
  (`actions/checkout`, `actions/setup-python`); test asserts every `uses:` line starts with
  `actions/`.
- **SEC-4**: No file added by this item contains a real company name, real personal data or a
  secret; the repository denylist hook (`scripts/check_denylist.py`) passes on the diff.
- **SEC-5**: The tests added by this item perform no network access (they run with sockets
  unavailable or the tester confirms by inspection that no network module is imported).

## Test data
No data files. The unused-import sample for AC-4 is generated in `tmp_path`:
`import os\n`. Use a path that does not rely on `/` or `\` separators (use `pathlib`), and
open files as UTF-8.

## Open questions
- Build backend: setuptools is proposed because it ships with pip environments and is only a
  build-time tool. If the owner prefers no build backend at all (using `pythonpath = ["src"]`
  in pytest config), say so; this does not change scope much.
- Ruff rule set and line length (proposed: line length 100, rules `E,F,I,B`): the developer
  may adjust if a rule conflicts with the code, but must keep `F` (unused imports).
- Pinning Actions by commit SHA instead of major tag (`@v4`) is stricter but heavier to
  maintain for an educational repo; proposed: major tags, to be revisited by the owner.
- Branch protection requiring this CI to pass is a repository setting that only the owner can
  change; not part of this spec.
