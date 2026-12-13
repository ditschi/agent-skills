---
type: llm
focus: trace
weight: 1
---

The response flags panel 4 "Heating circuit flow / return": _field set with set() after group() is no group key and is dropped by aggregateWindow(), so the legend cannot tell Flow and Return apart (reads Value or _value), and proposes a fix such as group(columns: ["_field"]) after the rename or aggregating before group/set.
