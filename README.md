# agent-skills

Personal, cross-project skills for [Claude Code](https://claude.com/claude-code).

| Skill | What it does |
| --- | --- |
| [`kiss`](skills/kiss/SKILL.md) | Applies KISS to plans and code: recommends the option with the lowest total cost of ownership, with the simplest option shown as a reference. Works together with a `grilling` skill. |
| [`plan-readiness`](skills/plan-readiness/SKILL.md) | Makes a scenario-based plan ready for an unattended run (readiness probe), decides by reversibility during the run, and walks the human through the logged decisions once the run is done (decision review). Works together with `grilling` and `kiss`. |

## Install

Clone the repo once, then symlink each skill you want into `~/.claude/skills/`:

```bash
git clone https://github.com/ditschi/agent-skills.git ~/agent-skills
ln -s ~/agent-skills/skills/kiss ~/.claude/skills/kiss
ln -s ~/agent-skills/skills/plan-readiness ~/.claude/skills/plan-readiness
```

Update with `git -C ~/agent-skills pull`. The symlinks pick up changes automatically.

## Credits

Ideas borrowed (not copied) from these MIT-licensed skills:

- [DecisionNerd/dev-skills `kiss`](https://github.com/DecisionNerd/dev-skills/blob/main/skills/kiss/SKILL.md): verdicts per component (earned / accidental / wrong-shaped), benefits and risks of simplifying vs. keeping
- [oh-my-claudecode `minimal-code-discipline`](https://github.com/Yeachan-Heo/oh-my-claudecode/blob/main/skills/minimal-code-discipline/SKILL.md): existence first, dependency ladder, shortest diff, non-negotiables
- [Robot-Inventor/agent-skills `simple-engineering`](https://github.com/Robot-Inventor/agent-skills/blob/main/skills/simple-engineering/SKILL.md): soft budgets set before implementation

## License

[MIT](LICENSE)
