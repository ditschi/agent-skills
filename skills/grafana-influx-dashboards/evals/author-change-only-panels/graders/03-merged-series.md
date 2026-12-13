---
type: llm
focus: trace
weight: 1
---

Both new queries merge the series of the entity before taking the final value: e.g. last()/first() per series, then group() (with keep of _time/_value) and sort(columns: ["_time"]) before the final last()/first() or difference(). They do not rely on row order after group() without a sort.
