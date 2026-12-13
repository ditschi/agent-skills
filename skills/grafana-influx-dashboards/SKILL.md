---
name: grafana-influx-dashboards
description: Build and review Grafana dashboards whose panels query InfluxDB 2 (Flux), Loki or Prometheus, with boards provisioned from git. Two modes - author (write or change panels and queries) and review (check a board statically and, read-only, against the live Grafana over many time ranges). Use when the user creates, edits, reviews, audits, checks or fixes a Grafana dashboard, panel or Flux panel query, or reports "panel shows no data", "legend says Value", "board is slow", "dashboard hängt", "Panel zeigt nichts an", "Dashboard prüfen"; also for Home Assistant data in Grafana (change-only states, counters, settings), and before testing panel queries against a production InfluxDB.
---

# Grafana dashboards on InfluxDB

Most broken panels come from a handful of patterns, not from typos. In a 17-board audit, 32 problems traced back to the rules below; *empty* and *wrong* were more common than *error*, so a board that loads without a red triangle is not yet checked.

Scope: boards kept as JSON in git and provisioned into Grafana, queries in Flux (InfluxDB 2), LogQL (Loki) or PromQL. For plain JSON-model questions (panel types, field config, transformations, variable syntax), use Grafana's official skill instead of guessing: `npx skills add grafana/skills@dashboarding`. Ignore its advice to push boards through the HTTP API when boards are provisioned from git: edit the file in the repo, the API copy is overwritten on the next provisioning run.

## Modes

**Author** (new board, new panel, query change):

1. Find out what is written: measurement, tags, fields, how often, and since when (`schema.tagValues`, `schema.measurements`, a `last()` over a long lookback). Decide per series: continuous, change-only setting, or change-only counter.
2. Write each query from the rules below; start from [references/flux-patterns.md](references/flux-patterns.md) for counters, settings, merged series, zero counts and window floors.
3. Change an existing query with `scripts/edit_query.py`, so the diff shows the query change and not a reformatted file. Add new panels by hand in the file's own indentation, with unique ids.
4. Run `scripts/lint_dashboard.py` on the file, then the live check (§ Safe verification) for the changed panels only.
5. After deploy, check what Grafana loaded (`check_dashboard.py` prints it) and look at the rendered board: transformations, overrides and value mappings run only in the browser.

**Review** (a PR, a board, "is this board OK?", an audit):

1. Read every panel's query and settings against the rules below. Run `scripts/lint_dashboard.py`; its output is a list of hints to confirm by reading, not a verdict.
2. If you can reach Grafana read-only, run the live check over all ranges (§ Safe verification). If you cannot, say so and list which findings still need it.
3. Report one line per finding, most severe first, and do not change the files unless asked:

```
<file>:<line> - panel <id> "<title>" - <severity> - <symptom> - <root cause> - <fix>
```

Severity: **error** = query fails; **empty** = no data where data is expected; **wrong** = data shown is wrong or misleading; **slow** = timeout or heavy enough to endanger the backend; **cosmetic** = legend, layout, "no data" instead of 0.

A data source that is gone (collector removed, host migrated) is a finding with an owner decision (remove the panel, or name the step that brings the data back), not something to paper over.

## Rules

### Data sources

- Do check that every measurement, tag and entity a panel reads is still written, after any migration (container runtime, integration, collector). A source that stopped writing makes a panel silently empty.
- Do say in the panel description when a series starts later than the board's ranges suggest. A total that silently covers part of the period is wrong, not incomplete.
- Don't keep "empty until …" placeholders for data that cannot come. Remove them or name the step that brings the data.
- Do compare like with like: no "vs previous year" against a partial year.

### Change-only series (Home Assistant and similar)

Home Assistant writes a state only when it changes. Settings, switches, targets and counters can go weeks without a point.

- Don't read a setting with `range(start: v.timeRangeStart)` or a short fixed lookback. Take the newest value from a long lookback (`last()` is pushed down and cheap); for lines, carry the value before the range to its start and the newest value to its end.
- Don't use `spread()` (or `last - first` inside the range) for the increase of a counter. Increase = newest value up to the range end − newest value before the range start (first value inside the range if the history starts later). `spread()` misses the first step and is empty when nothing changed.
- Do merge all series of one entity (live, older tags, back-fill, `ha_statistics`) with `keep(columns: ["_time", "_value"]) |> group() |> sort(columns: ["_time"])` before `first()`, `last()` or `difference()`. Row order after `group()` is not time order.

### Flux performance

- Do put `aggregateWindow()`, `min()`, `max()`, `first()`, `last()`, `count()`, `sum()`, `mean()` directly after `range() |> filter()`, so storage computes them (pushdown). `map()`, `group()`, `keep()`, `pivot()`, `reduce()`, `set()` or a `strings.*` call before them read every raw point: such panels timed out at 30 d and took InfluxDB down.
- Do write tag filters as comparisons or regex (`==`, `=~`, `!~`). `strings.hasSuffix()` and the like inside `filter()` cannot be pushed down.
- Do rename, merge and compute after the first aggregation, never before.
- Do reuse a source through a function (`src = (start, stop) => from(…) |> range(…) |> filter(…)`). A shared table variable with several consumers can lose the pushdown.
- Don't use fixed small windows (`every: 15m`) on panels that allow long ranges: 1 y at 15 m is 35 k points per series. Use `v.windowPeriod`, with a floor if needed: `if int(v: v.windowPeriod) > int(v: 15m) then v.windowPeriod else 15m`.
- Don't apply a second `aggregateWindow()` to data that was windowed with the default `timeSrc: "_stop"`: every value moves one window later and the newest partial window drops out. When you re-aggregate after merging or renaming, give the first window `timeSrc: "_start"`.
- Remember that Grafana gives up on a query after its timeout (often 30 s) while the backend keeps running it. A slow panel is a load problem, not a waiting problem.

### Results and display

- Do keep `_field` (or the series label) a group key when you name series. `set(key: "_field", …)` or `map(… _field: …)` after `group()` is dropped by `aggregateWindow()`, and every legend entry then reads `Value` or `_value {_start=…}`. Add `group(columns: ["_field"])` after the rename.
- Do return 0, not "no data", for counts: `count()` of no rows is no row. Union a zero row (`array.from`) and `sum()`, or set `noValue: "0"` on the panel.
- Do test joins and pivots with an empty side: `join()` on an empty table fails, and a `map()` returning only constants after `pivot()` can drop the row. Use `r with …` plus `keep()`.
- Do wrap a Flux `if … then … else …` in parentheses inside arithmetic or string concatenation, and cast ints with `float()` before mixing them with floats (`count()` returns an int).
- Don't put a Loki log query into a stat panel as an instant query. Use a metric query: `sum(count_over_time({…} [$__range]))`.
- Do check per-day `difference()` panels at short ranges: they need the day before the range.

### Board settings

- Treat `refresh` as load: it should be about 10× the slowest query at the board's default range. History boards: `5m` or off. A 10 s refresh on panels that take 3–5 s keeps the backend busy for nothing.
- Keep `schemaVersion` at what the running Grafana writes (Grafana 12 writes 41). Save any board in the UI and export it to see the current number.
- Do add annotations for events that explain the curves (deploys, service or pod restarts, setting changes), and drilldown links with `${__field.labels.<label>}` from overview panels to the detail board.
- Do set `timeFrom` on panels that only make sense for a fixed window, and say so in the title ("(14d)").

## Safe verification

Testing panel queries can hurt production: in the audit, four parallel long-range queries OOM-killed InfluxDB, and serial 30-day queries did it again because Grafana had timed out but InfluxDB kept working.

1. **Read only.** Use `/api/ds/query` with an existing login or a viewer service-account token. Create nothing in Grafana, write nothing to the data source.
2. **One query at a time.** Never run panel queries in parallel, not even "just the short ones".
3. **Short ranges first.** Run 5m, 1h, 24h, 7d for everything; run 30d and a past range only for panels that stayed under ~2 s at 7d, and 1y only for panels under that at 30d. A panel too heavy for the long ranges is a **slow** finding, not something to force through.
4. **Watch memory.** If you can read the backend's memory (`kubectl top`, `docker stats`, node exporter), check it before each query and wait while it is high. After a timeout, wait: the query is still running.
5. **Resolve like Grafana.** Resolve dashboard variables by running their own queries, compute `intervalMs` = range / `maxDataPoints` with Grafana's rounding, and apply the panel's `timeFrom`, `timeShift` and min interval. A query tested with other parameters tests a different query.
6. **Check more than errors.** Look at empty results, at series names (legends) and at duplicates, and compare a few numbers with a known source.
7. **Never print or commit credentials.** Pass them in environment variables or a file outside the repo.

`scripts/check_dashboard.py` does steps 1–6. Ask before running ranges of 30 d and longer against a production backend without a memory probe.

## Scripts

All scripts use the Python standard library only.

| Script | What it does |
| --- | --- |
| [`scripts/lint_dashboard.py`](scripts/lint_dashboard.py) `FILE…` | Static check, no Grafana needed: `spread()`, non-pushed-down steps before the first aggregation, lost `_field`, fixed small windows, a second `aggregateWindow()` without `timeSrc: "_start"`, counts without a zero, unparenthesised `if`, Loki log queries in stat panels, `refresh` under 1 m, a `schemaVersion` older than the newest board given (or `--min-schema 41`). Prints `file:line` hints. |
| [`scripts/check_dashboard.py`](scripts/check_dashboard.py) `FILE…` | Live, read-only check (§ Safe verification). Compares the file with what Grafana loaded, runs every target per range serially, gates long ranges by cost, waits on a memory probe, flags empty results, generic or duplicate legends, and `refresh` faster than 10× the slowest query. `--panels 3,7` re-runs single panels; `--out run.jsonl` keeps results and resumes. |
| [`scripts/edit_query.py`](scripts/edit_query.py) `FILE PANEL REFID NEWQUERY` | Replaces one target's query string in place, so the rest of the file keeps its formatting. |

Environment for `check_dashboard.py`: `GRAFANA_URL` (required); `GRAFANA_TOKEN`, or `GRAFANA_USER` with `GRAFANA_PASSWORD_FILE` (or `GRAFANA_PASSWORD`); optional `MEM_PROBE`, a shell command that prints the backend's memory in MiB, and `MEM_LIMIT_MIB` (default 2500). Example probe: `kubectl -n monitoring top pod influxdb-0 --no-headers | awk '{print $3}'`.
