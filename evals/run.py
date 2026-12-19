"""Run code-quality trajectories: each arm works through a fixture's change requests.

Layout of a case (see skills/good-code/evals/<case>/):
  files/        starting repository
  steps/N.md    change requests, applied in order to the agent's own state
  hidden/N/     tests for step N (all steps <= N must pass), conftest.py reads $WS
  followups/F*.md + hidden/F*/   held-out requests, applied afterwards by a fixed reference arm
  references/<name>/             hand-written final states, run as arms "ref-<name>" (no steps)

An arm is a directory with optional skills/<skill>/SKILL.md and optional system.txt.
--reuse takes the agent states from earlier runs and only repeats the measurements (follow-ups, tests).
"""

import argparse
import ast
import json
import os
import shutil
import statistics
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
SECRET_ENV = ("GH_TOKEN", "GITHUB_TOKEN")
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
    followup_runs: int
    reuse: list[Path]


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


def agent_env() -> dict:
    """The agent's environment without credentials it has no use for."""
    return {k: v for k, v in os.environ.items() if k not in SECRET_ENV}


def parse_transcript(lines: list[str]) -> dict:
    """Final result, model and skill calls from a stream-json transcript."""
    model, skills, result = None, [], {}
    for line in lines:
        event = _json(line, {})
        if event.get("type") == "system" and event.get("subtype") == "init":
            model = event.get("model")
        elif event.get("type") == "assistant":
            skills += [c["input"].get("skill") for c in event["message"]["content"]
                       if c.get("type") == "tool_use" and c.get("name") == "Skill"]
        elif event.get("type") == "result":
            result = event
    return {"model": model, "skills_used": skills, "result": result}


def ask_agent(ws: Path, prompt: str, arm_dir: Path | None, model: str, timeout: int) -> dict:
    cmd = [
        "claude", "-p", prompt, "--model", model, "--output-format", "stream-json", "--verbose",
        "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence",
        "--permission-mode", "acceptEdits", "--allowedTools", *ALLOWED_TOOLS,
    ]
    if arm_dir and (arm_dir / "system.txt").is_file():
        cmd += ["--append-system-prompt", (arm_dir / "system.txt").read_text()]
    started = time.time()
    try:
        proc = sh(cmd, ws, env=agent_env(), timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"error": "timeout", "seconds": timeout}
    (ws.parent / f"transcript-{ws.name}-{int(started)}.jsonl").write_text(proc.stdout)
    parsed = parse_transcript(proc.stdout.splitlines())
    result = parsed["result"]
    if not result:
        return {"error": proc.stderr[-2000:] or proc.stdout[-2000:]}
    return {
        "final_message": result.get("result", ""),
        "model": parsed["model"],
        "skills_used": parsed["skills_used"],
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


def is_test_file(path: Path) -> bool:
    return path.name.startswith("test_") or path.name == "conftest.py" or "tests" in path.parts


def code_metrics(ws: Path) -> dict:
    sources = [str(rel) for rel in (p.relative_to(ws) for p in ws.rglob("*.py"))
               if not is_test_file(rel) and ".claude" not in rel.parts]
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


def diff_size(ws: Path, since: str) -> dict:
    """Changed lines (added + deleted) in production code and, separately, in test code."""
    numstat = sh(GIT + ["diff", "--numstat", since], ws).stdout.splitlines()
    rows = [r.split("\t") for r in numstat if r and not r.startswith("-")]
    size = {"lines": 0, "test_lines": 0, "files": 0}
    for added, deleted, name in rows:
        key = "test_lines" if is_test_file(Path(name)) else "lines"
        size[key] += int(added) + int(deleted)
        size["files"] += key == "lines"
    return size


def step_names(case: Path) -> list[str]:
    return [p.stem for p in sorted((case / "steps").glob("*.md"))]


def followup_attempt(cell: Cell, state: Path, followup: Path, attempt: int, settings: Settings) -> dict:
    """One follow-up by the reference agent; its tests include all earlier steps (regressions count)."""
    ws = cell.out / f"followup-{followup.stem}-a{attempt}"
    shutil.copytree(state, ws, ignore=shutil.ignore_patterns(".claude"))
    snapshot(ws, "before follow-up")
    agent = ask_agent(ws, followup.read_text(), None, settings.reference_model, settings.timeout)
    snapshot(ws, "after follow-up")
    return {**diff_size(ws, "HEAD~1"), "tests": hidden_tests(ws, cell.case, [*step_names(cell.case), followup.stem]),
            "agent": agent}


def run_followups(cell: Cell, state: Path, settings: Settings) -> dict:
    """Median over attempts; a failed attempt counts as infinitely expensive, so most attempts must pass."""
    results = {}
    for followup in sorted((cell.case / "followups").glob("F*.md")):
        attempts = [followup_attempt(cell, state, followup, a, settings) for a in range(1, settings.followup_runs + 1)]
        cost = statistics.median_high([a["lines"] if a["tests"]["passed"] else float("inf") for a in attempts])
        passed = cost != float("inf")
        results[followup.stem] = {
            "passed": passed,
            "lines": cost if passed else None,
            "test_lines": statistics.median_high(a["test_lines"] for a in attempts),
            "attempts": attempts,
        }
    return results


def reused_cell_dir(cell: Cell, settings: Settings) -> Path:
    for run_dir in settings.reuse:
        found = run_dir / cell.case.name / cell.arm / f"r{cell.run}"
        if (found / "result.json").is_file():
            return found
    raise FileNotFoundError(f"no earlier run of {cell.case.name}/{cell.arm}/r{cell.run} in {settings.reuse}")


def run_cell(cell: Cell, settings: Settings) -> dict:
    ws = cell.out / "ws"
    record = {"case": cell.case.name, "arm": cell.arm, "run": cell.run, "steps": []}
    if settings.reuse and cell.arm_dir is not None:
        earlier = reused_cell_dir(cell, settings)
        shutil.copytree(earlier / "ws", ws, symlinks=True)
        old = json.loads((earlier / "result.json").read_text())
        record.update(steps=old["steps"], base_asserts=old["base_asserts"], reused_from=str(earlier))
    elif cell.arm_dir is None:  # reference state: no steps, only follow-ups and metrics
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
                "diff": diff_size(ws, "HEAD~1" if i == 1 else f"step-{i - 1}"),
                "hidden": hidden_tests(ws, cell.case, [str(k) for k in range(1, i + 1)]),
                "asserts": assert_count(ws / "tests", base_tests),
                "metrics": code_metrics(ws),
            })
    record["final_hidden"] = hidden_tests(ws, cell.case, step_names(cell.case))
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
    parser.add_argument("--followup-runs", type=int, default=3, help="attempts per follow-up; the median counts")
    parser.add_argument("--reuse", nargs="+", type=Path, default=[],
                        help="earlier run directories whose agent states are measured again instead of re-running steps")
    parser.add_argument("-j", "--jobs", type=int, default=4)
    parser.add_argument("--out", type=Path, default=ROOT / "results" / time.strftime("%Y%m%d-%H%M%S"))
    args = parser.parse_args()
    args.cases = [c.resolve() for c in args.cases]
    settings = Settings(args.model, args.reference_model, args.timeout, args.followup_runs,
                        [d.expanduser().resolve() for d in args.reuse])
    cells = build_cells(args, args.out)
    with ThreadPoolExecutor(args.jobs) as pool:
        futures = [pool.submit(run_cell, c, settings) for c in cells]
    records = []
    for cell, future in zip(cells, futures):
        try:
            records.append(future.result())
        except Exception as error:  # one broken cell must not lose the others
            print(f"{cell.case.name}/{cell.arm}/r{cell.run}: {error!r}", file=sys.stderr)
    meta = {"model": args.model, "reference_model": args.reference_model, "followup_runs": args.followup_runs,
            "claude_version": sh(["claude", "--version"], ROOT).stdout.strip()}
    (args.out / "run.json").write_text(json.dumps(meta, indent=2))
    (args.out / "results.json").write_text(json.dumps(records, indent=2))
    print(args.out / "results.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
