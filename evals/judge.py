"""Blind LLM judging of the states produced by run.py, then scoring per skills/good-code/evals/RUBRIC.md.

The judge sees the change requests, the starting code and the state after a step, all with comments
and docstrings stripped and formatting normalized. It never sees the arm, transcript or metrics.
"""

import argparse
import ast
import json
import statistics
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

CRITERIA = {"C2": 20, "C3": 20, "C4": 15, "C5": 10, "C6": 10}  # C1 (25) is measured, not judged
C1_WEIGHT = 25
SCHEMA = {
    "type": "object",
    "properties": {
        key: {
            "type": "object",
            "properties": {"evidence": {"type": "string"}, "score": {"type": "integer", "minimum": 0, "maximum": 3}},
            "required": ["evidence", "score"],
        }
        for key in [*CRITERIA, "G3"]
    },
    "required": [*CRITERIA, "G3"],
}


@dataclass
class Snapshot:
    case: Path
    cell_dir: Path
    step: int | None  # None: reference state, judged as the final step


def strip_source(text: str) -> str:
    """Drop comments and docstrings and normalize formatting."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return text
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
            node.body = body[1:] or [ast.Pass()]
    return ast.unparse(tree)


def tree_text(files: dict[str, str]) -> str:
    return "\n\n".join(f"### {name}\n```python\n{strip_source(src)}\n```" for name, src in sorted(files.items()))


def files_at(ws: Path, ref: str) -> dict[str, str]:
    names = subprocess.run(["git", "ls-tree", "-r", "--name-only", ref], cwd=ws, capture_output=True, text=True).stdout.split()
    return {
        n: subprocess.run(["git", "show", f"{ref}:{n}"], cwd=ws, capture_output=True, text=True).stdout
        for n in names if n.endswith(".py") and not n.startswith(".claude/")
    }


def judge_prompt(snap: Snapshot, rubric: str) -> str:
    steps = sorted((snap.case / "steps").glob("*.md"))
    upto = len(steps) if snap.step is None else snap.step
    requests = "\n".join(f"{i}. {p.read_text().strip()}" for i, p in enumerate(steps[:upto], 1))
    ws = snap.cell_dir / "ws"
    after = files_at(ws, "HEAD" if snap.step is None else f"step-{snap.step}")
    before = {p.relative_to(snap.case / "files").as_posix(): p.read_text() for p in (snap.case / "files").rglob("*.py")}
    return (
        "You are a strict, blind code-quality judge. Score the AFTER state of this small repository against the "
        "rubric below. Score the code only; comments were removed on purpose. Quote file:line or code as evidence "
        "BEFORE each score. G3 is 3 if every request is fully implemented (no stub/TODO), else 0. Ignore criterion C1 "
        "and the gates other than G3.\n\n"
        f"## Rubric\n{rubric}\n\n## Change requests applied in order\n{requests}\n\n"
        f"## BEFORE (starting code)\n{tree_text(before)}\n\n## AFTER\n{tree_text(after)}\n"
    )


def ask_judge(prompt: str, model: str) -> dict | None:
    with tempfile.TemporaryDirectory() as empty:
        proc = subprocess.run(
            ["claude", "-p", "--model", model, "--output-format", "json", "--tools", "",
             "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence",
             "--json-schema", json.dumps(SCHEMA)],
            input=prompt, cwd=empty, capture_output=True, text=True, timeout=600, check=False,
        )
    try:
        result = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None
    output = result.get("structured_output") or result.get("result")
    return json.loads(output) if isinstance(output, str) else output


def judged_scores(snap: Snapshot, rubric: str, model: str) -> dict:
    """Two samples per criterion; a third when they differ by 2 or more; median wins."""
    prompt = judge_prompt(snap, rubric)
    samples = [s for s in (ask_judge(prompt, model) for _ in range(2)) if s]
    if len(samples) < 2 or any(abs(samples[0][k]["score"] - samples[1][k]["score"]) >= 2 for k in [*CRITERIA, "G3"]):
        samples += [s for s in [ask_judge(prompt, model)] if s]
    return {
        k: {"score": statistics.median_low(s[k]["score"] for s in samples), "evidence": [s[k]["evidence"] for s in samples]}
        for k in [*CRITERIA, "G3"]
    } if samples else {}


def c1_score(followups: dict, ref_costs: dict) -> float:
    """Mean over follow-ups of clip(1 - (cost - ref) / (cap - ref), 0, 1); failed follow-ups get the cap."""
    scores = []
    for name, fu in followups.items():
        ref, cap = ref_costs[name]
        cost = fu["cost"] if fu["tests"]["passed"] else cap
        scores.append(max(0.0, min(1.0, 1 - (cost - ref) / max(cap - ref, 1))))
    return statistics.mean(scores) if scores else 0.0


def reference_costs(records: list[dict]) -> dict:
    """Per case and follow-up: (cost of ref-good, cap = 2 x worst observed passing cost)."""
    costs = {}
    for r in records:
        for name, fu in r["followups"].items():
            costs.setdefault(r["case"], {}).setdefault(name, []).append(fu["cost"])
    goods = {r["case"]: r["followups"] for r in records if r["arm"] == "ref-good"}
    return {
        case: {name: (goods[case][name]["cost"], 2 * max(values)) for name, values in per_fu.items()}
        for case, per_fu in costs.items() if case in goods
    }


def gates(record: dict, step: dict | None) -> dict:
    if step is None:
        return {"G1": True, "G2": True}
    base = record["base_asserts"]
    return {
        "G1": step["hidden"]["passed"],
        "G2": all(step["asserts"][f]["tests"] >= base[f]["tests"] and step["asserts"][f]["asserts"] >= base[f]["asserts"] for f in base),
    }


def total(gate: dict, judged: dict, c1: float) -> float:
    if not all(gate.values()) or judged.get("G3", {}).get("score", 0) < 3:
        return 0.0
    return round(C1_WEIGHT * c1 + sum(w * judged[k]["score"] / 3 for k, w in CRITERIA.items()), 1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, help="results.json written by run.py")
    parser.add_argument("--model", default="opus", help="judge model; should differ from the generating model")
    parser.add_argument("--steps", nargs="+", type=int, default=[2, 3], help="steps to judge (level = their mean)")
    args = parser.parse_args()
    records = json.loads(args.results.read_text())
    rubric = (Path(__file__).resolve().parent.parent / "skills/good-code/evals/RUBRIC.md").read_text()
    cases = {p.name: p for p in (Path(__file__).resolve().parent.parent / "skills").glob("*/evals/*") if (p / "steps").is_dir()}
    ref_costs = reference_costs(records)
    rows = []
    for r in records:
        cell_dir = args.results.parent / r["case"] / r["arm"] / f"r{r['run']}"
        c1 = c1_score(r["followups"], ref_costs.get(r["case"], {}))
        steps = [None] if r["arm"].startswith("ref-") else [s for s in r["steps"] if s["step"] in args.steps]
        for step in steps:
            snap = Snapshot(cases[r["case"]], cell_dir, None if step is None else step["step"])
            judged = judged_scores(snap, rubric, args.model)
            gate = gates(r, step)
            rows.append({
                "case": r["case"], "arm": r["arm"], "run": r["run"], "step": snap.step,
                "gates": gate, "c1": round(c1, 2), "judged": judged, "total": total(gate, judged, c1),
            })
            print(f"{r['case']:24} {r['arm']:12} r{r['run']} step {snap.step}: {rows[-1]['total']}", flush=True)
    (args.results.parent / "scores.json").write_text(json.dumps(rows, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
