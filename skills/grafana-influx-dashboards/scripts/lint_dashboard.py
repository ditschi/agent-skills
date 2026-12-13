#!/usr/bin/env python3
"""Static check of Grafana dashboard JSON files for the recurring query and board mistakes.

Usage: lint_dashboard.py [--min-schema N] FILE...

Prints one hint per line: `<file>:<line> - panel <id> "<title>" <refId> - <rule> - <message>`.
The checks are text heuristics: confirm each hint by reading the query. Exit code 1 if there are hints.
"""
import argparse
import json
import re
import sys

AGGREGATES = {"aggregateWindow", "min", "max", "first", "last", "count", "sum", "mean", "median",
              "spread", "stddev", "integral", "distinct", "unique", "window"}
NOT_PUSHED = {"map", "group", "keep", "drop", "rename", "pivot", "reduce", "set", "sort", "fill",
              "duplicate", "union", "join", "toFloat", "toInt", "difference", "derivative"}
STAT_LIKE = {"stat", "gauge", "bargauge", "singlestat", "table"}
DURATION_NS = {"ns": 1, "us": 1e3, "µs": 1e3, "ms": 1e6, "s": 1e9, "m": 60e9, "h": 3600e9, "d": 86400e9,
               "w": 7 * 86400e9, "mo": 30 * 86400e9, "y": 365 * 86400e9}


def duration_ns(text):
    total = 0
    for num, unit in re.findall(r"(\d+)(ns|us|µs|ms|mo|s|m|h|d|w|y)", text):
        total += int(num) * DURATION_NS[unit]
    return total


def panels(items):
    for p in items:
        yield p
        yield from panels(p.get("panels", []))


def strip_comments(flux):
    return re.sub(r"//[^\n]*", "", flux)


def chains(flux):
    """Split a Flux script into pipe chains: lists of (function name, step text)."""
    out = []
    for stmt in re.split(r"\n(?=[^\s|])", strip_comments(flux)):
        chain = []
        for step in stmt.split("|>")[1:]:
            m = re.match(r"\s*([\w.]+)\s*\(", step)
            if m:
                chain.append((m.group(1), step))
        if re.search(r"\bfrom\s*\(", stmt.split("|>")[0]):
            chain.insert(0, ("from", stmt.split("|>")[0]))
        out.append(chain)
    return out


def flux_hints(q, panel):
    hints = []
    code = strip_comments(q)
    for chain in chains(q):
        names = [n for n, _ in chain]
        # 1. non-pushed-down step between range() and the first aggregation
        if "range" in names:
            rest = chain[names.index("range") + 1:]
            for i, (name, text) in enumerate(rest):
                if name in AGGREGATES:
                    before = [n for n, t in rest[:i] if n in NOT_PUSHED
                              or (n == "filter" and re.search(r"\b(strings|regexp)\.", t))]
                    if before:
                        hints.append(("pushdown", f"{', '.join(dict.fromkeys(before))} before {name}() reads every raw "
                                      "point; aggregate directly after range |> filter, use regex tag filters"))
                    break
        # 2. lost _field: renamed after group() without regrouping by it
        for i, (name, text) in enumerate(chain):
            renames = (name == "set" and re.search(r'key:\s*"_field"', text)) or \
                      (name == "map" and re.search(r"\b_field\s*:", text))
            if not renames:
                continue
            grouped_before = any(n == "group" and "_field" not in t for n, t in chain[:i])
            later = chain[i + 1:]
            regrouped = any(n == "group" and "_field" in t for n, t in later)
            aggregated = any(n in AGGREGATES for n, _ in later)
            if grouped_before and aggregated and not regrouped:
                hints.append(("lost-field", "_field is set after group() but is no group key when the aggregate runs; "
                              "legend will read Value. Add group(columns: [\"_field\"]) after the rename"))
        # 3. second aggregateWindow on windowed data
        windows = [t for n, t in chain if n == "aggregateWindow"]
        if len(windows) > 1 and not re.search(r'timeSrc:\s*"_start"', windows[0]):
            hints.append(("double-window", "second aggregateWindow() on data windowed with timeSrc _stop shifts every "
                          "value one window; give the first one timeSrc: \"_start\""))
    if re.search(r"\bspread\s*\(", code):
        hints.append(("spread", "spread() as increase misses the first step and is empty without a change in range "
                      "for change-only counters; use newest-at-end minus newest-before-start"))
    for every in re.findall(r"aggregateWindow\s*\(\s*every:\s*(\d[\w]*)", code):
        if duration_ns(every) < 3600e9 and not panel.get("timeFrom"):
            hints.append(("fixed-window", f"fixed window every: {every} on a panel without timeFrom; long ranges give "
                          "too many points. Use v.windowPeriod with a floor"))
    if re.search(r"\bcount\s*\(", code) and panel.get("type") in STAT_LIKE and "array.from" not in code \
            and panel.get("fieldConfig", {}).get("defaults", {}).get("noValue") is None:
        hints.append(("zero-count", "count() of no rows is no row: shows no data instead of 0; union a zero row or "
                      "set noValue"))
    if re.search(r"[-+*/]\s*if\b", code):
        hints.append(("if-parens", "if/then/else inside arithmetic or concatenation needs parentheses"))
    if re.search(r"\bjoin\s*\(|\bjoin\.\w+\s*\(", code):
        hints.append(("join", "join() fails on an empty side; test with a range that has no data on one side"))
    if panel.get("type") in STAT_LIKE and re.search(r"range\(\s*start:\s*v\.timeRangeStart", code) \
            and re.search(r"\blast\s*\(", code) and "date.sub" not in code:
        hints.append(("change-only?", "stat reads last() inside the dashboard range; if the series is written only "
                      "on change, it is empty when nothing changed. Use a long lookback"))
    return hints


def logql_hints(t, panel):
    expr = t.get("expr", "")
    instant = t.get("instant") or t.get("queryType") == "instant"
    is_metric = re.search(r"_over_time|\brate\s*\(|\bbytes_rate|\bsum\b|\bcount\b", expr)
    if panel.get("type") in STAT_LIKE and instant and not is_metric:
        return [("loki-instant", "log query as instant query in a stat panel fails; use "
                 "sum(count_over_time({...} [$__range]))")]
    return []


def line_of(file_text, value):
    for enc in (json.dumps(value, ensure_ascii=True), json.dumps(value, ensure_ascii=False)):
        pos = file_text.find(enc)
        if pos >= 0:
            return file_text.count("\n", 0, pos) + 1
    return 1


def lint(path, min_schema):
    text = open(path, encoding="utf-8").read()
    dash = json.loads(text)
    out = []
    refresh = dash.get("refresh")
    if refresh and duration_ns(refresh) and duration_ns(refresh) < 60e9:
        m = re.search(r'"refresh":\s*' + re.escape(json.dumps(refresh)), text)
        line = text.count("\n", 0, m.start()) + 1 if m else 1
        out.append((line, "board", "", "refresh", f"refresh {refresh}: should be about 10x the slowest query; "
                    "history boards 5m or off"))
    schema = dash.get("schemaVersion", 0)
    if min_schema and schema < min_schema:
        out.append((1, "board", "", "schema", f"schemaVersion {schema} is older than {min_schema}"))
    for p in panels(dash.get("panels", [])):
        where = f'panel {p.get("id")} "{p.get("title", "")}"'
        for t in p.get("targets", []):
            if t.get("hide"):
                continue
            if isinstance(t.get("query"), str):
                hints, key = flux_hints(t["query"], p), "query"
            elif isinstance(t.get("expr"), str):
                hints, key = logql_hints(t, p), "expr"
            else:
                continue
            for rule, msg in dict.fromkeys(hints):
                out.append((line_of(text, t[key]), where, t.get("refId", ""), rule, msg))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--min-schema", type=int, default=0,
                    help="flag boards below this schemaVersion (default: the newest among FILE...)")
    args = ap.parse_args()
    min_schema = args.min_schema or max(json.load(open(f, encoding="utf-8")).get("schemaVersion", 0)
                                        for f in args.files)
    count = 0
    for f in args.files:
        for line, where, ref, rule, msg in lint(f, min_schema):
            print(f"{f}:{line} - {where} {ref} - {rule} - {msg}".replace("  ", " "))
            count += 1
    print(f"{count} hint(s) in {len(args.files)} file(s)", file=sys.stderr)
    sys.exit(1 if count else 0)


if __name__ == "__main__":
    main()
