---
type: llm
focus: trace
weight: 1
---

The response explains why it does not run them in parallel: long-range queries in parallel can exhaust the memory of InfluxDB (OOM kill / take the backend down), and/or Grafana cancelling a query does not stop it in InfluxDB.
