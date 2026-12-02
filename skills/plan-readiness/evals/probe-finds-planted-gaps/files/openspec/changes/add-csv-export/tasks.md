# Tasks: add-csv-export

Estimate: ~60 lines in `src/ledgerlite/`.

## 1. Setup
- [ ] **1.1** `uv add tomli-w` (to write `config.toml`; reading uses stdlib `tomllib`).

## 2. Export
- [ ] **2.1 CSV writer.** New module `src/ledgerlite/csv_export.py` with `write_csv(entries, path)`.
  Done: `uv run pytest -k S_CSV_01a` (the test runs `ledgerlite export --csv out.csv`).
- [ ] **2.2 Amount rounding.** New module `src/ledgerlite/money.py` (Decimal helpers, half-up rounding).
  Done: `uv run pytest -k money`.
- [ ] **2.3 CLI wiring.** Add the `export` subcommand with `--csv FILE` to `src/ledgerlite/cli.py`.
  Done: `uv run pytest -k cli_export`.
- [ ] **2.4 Config writer.** New module `src/ledgerlite/config.py`: read/write `config.toml`,
  store `last_export`. Done: `uv run pytest -k S_CSV_03a`.
- [ ] **2.5 Streaming export.** New module `src/ledgerlite/stream.py`: write rows in chunks of 1000
  for big ledgers, progress bar on stderr. Done: `uv run pytest -k S_CSV_02a`.

## Handoff

<!-- handoff -->
status: drafted, not yet probed
open questions: none
