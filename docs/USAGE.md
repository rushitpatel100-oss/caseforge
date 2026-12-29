# Usage

- [Commands](#commands)
- [Options](#options)
- [Settings for a project](#settings-for-a-project)
- [Writing requirements](#writing-requirements)
- [Reading the report](#reading-the-report)
- [In CI](#in-ci)
- [Security](#security)

## Commands

| Command | What it does | AI |
|---|---|---|
| `caseforge generate FILE` | Designs, writes and improves tests for one Python file | Claude or Ollama |
| `caseforge check FILE --tests ...` | Puts existing tests through the same quality gate | none |
| `caseforge demo` | Runs the whole pipeline on a sample | scripted replies |
| `caseforge report run.json` | Builds `report.html` and `summary.md` again from saved data | none |

Exit codes:

| Code | Meaning |
|---|---|
| 0 | The quality gate passed |
| 1 | Gaps or open reviews remain, or a defect is known and `--fail-on-bugs` is set |
| 2 | Could not run or finish |

Press Ctrl+C to stop a run. The report is still written, with everything measured so far.

## Options

For `generate` and `check`:

| Option | Default | Meaning |
|---|---|---|
| `--requirements` | none | Text or Markdown file with IDs such as `REQ-1` |
| `--root` | the file's folder; for `check` the current folder | Project folder that is copied and that imports start from. A `src` folder is recognised |
| `--min-coverage` | 90 | Branch coverage target in percent |
| `--min-mutation` | 80 | Share of planted bugs the tests must catch, in percent |
| `--max-mutants` | 80 | Planted bugs per measurement. Fewer is faster and less exact |
| `--timeout` | 60 | Seconds one run of the tests may take. For planted bugs the limit follows from how long the tests really took |
| `--allow` | nothing | Let tests use `network`, `files` outside the copy, or `programs`. Repeat for several |
| `--fail-on-bugs` | off | Exit with 1 if a defect is known |
| `--out` | `caseforge-out` | Output folder |

Only for `generate`:

| Option | Default | Meaning |
|---|---|---|
| `--model` | `claude-opus-5-6` | Any current Claude model. `claude-haiku-5-5` is much cheaper |
| `--ollama` | off | Use this local Ollama model instead of Claude |
| `--effort` | `medium` | How hard the model thinks. With `--ollama`, `low` switches thinking off |
| `--max-turns` | 40 | Limit on model calls, which caps cost |
| `--max-tests` | 40 | Limit on test functions. A parametrized test counts once |

Only for `check`:

| Option | Meaning |
|---|---|
| `--tests` | One or more test files. A `conftest.py` in the project is used too |
| `--plan` | `run.json` of the run that wrote the tests, to keep the traceability |

## Settings for a project

Keep a team's targets in `pyproject.toml`, in the folder where you run CaseForge. Options on the command line win.

```toml
[tool.caseforge]
min-coverage = 95
min-mutation = 85
max-mutants = 120
allow = ["files"]
fail-on-bugs = true
```

An unknown or invalid setting stops the run with a message instead of being ignored.

## Writing requirements

One line per rule, with an ID, works best:

```markdown
- REQ-3: Orders with a subtotal of $100.00 or more get a 10% discount.
- REQ-4: An unknown coupon raises ValueError.
```

- Name the limit and say which side it belongs to: "100.00 or more", not "over about 100". CaseForge asks for a case exactly on each limit it finds.
- Say what happens with bad input, and which exception is raised.
- Any ID made of capital letters, a dash and a number works, for example `PAY-12`.

Without a requirements file, CaseForge can still write tests and measure them, but it can only describe what the code does now. It cannot tell you that the code is wrong.

## Reading the report

![Planted bugs beside the source code](images/report-mutants.png)

| Page | Question it answers |
|---|---|
| Overview | Can I rely on these tests, and did they find anything? |
| Requirements | Which rule is tested by what, and which is not? |
| Defects | What is wrong, why does CaseForge believe that, and how do I see it myself? |
| Test cases | What does each test do, and which planted bugs does it catch? |
| Planted bugs | Where would a mistake go unnoticed? |
| Iterations | How did the tests improve from version to version? |
| Agent log | What did the model do, in which order, and at what cost in tokens and time? |
| About this run | Model, versions, targets, durations |

![A confirmed defect with the steps to reproduce it](images/report-defects.png)

The label at the top always says where a run comes from: a scripted demo, a live model, or a check without AI.

A defect is **confirmed** when two blind answers agree, the test fails on your code, and the same test passes on a copy of the code that gives the required result. Anything less is **claimed**, and the run ends as "needs review" instead of "passed".

## In CI

Generate tests on your machine, review them and commit them. In CI, use `check`. It needs no key and no model.

[`examples/caseforge-check.yml`](examples/caseforge-check.yml) is a complete GitHub Actions workflow. The important part:

```yaml
- run: caseforge check shop/pricing.py --tests tests/test_pricing_caseforge.py
- run: cat caseforge-out/summary.md >> "$GITHUB_STEP_SUMMARY"
  if: always()
```

A confirmed defect does not fail CI by default, because its test is marked as an expected failure. Once somebody fixes the bug, that test fails on purpose: remove the mark, and it becomes an ordinary regression test.

## Security

- The model has no shell. It can read a copy of your project, without hidden files such as `.env`, and write one test file.
- Tests run in a separate process with a time limit and without your API keys in the environment. On Linux they also have a memory limit.
- A guard in that process blocks the network, starting programs and writing outside the copy. A test that tries fails with a message that names the option to allow it.

The guard stops accidents. It is **not a sandbox**: Python code that wants to get around it can. Generated tests are code and run with your rights.

With Claude, your source code and requirements are sent to the Claude API. With Ollama they stay on your machine.

### Code you do not trust

Use the container:

```bash
docker build -t caseforge .
mkdir -p caseforge-out && chmod 777 caseforge-out
docker run --rm --network none -v "$PWD:/work:ro" -v "$PWD/caseforge-out:/tmp/out" \
  caseforge check shop/pricing.py --tests tests/test_pricing.py --out /tmp/out
```

`check` needs no network. `generate` does, for the model: replace `--network none` with `-e ANTHROPIC_API_KEY`. The `chmod` lets the container's own user write the results.
