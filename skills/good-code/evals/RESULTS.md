# Eval results

Generator `sonnet`, judge `opus`, follow-ups applied by `sonnet` without skill. Total score 0-100 per
[RUBRIC.md](RUBRIC.md), mean of steps 2 and 3 over 2 runs. Follow-up cost counts production code only.

## Round 1 (2026-12-19): pilot baseline vs good-code v1

| Arm | extend-order-report | extend-signup | max CC (order / signup) | C2 structure | C6 tests |
| --- | --- | --- | --- | --- | --- |
| good-code v1 | **88.9** | **83.4** | 6 / 14-16 | 2.75-3 | 3 |
| no skill | 67.4 | 56.4 | 11 / 17-18 | 1-1.25 | 0-1.5 |
| one-line YAGNI | 55.1 | 60.6 | 14-15 / 17-18 | 0-1 | 0-0.25 |
| Ponytail (c018488) | 48.8 | 57.9 | 15-21 / 17 | 0-1 | 0 |
| reference good | 78.4 | 81.7 | 7 / 11 | 3 | 0 |
| reference copy-paste | 42.8 | 40.2 | 16 / 18 | 0 | 0 |
| reference over-engineered | 43.2 | 31.0 | 6 / 6 | 1-2 | 0 |

Findings:
- Without a skill, Claude does not over-engineer here; it grows the god function and rarely adds tests.
  Minimal-diff prompts (YAGNI, Ponytail) make structure worse than no prompt.
- good-code v1 restructures before extending (logic apart from I/O, tables for variants) and adds tests.
- Follow-up cost (C1) barely separates arms on fixtures this small (production follow-up diffs of 11-23 lines);
  the deterministic signal so far is max cyclomatic complexity.
- Not yet shown: behavior on a fixture where the minimal change is right (over-engineering trap), on
  whole-codebase refactoring, with Opus as generator, and with more than 2 runs.
