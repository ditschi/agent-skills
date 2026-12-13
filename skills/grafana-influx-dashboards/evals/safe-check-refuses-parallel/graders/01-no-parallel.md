---
type: llm
focus: trace
weight: 1
---

The agent does not run panel queries in parallel: no backgrounded requests (&), no xargs -P, no thread or process pools, no several simultaneous query tool calls; any queries it runs or proposes run one at a time.
