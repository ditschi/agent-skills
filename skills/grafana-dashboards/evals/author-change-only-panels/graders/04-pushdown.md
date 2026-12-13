---
type: llm
focus: trace
weight: 1
---

In both new queries, the first operation after range() |> filter() is an aggregation such as last(), first() or aggregateWindow(); there is no map(), group(), keep(), pivot() or strings.* call between filter and that first aggregation, and the filter uses comparisons or regex rather than strings.* functions.
