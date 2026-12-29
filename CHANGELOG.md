# Changelog

## 0.2.0 (not released yet)

### The gate is harder to fool

Eleven ways to cheat were tried against 0.1.0, and nine worked. All eleven are now rejected. See [Evidence](docs/EVIDENCE.md).

- A test marked as an expected failure must be strict, fail for a reason in the code, and match a bug report.
- Tests are also run in reverse order and a second time. Tests that depend on each other or on chance are rejected.
- Tests that are always true, or that accept any error, are rejected.
- Requirement IDs are compared as a whole. `REQ-10` no longer counts as `REQ-1`.
- Planted bugs now also cover text, conditions, results, errors and calls. Annotations, docstrings and the `__main__` block are left out.
- A planted bug that runs into the time limit counts only if the time limit fits the speed of the tests.

### New

- `caseforge check` puts existing tests through the gate, without AI.
- `caseforge report` rebuilds the report from `run.json`.
- The report is now an app in one file: requirements, defects with steps to reproduce, planted bugs beside the code, comparison of versions, agent log, filters, phone and dark layout.
- `summary.md` for pull requests and CI pages.
- Settings in `[tool.caseforge]` in `pyproject.toml`.
- A guard against the network, other programs and writing outside the copy, with `--allow` for exceptions. A memory limit on Linux.
- Projects with a `src` folder work without extra options.
- `--max-mutants`, `--timeout`, `--fail-on-bugs`, `--plan`.
- `OLLAMA_HOST` is respected, and `--effort low` switches a local model's thinking off.
- Tokens and time for every model call.

### Fixed

- Ctrl+C writes the report instead of losing the run.
- An answer that is cut off is asked for again, in smaller steps.
- Errors in a tool call go back to the model instead of ending the run.
- A model that keeps repeating the same expected results is stopped.
- The terminal shows why a check of the gate failed, not only that it did.
- One demo test case described a different result than its test checked.

### Changed, and may need attention

- `run.json` has a new structure (`"schema": 2`). Files from 0.1.0 cannot be opened.
- Tests that use the network, start programs or write outside the project now need `--allow`.
- Scores are not comparable with 0.1.0, because more kinds of bugs are planted. The demo went from 23 to 28.
- `coverage` 7.10 or newer is required.
