"""Markdown tables from one or more scores.json files written by judge.py: mean per fixture and arm."""

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path


def mean(values: list) -> str:
    values = [v for v in values if v is not None]
    return f"{statistics.mean(values):.2f}".rstrip("0").rstrip(".") if values else "–"


def summarize(rows: list[dict]) -> dict:
    """Per arm: follow-up lines per follow-up, test churn, C1, structure, tests, gate pass rate."""
    followups = sorted({name for r in rows for name in r["followups"]})
    return {
        "C1": mean([r["c1"]["score"] for r in rows]),
        **{name: mean([r["followups"][name]["lines"] for r in rows if name in r["followups"]]) for name in followups},
        "test churn": mean([sum(f["test_lines"] for f in r["followups"].values()) for r in rows]),
        "structure": mean([r["structure"] for r in rows]),
        "tests (C6)": mean([r["tests"] for r in rows]),
        "max CC": mean([r["metrics"].get("cc_max") for r in rows]),
        "gates": f"{sum(all(r['gates'].values()) for r in rows)}/{len(rows)}",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scores", nargs="+", type=Path)
    args = parser.parse_args()
    groups = defaultdict(list)
    for path in args.scores:
        for row in json.loads(path.read_text()):
            groups[(row["case"], row["arm"])].append(row)
    for case in sorted({c for c, _ in groups}):
        arms = {arm: summarize(rows) for (c, arm), rows in sorted(groups.items()) if c == case}
        columns = list(next(iter(arms.values())))
        print(f"\n### {case}\n\n| Arm | runs | " + " | ".join(columns) + " |")
        print("| --- " * (len(columns) + 2) + "|")
        for arm, summary in arms.items():
            print(f"| {arm} | {len(groups[(case, arm)])} | " + " | ".join(summary[c] for c in columns) + " |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
