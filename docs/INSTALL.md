# Installation

CaseForge needs Python 3.11 or newer. It is not on PyPI, so install it from this repository.

## macOS and Linux

```bash
git clone https://github.com/rushitpatel100-oss/caseforge
cd caseforge
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
caseforge demo
```

On Debian and Ubuntu, `python3 -m venv` may ask for `sudo apt install python3-venv` first. The Python that comes with macOS is often too old; `brew install python@3.13` gives a current one.

## Windows (PowerShell)

```powershell
git clone https://github.com/rushitpatel100-oss/caseforge
cd caseforge
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
caseforge demo
```

If PowerShell refuses to run `Activate.ps1`, use `.venv\Scripts\caseforge demo` without activating.

## In your own project

CaseForge runs your code, so your project's packages must be installed in the same environment:

```bash
cd your-project
. .venv/bin/activate
pip install git+https://github.com/rushitpatel100-oss/caseforge
caseforge generate shop/pricing.py --root . --requirements requirements.md
```

## Choose a model

| | Claude | Ollama |
|---|---|---|
| Cost | Per token | Free |
| Your code | Sent to the Claude API | Stays on your machine |
| Setup | `ANTHROPIC_API_KEY`, or `ant auth login` | Ollama 0.14 or newer, and a model that supports tools |
| Results | Not measured for this version, because runs cost money | See the [live runs](EVIDENCE.md#live-runs-with-a-model) |
| Speed | Minutes | Minutes with a graphics card, hours on a laptop processor |

For Ollama, raise the context length first. The usual default of 4096 is too small. Use the slider in the Ollama app's settings, or start the server with:

```bash
OLLAMA_CONTEXT_LENGTH=32768 ollama serve
```

Then, in another terminal:

```bash
ollama pull qwen3.5:9b
caseforge generate shop/pricing.py --requirements requirements.md --ollama qwen3.5:9b
```

If Ollama runs on another machine, set `OLLAMA_HOST` as you would for Ollama itself. Add `--effort low` to switch the model's thinking off, which is much faster.

## Docker

```bash
docker build -t caseforge .
docker run --rm --network none caseforge
```

The second command runs the demo with no network at all. See [Usage](USAGE.md#code-you-do-not-trust) for your own code.

## What is verified where

| | How |
|---|---|
| Linux (Ubuntu), Python 3.11 and 3.13 | Full test suite and demo, on every push |
| Windows, Python 3.11 and 3.13 | Full test suite and demo, on every push |
| macOS, Python 3.13 | Full test suite and demo passed on 29 December 2026, and run again on every push when GitHub has a macOS machine free |
| macOS, Python 3.11 | Same job, but it has not had a machine yet, so **not verified** |
| Container | Built, and the demo run without a network, on every push |
| Report in Chromium | Opened, clicked through and measured at phone, tablet and desktop width, on every push |
| Report in Firefox and Safari | Not tested |
| Ollama | Tried by hand on Linux, see [Evidence](EVIDENCE.md#live-runs-with-a-model) |

The memory limit for test runs works on Linux only. Time limits and the guard work everywhere.
