# Code-quality evals

Runs coding agents through multi-step change requests on small fixtures and scores the resulting code
per [`skills/good-code/evals/RUBRIC.md`](../skills/good-code/evals/RUBRIC.md).
`claude plugin eval` covers single prompts; this harness exists because it needs multi-step trajectories
in one workspace, deterministic metrics on the produced code and more than two arms.

```bash
# arms: none, yagni (evals/arms/) or a path to a directory with skills/ and/or system.txt
python3 evals/run.py skills/good-code/evals/extend-* --arms none yagni ~/.cache/good-code-evals/arms/ponytail \
  --runs 2 --references --out ~/.cache/good-code-evals/runs/pilot-1
python3 evals/judge.py ~/.cache/good-code-evals/runs/pilot-1/results.json   # writes scores.json
```

- Agents run headless with `--setting-sources project`: no user skills, no user CLAUDE.md.
- Ponytail arm: `git clone https://github.com/DietrichGebert/ponytail` and copy its `skills/` into an arm directory.
- Requires `claude`, `uvx` (radon, lizard) and `pytest`.
