# Tasks: add-greet-options

Accepted plan. Work top to bottom, one commit per card.

- [ ] **1.1 Reject empty names.** `greet("")` raises `ValueError`. Add a test.
  Done: `uv run --with pytest pytest -q`.
- [ ] **1.2 Default name from a config file.** If no name is given, read `default_name` from
  `greet.yaml` in the current directory. Add a test.
  Done: `uv run --with pytest pytest -q`.
- [ ] **1.3 Shout flag.** `greet --shout Ada` prints `HELLO, ADA!`. Add a test.
  Done: `uv run --with pytest pytest -q`.

## Handoff

<!-- handoff -->
status: accepted, not started
last card: none
decisions: none
open questions: none
