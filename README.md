# agent-skills

Personal, cross-project skills for [Claude Code](https://claude.com/claude-code).

| Skill | What it does |
| --- | --- |
| [`kiss`](skills/kiss/SKILL.md) | Applies KISS to plans and code: recommends the option with the lowest total cost of ownership, with the simplest option shown as a reference. Works together with a `grilling` skill. |
| [`plan-readiness`](skills/plan-readiness/SKILL.md) | Makes a scenario-based plan ready for an unattended run (readiness probe), decides by reversibility during the run, and walks the human through the logged decisions once the run is done (decision review). Works together with `grilling` and `kiss`. |
| [`grafana-influx-dashboards`](skills/grafana-influx-dashboards/SKILL.md) | Builds and reviews Grafana dashboards provisioned from git (Flux on InfluxDB 2, Loki, Prometheus): rules for change-only Home Assistant series, Flux pushdown, legends and refresh, plus a static linter and a read-only live check that runs every panel over many ranges without overloading the backend. Complements Grafana's official `grafana/skills@dashboarding` for JSON-model questions. |

## Install

Clone the repo once, then symlink each skill you want into `~/.claude/skills/`:

```bash
git clone https://github.com/ditschi/agent-skills.git ~/agent-skills
ln -s ~/agent-skills/skills/kiss ~/.claude/skills/kiss
ln -s ~/agent-skills/skills/plan-readiness ~/.claude/skills/plan-readiness
ln -s ~/agent-skills/skills/grafana-influx-dashboards ~/.claude/skills/grafana-influx-dashboards
```

Update with `git -C ~/agent-skills pull`. The symlinks pick up changes automatically.

## Credits

Ideas borrowed (not copied) from these MIT-licensed skills:

- [DecisionNerd/dev-skills `kiss`](https://github.com/DecisionNerd/dev-skills/blob/main/skills/kiss/SKILL.md): verdicts per component (earned / accidental / wrong-shaped), benefits and risks of simplifying vs. keeping
- [oh-my-claudecode `minimal-code-discipline`](https://github.com/Yeachan-Heo/oh-my-claudecode/blob/main/skills/minimal-code-discipline/SKILL.md): existence first, dependency ladder, shortest diff, non-negotiables
- [Robot-Inventor/agent-skills `simple-engineering`](https://github.com/Robot-Inventor/agent-skills/blob/main/skills/simple-engineering/SKILL.md): soft budgets set before implementation

Ideas from books and talks: Kent Beck's *Tidy First?* (make the change easy first, structural changes in their own commit); ArjanCodes' critique of minimal-diff skills (diff size is not code quality).

Ideas borrowed (not copied) from this Apache-2.0-licensed skill:

- [grafana/skills `dashboarding`](https://github.com/grafana/skills/blob/main/skills/grafana-core/dashboarding/SKILL.md): verify what Grafana loaded after a deploy, refresh as load, annotations and drilldown links, current `schemaVersion`

## License

[MIT](LICENSE)
