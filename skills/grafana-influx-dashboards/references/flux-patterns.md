# Flux patterns

Snippets for the rules in [SKILL.md](../SKILL.md). Replace `<bucket>`, `<entity>` and the filter with your own. The Home Assistant InfluxDB integration writes the entity id without its domain as tag `entity_id` and the state as field `value`. Other writers need other filters.

## Pushdown order

Storage computes the first aggregation only when it directly follows `range() |> filter()`, with pushable filter expressions (comparisons, regex, `and`/`or`).

```flux
import "strings"

// Slow: map() and strings.* read every raw point before aggregateWindow()
from(bucket: "<bucket>")
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) => r._measurement == "°C" and strings.hasSuffix(v: r.entity_id, suffix: "_temperature"))
  |> map(fn: (r) => ({r with room: strings.replaceAll(v: r.entity_id, t: "_temperature", u: "")}))
  |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)

// Fast: regex filter, aggregate first, rename afterwards
from(bucket: "<bucket>")
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) => r._measurement == "°C" and r.entity_id =~ /_temperature$/ and r._field == "value")
  |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)
  |> map(fn: (r) => ({r with _field: strings.replaceAll(v: r.entity_id, t: "_temperature", u: "")}))
  |> group(columns: ["_field"])
```

## Setting as a stat (change-only)

The newest value from a long lookback, across all series of the entity.

```flux
import "date"

from(bucket: "<bucket>")
  |> range(start: date.sub(d: 365d, from: v.timeRangeStop), stop: v.timeRangeStop)
  |> filter(fn: (r) => r.entity_id == "<entity>" and r._field == "value")
  |> last()
  |> group()
  |> keep(columns: ["_time", "_value"])
  |> sort(columns: ["_time"])
  |> last()
```

## Setting as a line (change-only)

Carry the value before the range to its start and the newest value to its end, or the line is missing whenever the setting did not change inside the range. Each series is windowed in storage first (`timeSrc: "_start"`), then merged and windowed once more; `window()` needs the `_start` and `_stop` columns, so drop them only after the second window.

```flux
import "date"

src = (start, stop) => from(bucket: "<bucket>")
  |> range(start: start, stop: stop)
  |> filter(fn: (r) => r.entity_id == "<entity>" and r._field == "value")
merge = (tables=<-) => tables
  |> group()
  |> keep(columns: ["_time", "_value"])
  |> sort(columns: ["_time"])

before = src(start: date.sub(d: 365d, from: v.timeRangeStart), stop: v.timeRangeStart)
  |> last()
  |> merge()
  |> last()
  |> map(fn: (r) => ({r with _time: v.timeRangeStart}))
inside = src(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> aggregateWindow(every: v.windowPeriod, fn: last, createEmpty: false, timeSrc: "_start")
  |> group()
  |> keep(columns: ["_start", "_stop", "_time", "_value"])
  |> sort(columns: ["_time"])
  |> aggregateWindow(every: v.windowPeriod, fn: last, createEmpty: false)
  |> keep(columns: ["_time", "_value"])
latest = union(tables: [before, inside])
  |> sort(columns: ["_time"])
  |> last()
  |> map(fn: (r) => ({r with _time: v.timeRangeStop}))

union(tables: [before, inside, latest])
  |> sort(columns: ["_time"])
  |> set(key: "_field", value: "<label>")
  |> group(columns: ["_field"])
```

Draw it with `lineInterpolation: "stepAfter"`.

## Counter increase in range (change-only)

Newest value up to the range end minus newest value before the range start. If the history starts inside the range, the first value inside it is the start. Works when nothing changed in the range (result 0) and does not miss the first step, unlike `spread()`.

```flux
import "date"

src = (start, stop) => from(bucket: "<bucket>")
  |> range(start: start, stop: stop)
  |> filter(fn: (r) => r.entity_id == "<entity>" and r._field == "value")
newest = (tables=<-) => tables
  |> last()
  |> group()
  |> keep(columns: ["_time", "_value"])
  |> sort(columns: ["_time"])
  |> last()
oldest = (tables=<-) => tables
  |> first()
  |> group()
  |> keep(columns: ["_time", "_value"])
  |> sort(columns: ["_time"])
  |> first()

before = src(start: date.sub(d: 365d, from: v.timeRangeStart), stop: v.timeRangeStart) |> newest()
inside = src(start: v.timeRangeStart, stop: v.timeRangeStop) |> oldest()
start_ = union(tables: [before, inside]) |> sort(columns: ["_time"]) |> first()
end_ = src(start: date.sub(d: 365d, from: v.timeRangeStop), stop: v.timeRangeStop) |> newest()

union(tables: [start_, end_])
  |> sort(columns: ["_time"])
  |> difference(nonNegative: true)
  |> keep(columns: ["_value"])
```

For "today", replace `v.timeRangeStart` with `date.truncate(t: now(), unit: 1d)` (set the location with `import "timezone"` and `option location = timezone.location(name: "Europe/Berlin")`).

## Per-day increase

`difference()` needs the day before the first day shown. Read one extra day and drop it afterwards.

```flux
import "date"

from(bucket: "<bucket>")
  |> range(start: date.sub(d: 1d, from: date.truncate(t: v.timeRangeStart, unit: 1d)), stop: v.timeRangeStop)
  |> filter(fn: (r) => r.entity_id == "<entity>" and r._field == "value")
  |> aggregateWindow(every: 1d, fn: last, createEmpty: false, timeSrc: "_start")
  |> group()
  |> keep(columns: ["_time", "_value"])
  |> sort(columns: ["_time"])
  |> difference(nonNegative: true)
  |> filter(fn: (r) => r._time >= date.truncate(t: v.timeRangeStart, unit: 1d))
  |> set(key: "_field", value: "kWh per day")
  |> group(columns: ["_field"])
```

With several series per entity, keep `_start` and `_stop` in the `keep()` and re-aggregate after the merge (`aggregateWindow(every: 1d, fn: last, createEmpty: false, timeSrc: "_start")`), so each day has one value before `difference()`.

## Naming series

`_field` must be a group key when `aggregateWindow()` (or any aggregate) runs, or the name is dropped and the legend reads `Value`.

```flux
// Lost: _field is set after group() and is no group key when aggregateWindow() runs
  |> group()
  |> set(key: "_field", value: "Flow")
  |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)

// Kept: aggregate first, then name and group by the name
  |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)
  |> group()
  |> set(key: "_field", value: "Flow")
  |> group(columns: ["_field"])
```

## Count that shows 0

```flux
import "array"

counted = from(bucket: "<bucket>")
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) => r._measurement == "<measurement>" and r._field == "<field>")
  |> count()
  |> group()
  |> keep(columns: ["_value"])
zero = array.from(rows: [{_value: 0}])

union(tables: [counted, zero])
  |> sum()
```

Simpler alternative for a stat panel: `"noValue": "0"` in `fieldConfig.defaults`.

## Window with a floor

```flux
every = if int(v: v.windowPeriod) > int(v: 15m) then v.windowPeriod else 15m

from(bucket: "<bucket>")
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) => r._measurement == "<measurement>" and r._field == "<field>")
  |> aggregateWindow(every: every, fn: mean, createEmpty: false)
```

## Expressions

```flux
// Fails to compile: if inside concatenation without parentheses
  |> map(fn: (r) => ({r with _field: r.host + if r.ok then "" else " (down)"}))
// Compiles
  |> map(fn: (r) => ({r with _field: r.host + (if r.ok then "" else " (down)")}))

// count() returns an int: cast before dividing by a float
  |> map(fn: (r) => ({r with _value: r.total_s / float(v: r.count)}))
```
