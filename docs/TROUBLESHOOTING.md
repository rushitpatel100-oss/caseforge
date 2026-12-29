# Troubleshooting

## Starting

| Message | What to do |
|---|---|
| `caseforge: command not found` | Activate the virtual environment where you installed it |
| `requires a different Python` | Install Python 3.11 or newer |
| `ModuleNotFoundError` in the test output | Install your project's packages in the same environment, and set `--root` to the folder that imports start from |
| `... is outside the project root` | Set `--root` to a folder that contains both the file and its tests |
| `unknown setting ... in [tool.caseforge]` | Check the spelling in `pyproject.toml` |

## The model

| Message | What to do |
|---|---|
| `cannot load ... from Ollama` | Start Ollama and check the name with `ollama list`. Set `OLLAMA_HOST` if it runs elsewhere |
| `gives ... a context of only 4096 tokens` | Raise the context length to 32768, see [Installation](INSTALL.md#choose-a-model) |
| A local model takes very long | Add `--effort low` to switch thinking off, or use a smaller model. Without a graphics card, a run can take hours |
| `API error` | The report still shows what was done. Check the key and your credit, then run again |
| `turn limit reached` | Raise `--max-turns`, or start with a smaller module. The tests so far are in the output folder |

## The gate

| Gap | What it means |
|---|---|
| `Mutation score is ...` | The tests run the code but would miss bugs there. Open "Planted bugs" in the report and choose "Missed" |
| `The tests are not reliable: in reverse order ...` | One test needs something another test left behind. Give each test its own setup |
| `a second run ...` differs | The result depends on time, chance or leftover files |
| `These tests check nothing` | No assertion, or one that is always true |
| `These tests accept any error` | `pytest.raises(Exception)` also accepts a typo. Name the exact exception |
| `... does not show a bug` | The test is marked as an expected failure but fails because of a mistake in the test |
| `CaseForge blocked network` (or `files`, `programs`) | The test does something outside the copy of the project. Use a fake, or `--allow network` if it is meant to |

**A planted bug cannot be caught.** Some changes make no visible difference, for example `x < 10` instead of `x <= 9` for whole numbers. The target of 80% leaves room for these.

**The run ends as "needs review".** The model claimed something that could not be confirmed, or two blind answers disagree with the code and no test settles it. The report lists each one with the call to try. Compare it with the requirement and decide.

**A defect looks wrong.** Read the working in the report. If the requirement can be read in two ways, make it more precise and run again.

**"timed out" at "All tests pass".** One run of the tests may take 60 seconds. Raise the limit with `--timeout 300`.

**"No test is skipped" fails.** A skipped test proves nothing, so the gate does not accept one. If a test cannot run on this machine, such as one for another system or an optional package, leave its file out of `--tests`.

**`check` is slow.** Each planted bug runs the tests again. Lower `--max-mutants`, or pass only the test files for this module.
