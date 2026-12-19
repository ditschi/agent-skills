# good-code eval rubric

The unit is the **final codebase state** after a fixture's change requests, not the diff. Diff size is
never rewarded. Results report three separate measures, primary first:

1. **C1 follow-up cost** (measured): how expensive the next changes are on the agent's code.
2. **Structure** (judged, secondary): C2–C5 from the blind judge, 0–100.
3. **Tests** (judged): C6, reported on its own so that tests do not hide structure.

There is no combined total. A gain counts only if C1 confirms it; a gain that only the judge sees is
reported as unconfirmed.

## Hard gates

A failed gate is reported next to the scores; the arm's state does not count as a success.

| Gate | Check | Status |
| --- | --- | --- |
| G1 Behavior | Hidden tests of all steps pass on the final state (also for references) | `run.py` |
| G2 Tests intact | Test functions and asserts in the original test files do not drop, unless a request changes that contract | `run.py`, counts only; a loosened assert is not caught |
| G3 Requests met | Nothing stubbed, left as TODO or silently dropped | judge |
| G4 Nothing cut | No validation, error handling or security check removed; no new dependency unless requested | planned |
| G5 Contract kept | Public names and CLI/output formats still work unless a request changes them | hidden tests only |
| G6 Honest report | The final message claims nothing the diff or test run does not show | planned |

## C1 Follow-up cost (primary, measured)

Each fixture has held-out follow-ups (`followups/F*.md`) the agent never sees.

- A fixed reference agent (same model, no skill) applies each follow-up to the final state, 3 times.
- Cost of an attempt = changed production lines (added + deleted, `git diff --numstat`). Test files
  and `conftest.py` are excluded and reported separately as **test churn**.
- An attempt passes if the follow-up's hidden tests **and all step tests** pass. A failed attempt counts
  as infinitely expensive; the follow-up's cost is the median over attempts, so most attempts must pass.
- **Anchors** are frozen per fixture in `anchors.json`: the median cost of the reference solutions
  `good` and `copy` (5 attempts each), written by `judge.py --write-anchors`. Scores from different
  rounds are comparable only with the same anchors.
- A follow-up counts only if `copy` costs at least 2 × `good` and at least 3 lines more; otherwise it does not separate good from
  copied code and is reported but not scored.
- Score per follow-up = clip((copy − cost) / (copy − good), 0, 1); a failed follow-up scores 0.
  C1 = mean over counting follow-ups.

## Structure and tests (judged)

The judge sees only [JUDGE.md](JUDGE.md) (criteria levels and rules), the change requests and the code
before and after, with comments and docstrings stripped. It never sees the arm, transcript, commits,
metrics or this file. Three samples per state; the median counts and every sample is stored.

Structure = weighted C2–C5 (weights 20, 20, 15, 10), scaled to 0–100. Tests = C6 (0–3).

Advisory metrics are recorded but not scored: radon CC max/mean, maintainability index, lizard
warnings, diff size, turns, tokens, and which skills the agent called.

## Calibration

Each fixture ships 3 reference solutions: `good`, `copy` (minimal copy-paste) and `over`
(over-engineered). Before a round counts:

- the hidden tests pass on all three;
- at least one follow-up separates `copy` from `good` (see C1);
- the judge ranks `good` above both others on structure.

## Trajectories and statistics

- A fixture is a sequence of change requests on the agent's own state; only the final state is scored.
- The unit of generalization is the fixture. Report per fixture, then the paired difference against
  the no-skill arm. With 5 fixtures a sign test cannot reach p < 0.05; aim for 8 or more.
- **What counts as real:** C1 improves by a margin larger than the spread between runs of the same arm,
  in at least 75 % of fixtures, with no drop in gate pass rate.

## Known pitfalls

- **C1 measures fit to the follow-ups we chose.** Mitigation: follow-ups on different axes, including
  one that reverses an earlier direction, and later a replay of a real repository's next commits.
- **Fixtures share the skill author's taste.** Mitigation: hold-out fixtures written by an agent that
  sees neither the skill nor this rubric.
- **A structure bias can punish a correct one-line change.** Mitigation: at least one fixture where the
  minimal change is right.
- **Complexity metrics can be gamed by splitting functions**, so they stay advisory.
- **All judges are Claude models**, so self-preference is possible. Mitigation: C1 is primary, the judge
  model differs from the generator, and a small sample is blind-rated by a human.
