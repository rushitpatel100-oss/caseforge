## CaseForge: pricing - passed

10 tests for pricing caught 28 of 28 deliberately planted bugs and show 1 real defect in the code.

_Scripted demo: the model's replies are prepared, every measurement is real. Model: scripted demo (no AI call)._

| Quality gate | Measured | Target |  |
| --- | --- | --- | --- |
| All tests pass | 10 of 10 | all | met |
| Branch coverage | 100.0% | 90% | met |
| Same result every time and in any order | yes | yes | met |
| Mutation score | 100.0% | 80% | met |
| The suite stays small | 10 | at most 40 | met |
| Every requirement has a test | 5 of 5 | all | met |
| Every test can fail | 0 cannot | 0 cannot | met |
| Plan and tests match | yes | yes | met |
| No test is skipped | 0 | 0 | met |
| Every expected failure shows a real defect | 1 reported | each with its own failing test | met |

### Defects

| Requirement | Summary | Evidence | Test |
| --- | --- | --- | --- |
| REQ-3 | No discount at exactly $100.00: the code uses > instead of >= | confirmed | `test_discount_applies_at_exactly_100_dollars` |
