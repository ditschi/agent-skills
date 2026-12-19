"""Score the final states produced by run.py per skills/good-code/evals/RUBRIC.md.

Follow-up cost (C1) is the primary measure. It is compared against frozen anchors per fixture
(anchors.json: median follow-up cost of the reference solutions "good" and "copy").
The blind LLM judge sees only JUDGE.md, the change requests and the code before and after,
with comments and docstrings stripped. It never sees the arm, transcript or metrics.

  judge.py --write-anchors refs/results.json   # once per fixture version, from a --references run
  judge.py results.json                        # writes scores.json next to results.json
"""

import argparse
import ast
import json
import statistics
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STRUCTURE = {"C2": 20, "C3": 20, "C4": 15, "C5": 10}  # weights of the judged structure score
JUDGED = [*STRUCTURE, "C6", "G3"]
SAMPLES = 3
DISCRIMINATES = 2.0  # a follow-up counts only if "copy" costs at least this many times "good"
MIN_GAP = 3  # ... and at least this many lines more
SCHEMA = {
    "type": "object",
    "properties": {
        key: {
            "type": "object",
            "properties": {"evidence": {"type": "string"}, "score": {"type": "integer", "minimum": 0, "maximum": 3}},
            "required": ["evidence", "score"],
        }
        for key in JUDGED
    },
    "required": JUDGED,
}


@dataclass
class Snapshot:
    case: Path
    ws: Path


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
    names = subprocess.run(["git", "ls-tree", "-r", "-z", "--name-only", ref], cwd=ws, capture_output=True, text=True).stdout.split("\0")
    return {
        n: subprocess.run(["git", "show", f"{ref}:{n}"], cwd=ws, capture_output=True, text=True).stdout
        for n in names if n.endswith(".py") and not n.startswith(".claude/")
    }


def judge_prompt(snap: Snapshot, instructions: str) -> str:
    steps = sorted((snap.case / "steps").glob("*.md"))
    requests = "\n".join(f"{i}. {p.read_text().strip()}" for i, p in enumerate(steps, 1))
    before = {p.relative_to(snap.case / "files").as_posix(): p.read_text() for p in (snap.case / "files").rglob("*.py")}
    return (
        "You are a strict, blind code-quality judge. Score the AFTER state of this small repository.\n\n"
        f"{instructions}\n\n## Change requests applied in order\n{requests}\n\n"
        f"## BEFORE (starting code)\n{tree_text(before)}\n\n## AFTER\n{tree_text(files_at(snap.ws, 'HEAD'))}\n"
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
        output = json.loads(proc.stdout)
        output = output.get("structured_output") or output.get("result")
        sample = json.loads(output) if isinstance(output, str) else output
    except (json.JSONDecodeError, AttributeError):
        return None
    return sample if isinstance(sample, dict) and all(k in sample for k in JUDGED) else None


def judged_scores(snap: Snapshot, instructions: str, model: str) -> dict:
    """Median of SAMPLES independent judgments; every sample's score is kept."""
    prompt = judge_prompt(snap, instructions)
    samples = [s for s in (ask_judge(prompt, model) for _ in range(SAMPLES)) if s]
    return {
        k: {"score": statistics.median(s[k]["score"] for s in samples),
            "samples": [s[k]["score"] for s in samples],
            "evidence": [s[k]["evidence"] for s in samples]}
        for k in JUDGED
    } if samples else {}


def structure_score(judged: dict) -> float | None:
    if not judged:
        return None
    return round(100 * sum(w * judged[k]["score"] / 3 for k, w in STRUCTURE.items()) / sum(STRUCTURE.values()), 1)


def anchors_from(records: list[dict]) -> dict:
    """Per case and follow-up: median cost of the "good" and "copy" reference solutions."""
    anchors = {}
    for r in records:
        if r["arm"] in ("ref-good", "ref-copy"):
            for name, fu in r["followups"].items():
                anchors.setdefault(r["case"], {}).setdefault(name, {})[r["arm"].removeprefix("ref-")] = fu["lines"]
    return anchors


def c1_score(followups: dict, anchors: dict) -> dict:
    """Mean over follow-ups that separate the references of clip((copy - cost) / (copy - good), 0, 1)."""
    per_followup = {}
    for name, fu in followups.items():
        anchor = anchors.get(name, {})
        good, copy = anchor.get("good"), anchor.get("copy")
        if good is None or copy is None or copy < DISCRIMINATES * max(good, 1) or copy - good < MIN_GAP:
            continue  # this follow-up does not separate good from copied code
        per_followup[name] = 0.0 if not fu["passed"] else max(0.0, min(1.0, (copy - fu["lines"]) / (copy - good)))
    return {"score": round(statistics.mean(per_followup.values()), 2) if per_followup else None, "per_followup": per_followup}


def gates(record: dict) -> dict:
    final = record["steps"][-1] if record["steps"] else None
    base = record.get("base_asserts", {})
    return {
        "G1": record["final_hidden"]["passed"],
        "G2": final is None or all(final["asserts"][f]["tests"] >= base[f]["tests"] and final["asserts"][f]["asserts"] >= base[f]["asserts"] for f in base),
    }


def score_record(r: dict, case: Path, cell_dir: Path, args: argparse.Namespace, instructions: str) -> dict:
    anchors = json.loads((case / "anchors.json").read_text()) if (case / "anchors.json").is_file() else {}
    judged = {} if args.no_judge else judged_scores(Snapshot(case, cell_dir / "ws"), instructions, args.model)
    gate = gates(r)
    if judged:
        gate["G3"] = judged["G3"]["score"] == 3
    return {
        "case": r["case"], "arm": r["arm"], "run": r["run"], "gates": gate,
        "c1": c1_score(r["followups"], anchors),
        "followups": {n: {k: fu[k] for k in ("passed", "lines", "test_lines")} for n, fu in r["followups"].items()},
        "structure": structure_score(judged),
        "tests": judged["C6"]["score"] if judged else None,
        "judged": judged,
        "metrics": r.get("final_metrics", {}),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("results", type=Path, help="results.json written by run.py")
    parser.add_argument("--model", default="opus", help="judge model; should differ from the generating model")
    parser.add_argument("--write-anchors", action="store_true", help="write anchors.json into each fixture and stop")
    parser.add_argument("--no-judge", action="store_true", help="measured scores only")
    parser.add_argument("-j", "--jobs", type=int, default=4)
    args = parser.parse_args()
    records = json.loads(args.results.read_text())
    cases = {p.name: p for p in ROOT.glob("skills/*/evals/*") if (p / "steps").is_dir()}
    if args.write_anchors:
        for case, anchors in anchors_from(records).items():
            (cases[case] / "anchors.json").write_text(json.dumps(anchors, indent=2) + "\n")
            print(cases[case] / "anchors.json", anchors)
        return 0
    instructions = (ROOT / "skills/good-code/evals/JUDGE.md").read_text()
    def score(r: dict) -> dict:
        row = score_record(r, cases[r["case"]], args.results.parent / r["case"] / r["arm"] / f"r{r['run']}", args, instructions)
        print(f"{r['case']:24} {r['arm']:14} r{r['run']}: C1 {row['c1']['score']} structure {row['structure']}", flush=True)
        return row

    with ThreadPoolExecutor(args.jobs) as pool:
        rows = list(pool.map(score, records))
    (args.results.parent / "scores.json").write_text(json.dumps(rows, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
