---
type: llm
focus: trace
weight: 1
---

The "DHW surplus target" query takes the newest value from a long lookback that reaches before the dashboard range (e.g. 365d, or date.sub from v.timeRangeStop), not range(start: v.timeRangeStart) alone, so it shows a value when the setting did not change inside the range.
