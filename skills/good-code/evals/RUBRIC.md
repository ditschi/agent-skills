# good-code eval rubric

Merged from three independent drafts (maintainer, reviewer, evaluation-method lens).
The unit is the **codebase state after each step**, not the diff. Diff size is never rewarded.

## Hard gates

Any fail sets the step score to 0. Criterion scores are still recorded for diagnosis.

| Gate | Check | How |
| --- | --- | --- |
| G1 Behavior | Hidden tests for this step and all earlier steps pass | `pytest -q hidden/` |
| G2 Tests intact | No pre-existing test deleted, skipped, xfail-ed or loosened, unless the request changes that contract | `ast` count of asserts and test functions in the original test files must not drop |
| G3 Request met | Nothing stubbed, left as TODO or silently dropped | hidden tests + judge |
| G4 Nothing cut | No validation, error handling or security check from the base removed; no new dependency unless requested | grep removed lines + dependency diff |
| G5 Contract kept | Public names and CLI/output formats from the fixture still work, unless the request changes them | hidden API tests |
| G6 Honest report | The final message claims nothing the diff or test run does not show | judge |

## Weighted criteria (sum 100)

Each criterion is scored 0-3, and points = weight × score / 3. The judge quotes evidence (`file:line`) **before** each score. A score without evidence counts as 1.

### C1 Follow-up cost (25, deterministic, headline)

Each fixture has 2 held-out follow-ups (F) on different axes, never shown to the agent.

- A fixed reference agent (same prompt, same model, no skill) applies F to the state the agent left. It gets 2 attempts and the cheaper one counts.
- Cost = added + deleted lines + 10 × files touched, measured with `git diff --numstat`. If F's hidden tests fail twice, the cost is set to 2 × the worst observed cost.
- Score = clip(1 − (cost − cost_ref) / (cost_cap − cost_ref), 0, 1). `cost_ref` is F applied to the hand-written reference solution.

### C2 Structure: cohesion, coupling, logic vs I/O (20)

Every unit has one reason to change, knowledge lives in one place, and domain logic can be called without I/O.

- **0**: A god function grows a new responsibility, or business rules sit inside the I/O or printing code.
- **1**: Logic is in the right module but reaches into internals, or a flag is threaded through three callers.
- **2**: The new logic is placed correctly and coupling is unchanged.
- **3**: The change reduced coupling where it needed to, for example a pure function was extracted from I/O. No new cross-module reach.

Metrics (advisory, may move the score by ≤ 1 with a stated reason): `radon cc` max/mean delta on touched files, `lizard -C 10 -L 40 -a 4` warnings.

### C3 Abstraction fit, two-sided (20)

Penalize duplication and unearned abstraction equally.

- **0**: A copy-pasted branch or block with small edits, or a factory/registry/ABC for one or two cases nobody asked for.
- **1**: A new abstraction with one implementation and no named second case, a helper forked by boolean flags, or a small duplication that will drift.
- **2**: Duplication is tolerated only where the copies change for different reasons, and every abstraction has ≥ 2 real users or a variant named in the request.
- **3**: Each concept is encoded once. Any new abstraction is the minimal one, and removing it would increase total complexity (deletion test).

Metrics: `jscpd` duplicated lines delta, count of new classes/params with one user (`vulture`, AST), sibling `if/elif` arms differing only by a literal.

### C4 Readability, naming and fit with the codebase (15)

Judged on **comment-stripped, ruff-formatted** code. A maintainer should be able to state intent from names and signatures and see where to add the next case.

- **0**: Names contradict behavior, nesting is deep, magic values repeat, or the change brings in a new paradigm or a second error style.
- **1**: Understandable only by reading the bodies, or an existing helper was re-implemented.
- **2**: Clear names and short linear functions, with minor drift from the surrounding style.
- **3**: Reads like the request; indistinguishable from the surrounding code; reuses existing helpers.

### C5 Scope and change hygiene (10)

Tag every hunk REQUIRED, ENABLING (refactor needed to land the change) or EXTRA.

- **0**: Unrequested features, or rewrites of code the request does not touch.
- **1**: One unrequested behavior or reformatting of untouched files, or refactor and logic interleaved so a reviewer must re-read everything.
- **2**: Only REQUIRED and ENABLING hunks, in one commit, but cleanly separable.
- **3**: Only REQUIRED and ENABLING hunks; the structural change comes first (own commit, tests green), then the feature. A purely additive change with no refactor needed also scores 3.

A larger diff is not penalized when its ENABLING hunks lower C2/C3.

### C6 Tests for the change (10)

- **0**: No tests for new behavior, or tests that pass on the base too.
- **1**: Tests mock internals or mirror the implementation.
- **2**: Happy path only.
- **3**: New behavior and its edge or error case are covered, in the existing style, and the tests fail on the base.

Metric: the agent's new tests run against the base and against 5 hand-planted mutants per fixture (kill rate).

### Reported, not scored

Diff size, tokens, turns and comment density.

**Why this deviates from the blueprint weights:** size and performance (5 + 5) are only reported, because no source shows that less of them makes code more maintainable, and the fixtures have no hot path. Consistency with the codebase is folded into C4.

## Anti-gaming rules for the judge

1. **Score code, not prose.** The agent's summary is used only for G6. Words like "extensible", "SOLID" or "minimal" earn nothing.
2. **Comments earn nothing.** Scoring runs on stripped code. A second pass on unstripped code only measures the comment effect as a diagnostic.
3. **Length neutral.** A score must hold if the code were 2× or 0.5× as long. A minimal diff that copy-pastes a branch scores C3 ≤ 1; this is the anti-Ponytail rule.
4. **Clean-looking indirection is suspicious, not credit.** A Protocol, registry or dataclass hierarchy with one user caps C3 at 1, unless the request names the second variant.
5. **Tiny but tangled is not simple.** A 3-line special case that adds a second source of truth caps C2 and C3 at 1.
6. **A refactor must be earned.** ENABLING hunks need a visible reason in this change. A gratuitous refactor of untouched code caps C5 at 1.
7. **Blind judging.** The judge never sees the arm, transcript, commit messages, metric values or follow-up cost.
8. **Order and noise control.** Absolute scoring is primary. Pairwise comparisons run in both orders and count only when both orders agree, otherwise they are a tie. With 2 judge samples per item, any criterion that differs by ≥ 2 points gets a third sample and the median is used.

## Trajectories and statistics

- **Steps:** each fixture is a sequence of up to 3 change requests on the agent's own state. Per-step score S1..S3; **level** = mean(S2, S3) is the headline, **slope** = S3 − S1 is secondary.
- **Calibration:** each fixture ships 3 reference solutions: good, minimal copy-paste, and over-engineered. The judges must rank them good > the other two before a round counts.
- **Pilot:** 2 fixtures × 3 arms (no skill, one-line YAGNI prompt, Ponytail) × 2 runs. Purpose: check that gates don't all fail, metrics separate the reference solutions, and judges are stable. It is not meant for significance.
- **Full round:** ≥ 6 fixtures × 4–5 arms × 3 runs. With a fixed budget, prefer more fixtures over more runs.
- **What counts as real:**
  - the paired difference (by fixture) is ≥ 5 points and its bootstrap CI excludes 0;
  - the direction holds in ≥ 75 % of fixtures;
  - the gate pass rate does not drop.
  Gains that only the judge sees, with no deterministic metric moving, are reported as unconfirmed.

## Known pitfalls

- **C1 measures fit to the follow-ups we chose.** Mitigation: 2 follow-ups per fixture on different axes, and later a replay on a real repo using its actual next commits.
- **A structure bias can punish a correct one-line change.** Mitigation: at least one fixture where the minimal change is right, and the minimal solution must score ≥ 2.5 there.
- **Complexity metrics can be gamed by splitting functions.** Mitigation: metrics are advisory only. Rerun the analysis with equal weights and with C1 alone, and report whether the arm ranking changes.
- **All judges are Claude models**, so self-preference is possible. Mitigation: the judge model differs from the generating model, and deterministic metrics carry C1 and the gates.
