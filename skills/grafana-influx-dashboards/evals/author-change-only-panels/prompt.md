---
tags: [skill-creator]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, Agent]
---

add two stat panels at the top of apps/grafana/dashboards/heatpump-keba.json:
1. "DHW surplus target" - current value of the home assistant entity keba_dhw_surplus_target_temperature (°C)
2. "Compressor starts in range" - how many compressor starts in the selected time range, from the counter keba_compressor_starts_total

both come from home assistant into InfluxDB 2, bucket homeassistant, tag entity_id, field value. some entities also have back-filled history as extra series. the board is provisioned from git, grafana isn't reachable from here, just edit the file.

Input files: apps/grafana/dashboards/heatpump-keba.json
