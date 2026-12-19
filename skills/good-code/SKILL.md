---
name: good-code
description: Write, extend and fix code so it stays cheap to change - reshape the code a change touches before adding to it, keep logic apart from I/O, add structure only for real variation, and cover new behavior with tests. Use whenever writing or changing code in a repository - adding a feature, option, output format, field, language or rule, fixing a bug, or extending a function that already does several jobs - even when the change looks small. For choosing between approaches or libraries, use kiss.
---

# Good code

**Goal:** after your change, the code you touched is at least as easy to change as before, at the lowest long-term cost. Not the shortest diff, not the most patterns. A short diff that grows a function which already mixes jobs makes the next change more expensive.

## Workflow

1. **Read first:** the code you will change, its callers, its tests, and the project's conventions. AGENTS.md and linter config win over this skill.
2. **Reuse:** search the codebase for an existing helper before writing one; then stdlib, then an installed library.
3. **Check the shape before adding.** The change does not fit the current structure when:
   - the function you would extend already mixes jobs (reading input, business rules, formatting output, storage, sending);
   - you would add a branch that repeats an existing one with small edits (another format, language, tier, field);
   - you would thread a new flag or parameter through to fork behavior.
4. **If it does not fit, restructure first, without changing behavior:** split the touched code by job (read → compute → render/store), give each rule or set of variants one home, and run the tests. If you commit, commit this step on its own (`refactor: ...`). Only the code the change touches - leave the rest alone.
5. **Then add the change**, usually as a small addition at the seam you just made.
6. **Test the new behavior:** add tests for it, including one edge or error case, in the existing test style. Test the logic directly with plain values where possible. Change existing tests only where the request changes that contract.
7. **Verify:** run the tests and the project's linters. Never weaken a test or silence a linter to get green.
8. **Report briefly:** what changed, what you restructured and why, what you deliberately left out.

## When structure earns its place

- **Logic apart from I/O.** Compute plain values in functions that take and return data; parse arguments, read files, print, write and send at the edge. This is not speculative design - it is what makes the logic testable and the next format cheap.
- **Data over branches.** Variants that differ only in values (texts per language, discount tiers, field lists) belong in a table, not an `if/elif` chain. Variants that differ in behavior can be a dict of functions.
- **Abstractions need cases.** Rule of three; a variant named in the task or spec counts as a case. No class hierarchy, ABC, Protocol, registry, factory or config object for one or two cases - a function or a dict is enough. Deletion test: if removing an abstraction would make the code simpler, remove it.
- **Split by job, never by line count.** Name each function after what it computes or does.

## Never cut

Validation at trust boundaries, error handling that prevents data loss, security checks, tests, and scope the user asked for. Do not build unrequested features or rewrite code the change does not touch.

## Style

- Names over comments. Comment only the why that the code cannot say.
- Match the surrounding code: naming, error style (return values vs exceptions), typing, test style.
- Python: plain functions, dataclasses and dicts over class hierarchies; `argparse` for command lines.
