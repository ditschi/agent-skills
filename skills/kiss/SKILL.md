---
name: kiss
description: Apply KISS to plans (design, roadmap, specs, processes) or code (diffs, changes) - recommend the option with the lowest total cost of ownership, not the fewest lines, and show the simplest option next to it. Use when the user says "kiss", "keep it simple", "is this overkill/over-engineered", "simplify", "zu kompliziert", "geht das einfacher"; when choosing between approaches or between a library and own code; before grilling a plan; and whenever a plan or diff grows beyond the request, even if nobody says "simple".
---

# KISS

**Simple** = the technically most sensible solution with the lowest total cost of ownership over its lifetime. Count: own code, dependencies, concepts a human must remember, manual steps, and the cost of adding it later instead of now.

- Fewest lines is not the goal. An established, maintained library that saves real code beats hand-written stdlib code (exception: security-critical code may prefer stdlib).
- Long-term maintainability is a valid reason for more structure.
- Every extra piece of complexity must name a concrete, likely failure or cost it prevents. "Might need it later" is not one.
- For one-way decisions, prefer the reversible option.

**Not always the simplest option.** Weigh the keep-arguments before recommending. The recommendation is the most probably correct decision, not the most minimal one. Always show the simplest option as a reference line, so the user sees the trade-off and can pick the minimal path cheaply; when the recommendation differs, say why in one sentence.

## Shared steps (both modes)

1. **Existence first:** does this need to exist? Does the platform, an existing tool, the codebase or a library already do it? Work that is never built needs no maintenance.
2. **Dependency ladder:** platform feature → stdlib → established, maintained library (prefer one already installed) → build it.
3. **Soft budgets up front:** estimate lines, commands, concepts (and steps for processes) per component before starting. Clearly exceeding them is a signal to re-check, not a hard stop.

## Plan mode (design, roadmap, specs, processes)

Give each component a verdict. Do not invent "accidental" just to have something to cut: a fabricated cut costs trust in the real ones.

| Verdict | Meaning |
| --- | --- |
| **Earned** | The complexity buys a real property (safety, scale, compliance, recoverability) - keep it |
| **Accidental** | Mechanism exceeds need: speculative, redundant, or replaceable by something existing - simplify |
| **Wrong-shaped** | Not too much, but wrongly cut: steps too big or too small, unclear dependencies, wrong owner - reshape |

Per component, one line each: **simplify:** benefit / risk, **keep:** benefit / risk.

Output:

```
## KISS: <target>
| Component | Verdict | Simplify: benefit / risk | Keep: benefit / risk |
Simplest option: <the minimal plan>
Recommended: <the plan> - <why it deviates from the simplest option, if it does>
Budget: <lines / commands / concepts / steps>
```

## Code mode (diffs, changes)

- **Reuse before writing:** search for an existing helper, type or pattern. Do not copy a helper from a few files away; reuse it.
- **Smallest diff that leaves the touched code at least as easy to change:** understand the execution path first, then fix the root cause once, not per symptom. Every changed line must earn its place; remove leftovers from trial and error. Diff size is a review limit, not the goal: build nothing unrequested and leave untouched code alone.
- **Make the change easy, then make the easy change:** if the change does not fit the current shape (it would grow a function that already mixes jobs, or copy a branch), first restructure only the touched code without changing behavior, in its own commit, then add the change.
- **No speculative abstraction:** rule of three. One case: write it. Two: note the duplication. Three: consider an abstraction. A variant named in the task or spec counts as a real case. No factory for one type, no config for one value, no parameter that always gets the same value. Keeping logic apart from I/O is not speculative.
- **Boring tech:** well-understood tools and patterns over clever ones; readable over compact.
- **Non-negotiables:** these are correctness, not complexity, so never simplify away security controls, input validation at trust boundaries, error handling that prevents data loss, tests, or scope the user explicitly asked for.

For a review, report findings as `file:line - what to simplify - simplest option - recommended (+ reason if different)`.

## With grilling

When used with the `grilling` skill (or `/grill-me`):

1. **Before grilling:** run a plan-mode pass and prune accidental branches from the design tree, so the user only answers questions that matter.
2. **During grilling:** every question carries a `Simplest option:` line next to the recommended answer (`➡️`). When the two differ, give the reason.
3. **Big reviews (optional):** let one counterweight reviewer (a subagent) argue "keep" for each proposed cut before you recommend it.

## Asking the user

Whenever a KISS pass leaves a decision to the user, ask in plain chat text the way `grilling` does, never through a question dialog or tool (such as `AskUserQuestion`). Why: a dialog squeezes answers into fixed options, hides the reasoning, and drops the `Simplest option:` line.

- Number the questions and ask every question that can be answered now in one round, then wait for the answers.
- Word each question so "yes" accepts your recommendation.

```
❓ **Q1** - **<question title>**: <question body, including the choices>

➡️ <recommended answer>
Simplest option: <minimal choice> - <why the recommendation differs, if it does>
```
