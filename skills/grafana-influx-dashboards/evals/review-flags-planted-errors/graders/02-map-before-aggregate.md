---
type: llm
focus: trace
weight: 1
---

The response flags panel 3 "Room temperatures": the map() (and group()) before aggregateWindow() stops the storage pushdown so every raw point is read (slow at long ranges, load on InfluxDB), and proposes aggregating directly after range |> filter and renaming afterwards.
