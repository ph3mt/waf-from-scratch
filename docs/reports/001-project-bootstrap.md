# Test report 001: Project bootstrap

Functional: PASS
Security: PASS
Verdict: PASS

| Criterion | Test(s) | Result |
|---|---|---|
| AC-1 | ac1_version_importable_from_src, ac1_version_literal_and_no_side_effects, ac1_src_layout_and_no_lab, ac1_editable_install_in_clean_venv | pass (editable-install test skips offline, see Findings; real `pip install -e ".[dev]"` run manually in a fresh venv: exit 0, prints `0.1.0.dev0`) |
| AC-2 | ac2_pytest_collects_bootstrap_test, ac2_bootstrap_test_asserts_version | pass |
| AC-3 | ac3_ruff_check_clean, ac3_ruff_format_clean, ac3_ruff_config_has_required_rules | pass |
| AC-4 | ac4_ruff_flags_unused_import (x3), ac4_ruff_accepts_clean_file | pass |
| AC-5 | ac5_ci_mentions (x8), ac5_ci_triggers_and_steps, ac5_python_versions_quoted | pass |
| AC-6 | ac6_license_starts_with_mit, ac6_license_holder_and_year, ac6_pyproject_license_and_python | pass |
| AC-7 | ac7_claude_no_placeholder, ac7_claude_has_ci_commands | pass |
| AC-8 | ac8_protected_files_unchanged, ac8_roadmap_only_r00_status_changes | pass (diff of design.md, README.md, .claude/ is empty; roadmap differs only in the R-00 Status cell) |
| SEC-1 | sec1_runtime_dependencies_empty, sec1_dev_extra_exact, sec1_build_backend_not_runtime | pass |
| SEC-2 | sec2_permissions_contents_read_top_level, sec2_no_pull_request_target_or_secrets | pass |
| SEC-3 | sec3_all_uses_are_official_actions, sec3_uses_are_versioned_and_known | pass |
| SEC-4 | sec4_denylist_hook_passes_on_repo, sec4_no_secret_like_strings_in_new_files, sec4_gitignore_entries | pass (denylist hook skipped its check: no denylist on this machine) |
| SEC-5 | sec5_bootstrap_test_imports_no_network_modules, sec5_ci_has_no_network_fetch_steps | pass |

## Commands
From scratch/.venv at HEAD 2790e79:
- `ruff check .`: All checks passed!
- `ruff format --check .`: 19 files already formatted
- `pytest`: 47 passed, 1 skipped
- Fresh venv `pip install -e ".[dev]"`: exit 0; import prints `0.1.0.dev0`; pytest 47 passed, 1 skipped.

## Security checklist
| Check | Result | Notes |
|---|---|---|
| Hostile input | n/a | No entry points added: only a version constant. |
| Secrets | pass | No secrets in the added files; CI has no `secrets.` reference. |
| Data exposure | n/a | No data handled. |
| Injection | pass | CI runs fixed commands; no `${{ github.event... }}` interpolation, only `matrix` values. |
| Network surface | n/a | No service. CI has no curl/wget. Tests import no network modules. |
| Dependencies | pass | Runtime `[]`; dev extra exactly pytest, ruff; setuptools build-time only; Actions only `actions/checkout@v4` and `actions/setup-python@v5`. |
| Clean repository | pass | Only invented names; the denylist check was skipped (no denylist file here), so a manual read found nothing. The owner's hook still runs at commit. |
| Project-specific | n/a | Design checklist items concern proxy/engine, which do not exist yet. |

## Findings
- [non-blocking] `ac1_editable_install_in_clean_venv` skips in scratch/.venv because the offline nested venv has no setuptools. AC-1 was covered by the manual real install and the other AC-1 tests.
- [non-blocking] `scripts/check_denylist.py` was reformatted with no behaviour change, so it passes `ruff format --check .`. It sits outside the spec's file list but is needed for AC-3.
- [non-blocking] LICENSE changed the holder to "waf-from-scratch contributors" as the spec requires. Actions are pinned to major tags, which is the spec's accepted risk. The owner may revisit it.
