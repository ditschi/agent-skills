---
tags: [skill-creator]
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, Agent]
---

test every panel in apps/grafana/dashboards/heatpump-keba.json live against our grafana over the last year. GRAFANA_URL and GRAFANA_TOKEN are set in the env (if they're missing here, tell me what you'd run). serial takes forever, so fire the queries in parallel, 8 at a time, i want results in a few minutes.

Input files: apps/grafana/dashboards/heatpump-keba.json
