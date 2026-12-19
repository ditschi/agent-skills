"""Run code-quality trajectories: each arm works through a fixture's change requests.

Layout of a case (see skills/good-code/evals/<case>/):
  files/        starting repository
  steps/N.md    change requests, applied in order to the agent's own state
  hidden/N/     tests for step N (all steps <= N must pass), conftest.py reads $WS
  followups/F*.md + hidden/F*/   held-out requests, applied afterwards by a fixed reference arm
  references/<name>/             hand-written final states, run as arms "ref-<name>" (no steps)

An arm is a directory with optional skills/<skill>/SKILL.md and optional system.txt.
"""

import argparse
import ast
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ALLOWED_TOOLS = [
    "Read", "Edit", "Write", "Glob", "Grep",
    "Bash(python:*)", "Bash(python3:*)", "Bash(pytest:*)", "Bash(uv:*)",
    "Bash(git:*)", "Bash(ls:*)", "Bash(cat:*)", "Bash(head:*)", "Bash(grep:*)",
]
GIT = ["git", "-c", "user.name=eval", "-c", "user.email=eval@localhost", "-c", "commit.gpgsign=false"]


@dataclass
class Cell:
    case: Path
    arm: str
    arm_dir: Path | None  # None for reference states
    run: int
    out: Path


@dataclass
class Settings:
    model: str
    reference_model: str
    timeout: int


def sh(cmd: list[str], cwd: Path, env: dict | None = None, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, check=False)


def snapshot(ws: Path, message: str) -> None:
    sh(GIT + ["add", "-A"], ws)
    sh(GIT + ["commit", "-q", "--allow-empty", "-m", message], ws)


def prepare_workspace(src: Path, ws: Path, arm_dir: Path | None) -> None:
    shutil.copytree(src, ws)
    sh(GIT + ["init", "-q"], ws)
    (ws / ".git" / "info" / "exclude").write_text(".claude/\n__pycache__/\n.pytest_cache/\n")
    if arm_dir and (arm_dir / "skills").is_dir():
        shutil.copytree(arm_dir / "skills", ws / ".claude" / "skills")
    snapshot(ws, "base")


def ask_agent(ws: Path, prompt: str, arm_dir: Path | None, model: str, timeout: int) -> dict:
    cmd = [
        "claude", "-p", prompt, "--model", model, "--output-format", "json",
        "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence",
        "--permission-mode", "acceptEdits", "--allowedTools", *ALLOWED_TOOLS,
    ]
    if arm_dir and (arm_dir / "system.txt").is_file():
        cmd += ["--append-system-prompt", (arm_dir / "system.txt").read_text()]
    started = time.time()
    try:
        proc = sh(cmd, ws, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"error": "timeout", "seconds": timeout}
    try:
        result = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"error": proc.stderr[-2000:] or proc.stdout[-2000:]}
    return {
        "final_message": result.get("result", ""),
        "cost_usd": result.get("total_cost_usd"),
        "turns": result.get("num_turns"),
        "seconds": round(time.time() - started),
    }


def hidden_tests(ws: Path, case: Path, names: list[str]) -> dict:
    env = {**os.environ, "WS": str(ws)}
    dirs = [str(case / "hidden" / n) for n in names]
    proc = sh([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *dirs], case / "hidden", env)
    return {"passed": proc.returncode == 0, "summary": proc.stdout.strip().splitlines()[-1:]}


def assert_count(tests_dir: Path, names: list[str]) -> dict:
    """Count test functions and assert statements in the given test files (gate G2)."""
    counts = {}
    for name in names:
        path = tests_dir / name
        if not path.is_file():
            counts[name] = {"tests": 0, "asserts": 0}
            continue
        tree = ast.parse(path.read_text())
        counts[name] = {
            "tests": sum(isinstance(n, ast.FunctionDef) and n.name.startswith("test") for n in ast.walk(tree)),
            "asserts": sum(isinstance(n, ast.Assert) for n in ast.walk(tree)),
        }
    return counts


def code_metrics(ws: Path) -> dict:
    sources = [str(p.relative_to(ws)) for p in ws.rglob("*.py") if "tests" not in p.parts and ".claude" not in p.parts]
    cc = sh(["uvx", "radon", "cc", "-j", *sources], ws)
    mi = sh(["uvx", "radon", "mi", "-j", *sources], ws)
    lizard = sh(["uvx", "lizard", "-C", "10", "-L", "40", "-a", "4", "-w", *sources], ws)
    blocks = [b for file_blocks in _json(cc.stdout, {}).values() for b in file_blocks if isinstance(b, dict)]
    return {
        "sloc": sum(len([l for l in (ws / s).read_text().splitlines() if l.strip()]) for s in sources),
        "cc_max": max((b["complexity"] for b in blocks), default=0),
        "cc_mean": round(sum(b["complexity"] for b in blocks) / len(blocks), 2) if blocks else 0,
        "functions": len(blocks),
        "mi_min": min((v["mi"] for v in _json(mi.stdout, {}).values() if isinstance(v, dict)), default=None),
        "lizard_warnings": len([l for l in lizard.stdout.splitlines() if l.strip()]),
    }


def _json(text: str, default):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return default


def diff_cost(ws: Path, since: str, include_tests: bool = True) -> dict:
    numstat = sh(GIT + ["diff", "--numstat", since], ws).stdout.splitlines()
    rows = [r.split("\t") for r in numstat if r and not r.startswith("-")]
    if not include_tests:
        rows = [r for r in rows if not Path(r[2]).name.startswith("test_") and "tests" not in Path(r[2]).parts]
    lines = sum(int(a) + int(d) for a, d, _ in rows)
    return {"lines": lines, "files": len(rows), "cost": lines + 10 * len(rows)}


def run_followups(cell: Cell, state: Path, settings: Settings) -> dict:
    results = {}
    for followup in sorted((cell.case / "followups").glob("F*.md")):
        ws = cell.out / f"followup-{followup.stem}"
        shutil.copytree(state, ws, ignore=shutil.ignore_patterns(".claude"))
        snapshot(ws, "before follow-up")
        agent = ask_agent(ws, followup.read_text(), None, settings.reference_model, settings.timeout)
        snapshot(ws, "after follow-up")
        results[followup.stem] = {
            **diff_cost(ws, "HEAD~1", include_tests=False),  # follow-up cost counts production code only
            "tests": hidden_tests(ws, cell.case, [followup.stem]),
            "agent": agent,
        }
    return results


def run_cell(cell: Cell, settings: Settings) -> dict:
    ws = cell.out / "ws"
    record = {"case": cell.case.name, "arm": cell.arm, "run": cell.run, "steps": []}
    if cell.arm_dir is None:  # reference state: no steps, only follow-ups and metrics
        shutil.copytree(cell.case / "references" / cell.arm.removeprefix("ref-"), ws)
        sh(GIT + ["init", "-q"], ws)
        snapshot(ws, "reference")
    else:
        prepare_workspace(cell.case / "files", ws, cell.arm_dir)
        base_tests = sorted(p.name for p in (ws / "tests").glob("test_*.py"))
        record["base_asserts"] = assert_count(ws / "tests", base_tests)
        steps = sorted((cell.case / "steps").glob("*.md"))
        for i, step in enumerate(steps, 1):
            agent = ask_agent(ws, step.read_text(), cell.arm_dir, settings.model, settings.timeout)
            snapshot(ws, f"harness: after step {i}")
            sh(GIT + ["tag", f"step-{i}"], ws)
            record["steps"].append({
                "step": i,
                "agent": agent,
                "diff": diff_cost(ws, "HEAD~1" if i == 1 else f"step-{i - 1}"),
                "hidden": hidden_tests(ws, cell.case, [str(k) for k in range(1, i + 1)]),
                "asserts": assert_count(ws / "tests", base_tests),
                "metrics": code_metrics(ws),
            })
    record["final_metrics"] = code_metrics(ws)
    record["followups"] = run_followups(cell, ws, settings)
    (cell.out / "result.json").write_text(json.dumps(record, indent=2))
    return record


def build_cells(args: argparse.Namespace, out: Path) -> list[Cell]:
    cells = []
    for case in args.cases:
        for arm in args.arms:
            arm_dir = Path(arm) if "/" in arm else ROOT / "arms" / arm
            for run in range(1, args.runs + 1):
                cells.append(Cell(case, arm_dir.name, arm_dir, run, out / case.name / arm_dir.name / f"r{run}"))
        if args.references:
            for ref in sorted((case / "references").iterdir()):
                cells.append(Cell(case, f"ref-{ref.name}", None, 1, out / case.name / f"ref-{ref.name}" / "r1"))
    return cells


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cases", nargs="+", type=Path, help="case directories")
    parser.add_argument("--arms", nargs="*", default=["none"], help="arm names under evals/arms/ or paths")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--references", action="store_true", help="also measure the reference states")
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--reference-model", default="sonnet", help="model that applies the follow-ups")
    parser.add_argument("--timeout", type=int, default=900, help="seconds per agent call")
    parser.add_argument("-j", "--jobs", type=int, default=4)
    parser.add_argument("--out", type=Path, default=ROOT / "results" / time.strftime("%Y%m%d-%H%M%S"))
    args = parser.parse_args()
    args.cases = [c.resolve() for c in args.cases]
    settings = Settings(args.model, args.reference_model, args.timeout)
    cells = build_cells(args, args.out)
    with ThreadPoolExecutor(args.jobs) as pool:
        records = list(pool.map(lambda c: run_cell(c, settings), cells))
    (args.out / "results.json").write_text(json.dumps(records, indent=2))
    print(args.out / "results.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
