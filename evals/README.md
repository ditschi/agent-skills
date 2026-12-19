# Code-quality evals

Runs coding agents through multi-step change requests on small fixtures and scores the resulting code
per [`skills/good-code/evals/RUBRIC.md`](../skills/good-code/evals/RUBRIC.md).
`claude plugin eval` covers single prompts; this harness exists because it needs multi-step trajectories
in one workspace, follow-up costs measured on the produced code and more than two arms.

```bash
# 1. once per fixture version: measure the reference solutions and freeze the C1 anchors
python3 evals/run.py skills/good-code/evals/extend-* --arms --references --followup-runs 5 \
  --out ~/.cache/good-code-evals/runs/anchors-1
python3 evals/judge.py --write-anchors ~/.cache/good-code-evals/runs/anchors-1/results.json

# 2. a round; arms are names under evals/arms/ or paths to a directory with skills/ and/or system.txt
python3 evals/run.py skills/good-code/evals/extend-* --arms none ~/.cache/good-code-evals/arms/ponytail \
  --runs 2 --out ~/.cache/good-code-evals/runs/round-2
python3 evals/judge.py ~/.cache/good-code-evals/runs/round-2/results.json   # writes scores.json
python3 evals/report.py ~/.cache/good-code-evals/runs/round-2/scores.json
```

- `--reuse <run dirs>` measures the agent states of earlier runs again (follow-ups, tests) without
  re-running the steps.
- Agents run headless with `--setting-sources project` (no user skills, no user CLAUDE.md) and without
  `GH_TOKEN`/`GITHUB_TOKEN`. Each call's stream-json transcript is kept next to the workspace; skill
  calls are recorded in `results.json`.
- Ponytail arm: `git clone https://github.com/DietrichGebert/ponytail` and copy its `skills/` into an arm directory.
- Requires `claude`, `uvx` (radon, lizard) and `pytest`.
