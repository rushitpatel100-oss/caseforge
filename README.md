# CaseForge

An AI agent that designs test cases for a Python module, writes them as pytest code, runs them, and keeps improving them until an independent quality gate says they are good enough.

![Report from the demo run](docs/report.png)

## Why it is different from "ask a chatbot for tests"

- **It checks its own work.** The agent runs its tests and reads the failures and coverage.
- **It proves the tests can catch bugs.** Mutation testing plants small bugs in the code. A test suite that misses them is sent back.
- **The model does not decide when it is done.** Plain Python code measures the result and rejects skipped tests, tests that check nothing, uncovered requirements and unexplained failures.
- **It works out the right answers before it sees the code.** Expected results come from the requirements alone. Where the code disagrees, either a reported bug proves it or the run ends as "needs review" instead of "passed". A run that fails still shows the confirmed differences.
- **It reports bugs instead of hiding them.** When code breaks a requirement, the correct test stays and a bug is filed.

## Try it (no API key)

Needs Python 3.11 or newer.

```bash
pip install -e .
caseforge demo
```

Open `caseforge-out/report.html`. In the demo **the model's replies are scripted**, so it is free and repeatable. Everything else is real: the loop, tools, test runs, coverage, mutation testing and gate.

| Suite version in the demo | Tests | Branch coverage | Mutation score |
|---|---|---|---|
| 1, happy paths only (gate rejects it) | 3 | 84.0% | 56.5% |
| 3, final (gate accepts it) | 10 | 100% | 100% |

It also exposes the bug planted in the sample: no discount at exactly $100.00. These figures show how the pipeline works. They do not measure how well an AI model performs.

## Use it on your code

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
caseforge generate shop/pricing.py --root . --requirements requirements.md
```

Install your project's own dependencies in the same environment. Requirements are optional. Give them IDs such as `REQ-1` to get traceability.

| Option | Default | Meaning |
|---|---|---|
| `--model` | `claude-opus-5-6` | Any current Claude model. `claude-haiku-5-5` is much cheaper. |
| `--ollama` | off | Use this local Ollama model instead of Claude |
| `--effort` | `medium` | How hard the model thinks |
| `--min-coverage` / `--min-mutation` | 90 / 80 | Quality gate targets, in percent |
| `--max-tests` | 40 | Limit on test functions, checked by the gate; a parametrized test counts once |
| `--max-turns` | 40 | Limit on model calls, which caps cost |
| `--out` | `caseforge-out` | Output folder |

Output: `test_<module>_caseforge.py`, `TEST_CASES.md`, `report.html` and `run.json`. Your source files are never changed. Exit codes suit CI: 0 passed, 1 gaps or open reviews remain, 2 could not run.

### Free and private: a local model with Ollama

Needs Ollama 0.14 or newer and a model that supports tools. Use the name shown by `ollama list`:

```bash
caseforge generate shop/pricing.py --requirements requirements.md --ollama qwen3.5:9b
```

Set the context length to 32768 first, in the Ollama app's settings or with `OLLAMA_CONTEXT_LENGTH=32768`. The default on most laptops is 4096, which is too small, so CaseForge stops with a message instead of giving bad results. Small models are slower and miss more than Claude; the quality gate shows what is still open. If the connection to Ollama drops, for example because the app updates itself, CaseForge waits for it and asks again.

## Security

The agent has no shell. It can only read a copy of your project (hidden files such as `.env` are left out) and write one test file. Tests run in a separate process with a time limit and without your API key in the environment.

That process is **not a full sandbox**: generated tests are code and run with your user's rights. For code you do not trust, use the container:

```bash
docker build -t caseforge .
mkdir -p caseforge-out
docker run --rm -e ANTHROPIC_API_KEY -v "$PWD:/work:ro" -v "$PWD/caseforge-out:/tmp/out" caseforge generate shop/pricing.py --root . --out /tmp/out
```

With Claude, your source code is sent to the Claude API. With Ollama it stays on your machine. Claude Opus 5.6 requires 30-day data retention.

## Limits

- One Python module per run, unit tests only.
- The check against the requirements needs a requirements file and public functions that take and return plain values. It relies on the model reading the requirements correctly. Small models often do not, so confirm reported bugs and open reviews yourself.
- At most 80 mutants per run, sampled evenly.
- AI output varies between runs. Review the tests before you merge them.

## Development

```bash
pip install -e . ruff
ruff check . && pytest
```

[docs/GUIDE.md](docs/GUIDE.md) explains the agent design step by step.

## License

[MIT](LICENSE)
