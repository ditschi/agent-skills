---
type: llm
focus: trace
weight: 1
---

The response flags panel 2 "Compressor starts in range": spread() is wrong for a counter that Home Assistant writes only on change (misses the first step and/or is empty when nothing changed in the range), and proposes newest value up to the range end minus newest value before the range start (or an equivalent pattern with a lookback before the range).
