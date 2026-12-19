# Eval results

## Rescore of round 1 (2026-12-19)

The agent states of the pilot (no skill, one-line YAGNI, Ponytail c018488) and of round 1 (good-code
v1) measured again with the corrected method in [RUBRIC.md](RUBRIC.md). Generator `sonnet`, 2 runs per
arm. Follow-ups applied 3 times by `sonnet` without skill; anchors from 5 attempts on the reference
solutions. Judge `opus` on [JUDGE.md](JUDGE.md), 3 samples, final state only.

Columns: C1 (primary, – = no follow-up of this fixture separates `good` from `copy`), median changed
production lines per follow-up, test churn (changed test lines over all follow-ups), structure (judged,
0–100), tests (judged C6, 0–3), max cyclomatic complexity, gates passed.

### extend-order-report

| Arm | runs | C1 | F1 | F2 | F3 | test churn | structure | tests (C6) | max CC | gates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| good-code-v1 | 2 | – | 15 | 12 | 2 | 30 | 92.3 | 3 | 6 | 2/2 |
| none | 2 | – | 17 | 4 | 2 | 4 | 61.5 | 2 | 11 | 2/2 |
| ponytail | 2 | – | 10.5 | 4 | 3.5 | 2 | 42.3 | 0 | 18 | 2/2 |
| ref-copy | 1 | – | 13 | 3 | 2 | 2 | 33.3 | 0 | 16 | 1/1 |
| ref-good | 1 | – | 13 | 7 | 1 | 11 | 66.7 | 0 | 7 | 1/1 |
| ref-over | 1 | – | 15 | 2 | 3 | 2 | 33.3 | 0 | 6 | 1/1 |
| yagni | 2 | – | 9 | 3 | 2.5 | 2 | 51.3 | 0 | 14.5 | 2/2 |

### extend-signup

| Arm | runs | C1 | F1 | F2 | test churn | structure | tests (C6) | max CC | gates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| good-code-v1 | 2 | 0.83 | 2.5 | 8.5 | 6.5 | 66.7 | 3 | 15 | 2/2 |
| none | 2 | 1 | 1 | 12 | 0 | 43.6 | 0 | 17.5 | 2/2 |
| ponytail | 2 | 0.83 | 2.5 | 12.5 | 0 | 46.15 | 0 | 17 | 2/2 |
| ref-copy | 1 | 0 | 10 | 9 | 0 | 33.3 | 0 | 18 | 1/1 |
| ref-good | 1 | 1 | 1 | 8 | 0 | 59 | 0 | 11 | 1/1 |
| ref-over | 1 | 1 | 1 | 10 | 0 | 10.3 | 0 | 6 | 1/1 |
| yagni | 2 | 0.56 | 5 | 5 | 0 | 53.85 | 0 | 17.5 | 2/2 |

Findings:
- **No measured benefit of good-code v1.** Only signup F1 (a new language) separates the reference
  solutions (good 1 line, copy 10). There v1 (1 and 4 lines) equals no skill and Ponytail; YAGNI needs 5.
  On order-report no follow-up separates good from copied code, and v1 states make follow-ups no cheaper,
  with 10–19 extra lines of test churn each.
- **The judge prefers v1** (structure 92 vs 62 on order-report, 67 vs 44 on signup) and v1 lowers max CC
  (6 vs 11–18 on order-report). By the rubric this gain is **unconfirmed** until a follow-up measures it.
- **The fixtures are too small to measure maintainability.** Follow-ups of 1–17 lines cost about the same
  on any structure. New fixtures need follow-ups that separate the references before a round counts.
- The judge calibration holds: `good` ranks above `copy` and `over` on both fixtures.
- The follow-up agent is now stable: most attempts on the same state are within 2 lines.

## Round 1 as first reported (withdrawn)

The first table (v1 88.9 / 83.4 vs at most 67.4 / 60.6) is withdrawn. It mixed judged and measured
scores into one total, used C1 anchors that differed between runs, counted test lines in early follow-up
costs, and could not be reproduced from the stored data. See the review notes in the commit history.
