# How to design a test case generator agent

## 1. What makes it an agent

A single prompt returns text once. An agent works in a loop: the model picks an action, our code runs it, and the result goes back to the model.

```mermaid
flowchart LR
    I[Source and requirements] --> M[The model picks the next action]
    M -->|tool call| T[Tools: plan, write, run, mutate, report bug]
    T -->|result| M
    M -->|says it is done| G{Quality gate}
    G -->|gaps| M
    G -->|all met| R[Tests, test cases, report]
```

| Part of an agent | Here | File |
|---|---|---|
| Goal and role | System prompt and task | `agent.py` |
| Reasoning | Claude, or a local model through Ollama | `agent.py` |
| Actions | Eight narrow tools, plus one for the blind step | `workspace.py` |
| Expected results | Requirements only, compared with the code | `oracle.py` |
| Planted bugs | Small changes to the syntax tree of the code | `mutation.py` |
| Rules for tests | Always true, any error accepted, no check at all | `lint.py` |
| Safety net | A guard inside every process that runs tests | `inside/_caseforge_guard.py` |
| Evidence | Everything measured, as data, then as a page | `record.py`, `report.py` |
| Memory | The message history, plus the recorded plan and bugs | `agent.py`, `workspace.py` |
| Feedback | Test results, coverage, mutants | `runner.py` |
| Stop condition | Quality gate, turn limit | `workspace.py`, `agent.py` |

## 2. How test cases are generated

1. **Work out expected results.** In a separate conversation, the model sees only the requirements, signatures and docstrings. CaseForge finds the limits in the requirements, such as `$100.00 or more`, and asks for a case exactly on each. Then it runs the examples on the real code. Mismatches are worked out again in a new conversation, without saying that anything was wrong.
2. **Plan.** Each case gets an ID, requirement, technique, priority, steps and expected result.
3. **Write.** The plan becomes a pytest module.
4. **Run.** Failures and uncovered branches return to the model. It then sends only the tests that change, not the whole file.
5. **Judge failures.** Is the test wrong, or the code? A real defect becomes a bug report and a strict `xfail` test, which fails loudly once someone fixes the bug.
6. **Mutate.** CaseForge plants one small bug at a time: a changed comparison, number, text, condition, result, error or call. Survivors show which assertions are weak. A bug in a line that no test runs counts as missed right away. For every other one the tests run again.
7. **Gate.** Our code repeats the measurements and decides. It also runs the tests in reverse order and once more in a fresh copy, because a mutation score means nothing if the tests fail by themselves. Mismatches with the expected results are not gaps, because the model may be the one that is wrong. A bug report settles one if its test passes on a copy of the code that gives the expected result. The rest are left for a person, and the run ends as "needs review". If the gate is not met, the report still lists the differences that two blind answers agree on.

## 3. Design decisions

**A gate in code, not a second AI reviewer.** Coverage and mutation results are facts. They cost no tokens and cannot be talked round.

**Mutation testing, because coverage alone misleads.** A test without assertions can reach 100% coverage and catch nothing. In the demo the first suite has 84% coverage but misses 12 of 28 planted bugs.

**A bug report must be proven too.** A model can call its own mistake a bug in the code and mark the test as an expected failure. So the mark must be strict, the test must fail inside an assertion or in the code under test, and the test must pass once the code gives the required result. CaseForge makes a copy that does, for that one call, and runs the test there.

**A guard, and honesty about it.** Generated tests call real code with invented arguments. A guard refuses the network, other programs and writing outside the copy. It is a Python audit hook, which hostile code can get around, so the documentation points to the container for code you do not trust.

**The same gate without AI.** `caseforge check` runs the gate on tests that people wrote. It costs nothing, fits in CI, and makes the numbers of generated and hand-written tests comparable.

**Requirements before code.** A model that sees the code tends to confirm what the code does, bugs included, even when told not to. So the first step hides the code instead of relying on the prompt.

**Narrow tools, no shell.** Fewer tools mean fewer mistakes and a smaller risk if a source file contains text that tries to steer the model.

**Small edits and a limit on tests.** A small local model spent a whole run rewriting an ever longer test file. So once a version of the file runs, the tool for writing the whole file is taken away and single tests are replaced by name. The gate limits the number of tests; work over the limit is kept, not refused.

**Say what is missing early.** Small models may keep checking work that is already done and never reach the gate. So a passing test run also lists what the gate would reject, or says that everything is complete.

**One agent, not several.** Planner, writer and reviewer agents would pass the same context around and cost more. Split them only when one agent measurably falls short.

**A loop written by hand.** The SDK has a tool runner. Here the loop is written out, because the gate and the trace belong inside it.

## 4. QA activities it automates

| Activity | Automated | Still needs a person |
|---|---|---|
| Test design and documentation | Yes | Are the requirements right? |
| Unit test scripting | Yes | Review before merging |
| Finding coverage gaps | Yes | |
| Traceability from requirement to test | Yes | |
| Defect reports | Drafted | Confirm and prioritise |
| Exploratory and usability testing | No | Yes |

## 5. Measuring whether it helps

Compare with your current tests, on your own modules: branch coverage, mutation score, share of generated tests kept after review, real bugs found, and tokens per module (in `run.json`). Run each module several times, because results vary.

## 6. Where AI in testing may go

These are expectations, not facts.

- **Tests that follow change:** agents run on each pull request and update only the affected tests.
- **Beyond unit tests:** the same loop with browser or API tools. The gate then needs other measures, such as covered user journeys.
- **Production feedback:** incidents and logs become new test cases.
- **A changing QA role:** less scripting, more work on requirements, risk and judging what agents produce.

The hard part stays the same: knowing what correct means. That is why this project starts from requirements and measures everything it can.
