---
name: plan-readiness
description: Make a scenario-based plan ready for an unattended run, run it unattended, and review its decisions once the run is done. Use before opening a plan PR or calling a plan final ("plan is ready", "readiness probe", "is this plan executable?"); when starting or working in an unattended agent session ("work through tasks.md unattended", "run it while I'm away", "run overnight", "nachts durchlaufen lassen"); when an executor meets a question the plan does not answer; and for the decision review after the run ("decision review", "walk me through the decisions", "morning review").
---

# Plan readiness

Goal: the human starts an agent on a plan they consider final, leaves, and finds a finished, reviewable result when they come back. Three parts, one per phase:

1. **Probe** (planning agent, before the plan PR): find the questions the executor would hit, while the human is still there to answer them.
2. **Unattended run** (executor): decide by reversibility - continue and log two-way questions, stop early on one-way questions.
3. **Decision review** (human + agent): once the run is done or has stopped, grill the human over every logged decision before the PR is approved.

Terms: *plan* = the change folder (delta spec with scenarios, task cards with done commands, a line estimate). *Handoff block* = the status section at the end of the task file (in specward: the `<!-- specward:handoff -->` block of `tasks.md`). Adapt names to the project; the procedure is generic.

## 1. Probe

**When:** after the delta spec and the task cards are drafted, before the plan PR is opened (or before the human is told the plan is ready). Run it again after big plan changes.

**Why:** a grilled plan still breaks at execution time on things nobody worked through: a wrong number in an example, a dependency that fails the project's rule, a done command that can only pass after a later card, cards that clearly exceed the estimate, a human step (a DNS record, a secret, an answer) buried between agent cards. A test sketch per scenario finds them cheaply.

**How:** one subagent, read-only. Give it the paths of the delta spec, the task file, the project's agent instructions and its dependency rule, and this prompt:

```
You are the readiness probe for the plan in <change folder>. Do not write to the repository;
scratch files go to <scratchpad>. Return findings only, no sketches, no praise.

1. For every scenario, sketch one test (in your head or in scratch files). Report each scenario
   you cannot sketch a test for (vague THEN, missing GIVEN data, untestable VERIFY line).
2. Compute every example row. Where a row involves arithmetic or counting, run code. Report each
   row whose expected value does not follow from its GIVEN/WHEN.
3. For every new dependency, check online (package index, release date, license) against
   <dependency rule>. Report each one that fails on today's date.
4. For every card, check that its done command can pass with only this and earlier cards done.
   Report each one that needs a later card.
5. Compare the cards to the line estimate. Report it if they clearly exceed it.
6. List every step only the human can do. Each must sit either before the first agent card
   (prep that is safe before the change exists: create a record, issue a key or secret, answer
   a question; with a check the agent can run) or after the merge (deploy, live test, cutover,
   approval). Report each one in between, and each precondition hidden in another plan.

Format: one line per finding: `<scenario/card/row> - <problem> - <suggested fix>`.
If there are none, answer `no findings`.
```

**Findings:** each one is either

- grilled with the human (`grilling` skill) and fixed in the plan, or
- logged in the handoff block as a two-way decision entry (format below) when it is reversible and the human need not decide.

Human steps move to a first card ("card 0", done before the run) or a closing block after the merge; a step that fits neither splits the change.

Open the plan PR only when no finding is left. Record in the handoff block that the probe ran, its date, and what it found.

## 2. Unattended run

**Why reversibility:** stopping on every gap wastes the unattended time; deciding everything silently wastes the review. A wrong two-way guess costs one fix commit; a wrong one-way guess costs rework of everything built on it.

**Classify** each question the plan does not answer:

- **One-way** if it is on the project's one-way list (agent instructions or design doc), or the plan names it as one-way. Without a project list, use this default:
  - on-disk format (lock files, spec format, saved data)
  - public CLI or API interface
  - security-critical code
  - accepted spec text, including a test that contradicts it
  - new runtime dependency
  - architecture across module boundaries
  - a choice that several later cards build on
  - the counterweight subagent disagrees with the best guess
- **Two-way** otherwise, e.g. the wording of an error message, a private helper's name, the order of output lines.

**Counterweight (optional):** for a non-trivial two-way guess, ask one subagent to argue against it. If it disagrees and you cannot show it is wrong, treat the question as one-way.

**Two-way: continue and log.** Take the best guess (apply `kiss` if installed) and append an entry to the handoff block:

```
- D<n> [two-way] <question> — chose <choice>; alternatives: <…>; why: <…>
```

Number entries consecutively across the whole change. One question per entry. Keep it short enough to read aloud.

**What counts as a decision:** every detail the plan leaves open that you fill in yourself, not only the questions you noticed as questions. Typical ones: the text of an error or log message, a name visible outside one function, behaviour at an edge the plan did not mention (empty, missing, duplicate, whitespace), file or test layout, an order you picked. Before you commit a card, compare what you built with the card's text and log each gap you filled. The decision review can only check what is logged, so `decisions: none` after a real card almost always means a missed entry.

**One-way: stop early.**

1. Finish and commit every card that does not depend on the question.
2. Write into the handoff block: the question, the cards it blocks, and 2-3 prepared options with a recommendation.
3. Push the branch. Do **not** open a PR: a PR means "ready for review", the handoff block is where the human reads the question.
4. Stop and say in one line why.

**Stuck done-check.** If a card's done command still fails after the third attempt to make it pass, stop as above and put the failing output (≤ 40 lines) into the handoff block. Never weaken a test or the done command to get past it.

**Gates once, at the end.** Between cards run only the card's done command (its own test). Slow gates run once per change, in the background, in parallel with the branch diff review: the full check (lint + all tests), mutation testing on the changed modules only, screenshots once per package. Then close all gaps in one go: kill every surviving mutant in changed code with one `test:` commit; a mutant no test can kill (equivalent) becomes a two-way decision entry with the reason. Push and open the PR; CI is the gate.

**Red CI.** After opening the PR, turn on the host's CI auto-fix if it has one (Claude desktop: Auto-fix), else fix red CI yourself. At most 3 fix rounds; then put the failing output (≤ 40 lines) into the handoff block, leave the PR open and stop with one line why.

**Why once:** a mutation run can take an hour and per card it finds little; per-card full checks and screenshots repeat work CI does anyway.

**Always:** keep the handoff block current after every card (status, last card, gates, decisions), so a stopped run can be resumed or reviewed from it alone.

## 3. Decision review

**When:** the human comes back to a finished or stopped unattended run, before approving the PR.

**How:** use the `grilling` skill over the decision entries in the handoff block, **one entry at a time**:

1. Explain the question, the choice, the alternatives and why, in plain words and with the code or text it affected.
2. Ask the human to confirm or change it. Give your recommendation; if hindsight changed it, say so.
3. Append to the entry ` — confirmed` or ` — changed: <what>`.

Every `changed` entry becomes a fix commit on the branch (red test first where behavior changes) before the PR is approved. Exception: when the fix needs new accepted spec text, which this PR cannot accept, record it as a follow-up in the project's roadmap and name that follow-up in the entry (` — changed: <what>, follow-up in <change>`). When all entries are answered, say so and list the fixes and follow-ups.

## Example (specward)

In a specward project the plan is `openspec/changes/<id>/`, the one-way list is in `docs/design/DESIGN.md` §5, the card gate is `just test -k <scenario ID>`, and the end-of-change gates are `just check` (includes `specward check`) and `just mutation "<pkg>.<module>*"`. Other projects: substitute their plan folder, list and gate.
