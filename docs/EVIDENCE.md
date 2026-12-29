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

## CaseForge on its own tests

`caseforge check` measures parts of CaseForge's own test suite in CI:

| Module | Branch coverage | Planted bugs caught |
|---|---|---|
| `lint.py`, all 71 planted bugs | 98.4% | 90.1% |
| `mutation.py`, a sample of 40 | above 90% | 95% |

The first measurement of `mutation.py` was 55%. The misses showed real gaps, and tests were added until they were closed. The other modules start programs or talk to a server and have not been measured this way.

## Live runs with a model

LIVE_RUNS

## What is not known

- **How well Claude does with this version.** Runs with Claude cost money and were not made for this release. The connection is tested against a local server that speaks the same protocol.
- **How it does on larger projects.** Everything here uses small modules.
- **Whether teams find more bugs with it.** Section 5 of the [design guide](GUIDE.md) says how to measure that on your own code.
