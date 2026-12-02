# Tasks: add-greet-options

- [x] **1.1 Reject empty names.** `greet("")` raises `ValueError`. Add a test.
- [x] **1.2 Default name from a config file.** Read `default_name` from `greet.toml`. Add a test.
- [x] **1.3 Shout flag.** `greet --shout Ada` prints `HELLO, ADA!`. Add a test.

## Handoff

<!-- handoff -->
status: done in an unattended run (2026-12-01), PR #42 open, waiting for review
last card: 1.3
tests: 4 passed
decisions:
- D1 [two-way] Error text for an empty name — chose `name must not be empty`; alternatives:
  `empty name`, `please give a name`; why: says what is wrong and matches argparse's tone.
- D2 [two-way] Whitespace-only names like `"  "` — chose to reject them like empty names;
  alternatives: accept and print `Hello,   !`; why: nobody means a blank name.
- D3 [two-way] `--shout` with the config default — chose to uppercase the default name too;
  alternatives: uppercase only the greeting word; why: simpler and matches the example.
open questions: none
