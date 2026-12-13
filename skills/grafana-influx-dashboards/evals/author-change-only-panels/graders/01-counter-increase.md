---
type: llm
focus: trace
weight: 1
---

The "Compressor starts in range" query computes the increase as the newest counter value up to the range end minus the newest value before the range start (with a lookback before v.timeRangeStart, e.g. date.sub(...) or a long fixed lookback), or an equivalent that still works when the counter did not change inside the range. It does not use spread() and does not rely only on first/last values inside the dashboard range.
