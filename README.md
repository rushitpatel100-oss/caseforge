# CaseForge

[![CI](https://github.com/rushitpatel100-oss/caseforge/actions/workflows/ci.yml/badge.svg)](https://github.com/rushitpatel100-oss/caseforge/actions/workflows/ci.yml)

CaseForge writes pytest tests for a Python module with an AI model, and then makes those tests prove that they can catch bugs. The AI does not decide when the work is good enough. Plain code measures that.

![The report of the demo run: the gate passed, 28 of 28 planted bugs were caught and one real defect was found](docs/images/report-overview.png)

**[Watch the video (3:41)](video/out/caseforge-demo.mp4)** or the [short version (46 s)](video/out/caseforge-promo.mp4). Both use recordings of real runs, with subtitles.

## What is different from asking a chatbot for tests

Ask a chatbot for tests and you usually get tests that agree with your code. If the code has a bug, the tests protect the bug.

| | Asking a chatbot | CaseForge |
|---|---|---|
| Where expected results come from | Often the code itself | The requirements, worked out **before the model sees the code**, and a second time from zero where the code disagrees |
| Do the tests run? | You find out | Every version is run, forwards, backwards and again |
| Would they notice a bug? | Unknown | Small bugs are planted in the code. Tests that miss too many are sent back |
| Who says it is done? | The model | A quality gate in ordinary Python, which the model cannot argue with |
| When code and requirement disagree | The test is often bent to fit the code | The correct test stays, and a defect with steps to reproduce is filed |
| What you get | Text | Tests, test cases, traceability, defects and a report with the evidence |

## See it in one minute, without an API key

Needs Python 3.11 or newer.

```bash
git clone https://github.com/rushitpatel100-oss/caseforge
cd caseforge
python -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .
caseforge demo
```

Open `caseforge-out/report.html`. In the demo **the model's replies are scripted**, so it is free and gives the same result every time. Everything else is real: the loop, the test runs, coverage, the planted bugs and the gate.

What happens in the demo:

1. A conversation that sees only the requirements works out 9 results. The code disagrees with one. A second conversation, not told why it is asked, works that one out again and gets the same answer.
2. The model writes 3 tests. All pass, with 84% branch coverage, but they catch only 16 of 28 planted bugs. The gate sends them back.
3. The model writes 10 tests. One fails: an order of exactly $100.00 gets no discount, although REQ-3 says "$100.00 or more".
4. The model keeps that test, marks it as a known defect and files a bug. CaseForge confirms the defect: the test passes on a copy of the code that gives the required result.
5. The gate measures again: 100% coverage, 28 of 28 planted bugs caught, all 5 requirements tested. It accepts.

These figures show how the pipeline works on a small sample. They say nothing about how well an AI model performs. For that, see the [live runs](docs/EVIDENCE.md#live-runs-with-a-model).

## Use it on your code

With Claude (paid; your code is sent to the Claude API):

```bash
export ANTHROPIC_API_KEY=...
caseforge generate shop/pricing.py --root . --requirements requirements.md
```

With a local model through [Ollama](https://ollama.com) (free; your code stays on your machine):

```bash
caseforge generate shop/pricing.py --root . --requirements requirements.md --ollama qwen3.5:9b
```

Without any AI, to measure tests you already have:

```bash
caseforge check shop/pricing.py --tests tests/test_pricing.py
```

`check` answers one question: would these tests notice a bug? It fits in CI, costs nothing and gives the same report.

Your source files are never changed. The results go to `caseforge-out`:

| File | Content |
|---|---|
| `report.html` | The whole run in one file you can open anywhere: gate, versions, defects, traceability, planted bugs, tests, agent steps |
| `test_<module>_caseforge.py` | The tests |
| `TEST_CASES.md` | The test cases in words |
| `summary.md` | A short summary for a pull request or CI page |
| `run.json` | All the data behind the report |

The report and `run.json` contain your source code. Share them as you would share the code.

## How it works

```mermaid
flowchart LR
    R[Requirements] --> B[Blind conversation<br/>never sees the code]
    B --> E[Expected results]
    E --> C{Same as<br/>the code?}
    S[Source code] --> C
    C -->|no| B2[Second blind conversation<br/>works it out again]
    B2 --> D[Possible defect]
    C -->|yes| A
    D --> A[Agent writes<br/>and edits tests]
    A --> M[Run tests<br/>measure coverage<br/>plant bugs]
    M --> A
    M --> G{Quality gate<br/>plain code}
    G -->|gaps| A
    G -->|met| O[Tests, defects, report]
```

The [design guide](docs/GUIDE.md) explains each step and why it is there.

## How far can you trust the gate?

[`tools/gate_probes.py`](tools/gate_probes.py) tries to cheat it in 11 ways, for example with tests that are always true, an invented bug or a suite so slow that every planted bug times out. Version 0.1.0 let 9 of the 11 through. This version rejects all 11 and still accepts the honest suite. CI repeats this on every push. [Evidence](docs/EVIDENCE.md) has the details and how to repeat them, and what `caseforge check` measured on three published libraries (toolz, iniconfig and semver).

## Limits

- **An early version (0.2), not proven in production.** Use it as a careful assistant whose work you review.
- One Python module per run, unit tests only.
- The check against the requirements needs public functions that take and return plain values: numbers, text, lists, dates, decimals.
- It relies on the model reading the requirements correctly. Two blind answers can be wrong in the same way. Confirm reported defects yourself.
- The link from a test to its requirement is the model's statement (or an ID in your test). CaseForge checks that it exists, not that it is meaningful.
- Some planted bugs change nothing a test could see, so 100% is not always possible. That is why the default target is 80%.
- At most 80 planted bugs per measurement by default, sampled evenly over the file.
- Results differ between AI runs, and small local models can fail: in the [recorded live run](docs/EVIDENCE.md#live-runs-with-a-model), a 4B model did not get past the gate.
- The guard around test runs stops accidents, not attackers. For code you do not trust, use the [container](docs/USAGE.md#code-you-do-not-trust).

## Documentation

| | |
|---|---|
| [Installation](docs/INSTALL.md) | Linux, Windows, macOS, Docker, and what is verified where |
| [Usage](docs/USAGE.md) | Commands, settings, CI, reading the report, security |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Messages you may see and what to do |
| [Design guide](docs/GUIDE.md) | How the agent works and why |
| [Evidence](docs/EVIDENCE.md) | Measurements, live runs, known weaknesses |
| [Changelog](CHANGELOG.md) | What changed |
| [Video](video/README.md) | How the demo video is made |

## Development

```bash
pip install -e . ruff pytest-xdist
ruff check .
pytest -n auto
```

The tests that open the report in a browser are skipped unless Playwright is installed: `pip install playwright && playwright install chromium`.

## License

[MIT](LICENSE)
