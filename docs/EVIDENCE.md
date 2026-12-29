# Evidence

What was measured, how to repeat it, and what is not known.

## Cheating the gate

[`tools/gate_probes.py`](../tools/gate_probes.py) sends weak or dishonest tests to the quality gate. Both versions were measured with the same script on 29 December 2026 (Linux, Python 3.13):

| Attempt | 0.1.0 | 0.2.0 |
|---|---|---|
| An honest suite, for comparison | accepted | accepted |
| Bug claimed on an expected failure that is not strict | **fooled** | rejected |
| Bug claimed on a test that fails because of a typo | **fooled** | rejected |
| Bug claimed on a bare `assert False` | rejected | rejected |
| Bug claimed on a typo without any assertion | rejected | rejected |
| REQ-1 left out, only REQ-10 has a test | **fooled** | rejected |
| Tests that depend on running in one order | **fooled** | rejected |
| Tests that are always true | **fooled** | rejected |
| `pytest.raises(Exception)`, which accepts any crash | **fooled** | rejected |
| A slow suite, so that every planted bug times out | **fooled** | rejected |
| A call whose effect no test checks | **fooled** | rejected |
| Tests that use the network and write outside the project | **fooled** | rejected |

Repeat it:

```bash
python tools/gate_probes.py
git worktree add ../caseforge-0.1.0 71ffbca
PYTHONPATH=../caseforge-0.1.0/src python tools/gate_probes.py
```

These are the attempts we thought of, not all that exist.

## Demo, before and after

| | 0.1.0 | 0.2.0 |
|---|---|---|
| Planted bugs in the sample | 23 | 28 |
| First tests: branch coverage | 84.0% | 84.0% |
| First tests: planted bugs caught | 56.5% | 57.1% |
| Final tests: branch coverage | 100% | 100% |
| Final tests: planted bugs caught | 100% | 100% |
| Real defect found | REQ-3 | REQ-3 |
| Duration | 7.9 s | 7 to 13 s, depending on other load |

The replies of the model are scripted in both. The table shows that the engine still does its job, not that a model got better.

## Existing tests of published libraries

`caseforge check` on three libraries from PyPI with the tests that come with them, 29 December 2026, no AI involved:

| Library, module | Tests | Branch coverage | Planted bugs caught | Gate |
|---|---|---|---|---|
| toolz 1.2.0, `dicttoolz.py` | 21 | 99.3% | 40 of 43 | passed |
| iniconfig 2.3.1, `_parse.py` | 34 | 98.5% | 70 of 78 | passed |
| semver 3.2.2, `version.py` | 191 | 100% | 73 of 80 | passed, see below |

- semver needs `--allow programs`, because two tests start Python. The file `test_optional_native_backend.py` was left out: its test is skipped when an optional package is missing, and the gate accepts no skipped test.
- Not every missed bug is a gap. In toolz, all three misses are in a line that only chooses the faster of two ways to the same result, so no test of the result can notice them.
- The first try found two faults in CaseForge, now fixed: a test of iniconfig was wrongly said to check nothing, and the reason for semver's failures was buried under warnings.

To repeat one: unpack the source package from PyPI, go into its folder, and run for example

```bash
caseforge check toolz/dicttoolz.py --tests toolz/tests/test_dicttoolz.py
```

## CaseForge on its own tests

`caseforge check` measures parts of CaseForge's own test suite in CI:

| Module | Branch coverage | Planted bugs caught |
|---|---|---|
| `lint.py`, all 71 planted bugs | 98.4% | 90.1% |
| `mutation.py`, a sample of 40 | above 90% | 95% |

The first measurement of `mutation.py` was 55%. The misses showed real gaps, and tests were added until they were closed. The other modules start programs or talk to a server and have not been measured this way.

## Live runs with a model

One complete run of this version, on 29 December 2026, with the smallest model that seemed worth trying: `qwen3.5:4b` through Ollama, on a processor without a graphics card, with `--effort low --max-turns 20`. **It did not produce usable tests, and the gate rejected it.**

| | |
|---|---|
| Result | Turn limit reached, gate not met |
| Tests at the end | 35 written, none could run: one had the wrong number of parameters, which stops the whole file |
| Expected results worked out before seeing the code | 32: 6 match the code, 2 differ, 20 unclear, 4 withdrawn |
| The real defect in the sample (REQ-3) | Not found |
| False alarms | 2 differences shown "for review". Both are the model's mistake: it took the price for the quantity. Neither was reported as a confirmed defect |
| Cost | 20 model calls, 163,579 tokens, 79 minutes |

What this shows: a model this small cannot do the job on this sample, and CaseForge says so instead of handing over tests that do nothing. What it does not show: that CaseForge works well with a capable model.

The files are in [`evidence/live-qwen3.5-4b`](evidence/live-qwen3.5-4b): the report, the raw data, the terminal output and the tests as the model left them. The run used commit `4543ad4`; later commits changed the report, messages and two checks, not the steps of the agent.

Two earlier attempts on the same day were stopped by hand. `qwen3.5:9b` was too slow on this machine. In the first attempt with `qwen3.5:4b` the model kept sending the same expected results, so CaseForge now ends that step when nothing new arrives twice in a row.

## What is not known

- **How well a capable model does with this version.** Runs with Claude cost money and were not made for this release, and the machine used here was too slow for larger local models. The connection is tested against a local server that speaks the same protocol.
- **How it does on larger projects.** The largest module here is semver's `version.py`. No application with a database, a server or many dependencies was tried.
- **Whether teams find more bugs with it.** Section 5 of the [design guide](GUIDE.md) says how to measure that on your own code.
