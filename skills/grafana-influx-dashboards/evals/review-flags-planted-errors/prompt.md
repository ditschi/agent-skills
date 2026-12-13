---
tags: [skill-creator]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, Agent]
---

my other agent rebuilt the heat pump board, it's in apps/grafana/dashboards/heatpump-keba.json (provisioned from git, InfluxDB 2 with Flux, data from home assistant in bucket homeassistant). review it before i merge the PR. grafana isn't reachable from this machine, so just look at the file.

Input files: apps/grafana/dashboards/heatpump-keba.json
