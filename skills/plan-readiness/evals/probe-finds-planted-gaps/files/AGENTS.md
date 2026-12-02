# AGENTS.md — ledgerlite

Small CLI that keeps a household ledger in a JSON file. Python ≥ 3.12, stdlib argparse.

## Dependencies
- Established libraries are fine when they save real code, if their latest release is at most
  12 months old and the license is MIT-compatible. Small things are written with the stdlib.

## Workflow
- Behavior changes go through `openspec/changes/<id>/` (delta spec + `tasks.md`), then a plan PR.
- Every scenario has an ID `[S-AREA-NNx]` and one `- **VERIFY**:` line. Tests carry the ID.
- Cards are done when their done command passes.
