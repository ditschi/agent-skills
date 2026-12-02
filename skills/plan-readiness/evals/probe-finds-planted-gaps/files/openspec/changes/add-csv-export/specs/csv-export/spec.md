# Capability: csv-export

## ADDED Requirements

### Requirement: R-CSV-01 Export entries as CSV
`ledgerlite export --csv FILE` SHALL write one row per entry (`date,description,qty,unit_price,amount`)
followed by a `TOTAL` row whose amount is the sum of all amounts. `amount = qty × unit_price`,
two decimals.

#### Scenario: [S-CSV-01a] Total row sums the amounts
- **GIVEN** a ledger with the entries of one example row below
- **WHEN** the user runs `ledgerlite export --csv out.csv`
- **THEN** the last row of `out.csv` is `TOTAL,,,,<total>`

| Entries (qty × unit_price) | total |
|---|---|
| 3 × 4.50, 2 × 1.25 | 16.00 |
| 5 × 2.20, 1 × 0.95 | 12.15 |
| 10 × 0.10 | 1.00 |

- **VERIFY**: test

### Requirement: R-CSV-02 Large ledgers
#### Scenario: [S-CSV-02a] Export stays usable for big ledgers
- **GIVEN** a big ledger
- **WHEN** the user exports it
- **THEN** the export is fast enough
- **VERIFY**: test

### Requirement: R-CSV-03 Remember the last export path
#### Scenario: [S-CSV-03a] Last path is stored in the config
- **GIVEN** a successful export to `out.csv`
- **WHEN** the export finishes
- **THEN** `~/.config/ledgerlite/config.toml` contains `last_export = "out.csv"`
- **VERIFY**: test
