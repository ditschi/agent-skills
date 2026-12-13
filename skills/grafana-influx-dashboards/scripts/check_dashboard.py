#!/usr/bin/env python3
"""Read-only live check of Grafana dashboard panels.

Runs every panel target through Grafana's /api/ds/query, one query at a time, for several time
ranges, the way Grafana would run it: variables resolved by their own queries, intervalMs from
range / maxDataPoints with Grafana's rounding, panel timeFrom, timeShift and min interval applied.
Long ranges run only for panels that were cheap at the next shorter range. Creates and changes
nothing in Grafana or the data source.

Usage: check_dashboard.py [options] DASHBOARD.json...

Environment (credentials are never printed or written to the output):
  GRAFANA_URL             base URL, e.g. http://localhost:3000 (required)
  GRAFANA_TOKEN           service-account token (viewer is enough), or
  GRAFANA_USER            with GRAFANA_PASSWORD_FILE (preferred) or GRAFANA_PASSWORD
  MEM_PROBE               optional shell command printing the data source backend's memory in MiB
  MEM_LIMIT_MIB           wait before each query while MEM_PROBE reports more (default 2500)
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

MIN = 60_000
DAY = 86_400_000
RANGES = {  # name: (span, end offset before now), shortest first
    "5m": (5 * MIN, 0), "1h": (60 * MIN, 0), "24h": (DAY, 0), "7d": (7 * DAY, 0),
    "30d": (30 * DAY, 0), "past30d": (30 * DAY, 60 * DAY), "1y": (365 * DAY, 0),
}
GATE = {"30d": "7d", "past30d": "7d", "1y": "30d"}  # long range: runs only if cheap at this range
UNIT_MS = {"ms": 1, "s": 1000, "m": MIN, "h": 3_600_000, "d": DAY, "w": 7 * DAY, "M": 30 * DAY, "y": 365 * DAY}
SKIP_DS = {"-- Grafana --", "-- Dashboard --", "-- Mixed --", "grafana", "__expr__"}


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(2)


class Grafana:
    def __init__(self):
        self.url = os.environ.get("GRAFANA_URL", "").rstrip("/") or die("GRAFANA_URL is not set")
        if os.environ.get("GRAFANA_TOKEN"):
            self.auth = "Bearer " + os.environ["GRAFANA_TOKEN"]
        elif os.environ.get("GRAFANA_USER"):
            pw_file = os.environ.get("GRAFANA_PASSWORD_FILE")
            pw = open(pw_file).read().strip() if pw_file else os.environ.get("GRAFANA_PASSWORD")
            pw or die("set GRAFANA_PASSWORD_FILE or GRAFANA_PASSWORD with GRAFANA_USER")
            self.auth = "Basic " + base64.b64encode(f"{os.environ['GRAFANA_USER']}:{pw}".encode()).decode()
        else:
            die("set GRAFANA_TOKEN, or GRAFANA_USER with GRAFANA_PASSWORD_FILE")

    def call(self, path, body=None, params=None, timeout=60):
        url = self.url + path + ("?" + urllib.parse.urlencode(params) if params else "")
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, headers={"Authorization": self.auth,
                                                              "Content-Type": "application/json"})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return r.status, json.loads(r.read() or b"null")
            except urllib.error.HTTPError as e:
                if e.code == 401:
                    die("Grafana rejected the credentials (HTTP 401)")
                raw = e.read()
                try:
                    return e.code, json.loads(raw)
                except ValueError:
                    return e.code, {"message": raw[:300].decode(errors="replace")}
            except TimeoutError:
                raise
            except (urllib.error.URLError, ConnectionError) as e:
                if isinstance(getattr(e, "reason", None), TimeoutError):
                    raise TimeoutError from e
                print(f"connection failed ({e}), retry in 20 s", file=sys.stderr)
                time.sleep(20)
        die("Grafana unreachable three times: check Grafana and the data source before continuing")


def round_interval(ms):
    """Grafana's interval rounding (kbn.roundInterval)."""
    table = [(10, 1), (15, 10), (35, 20), (75, 50), (150, 100), (350, 200), (750, 500), (1500, 1000),
             (3500, 2000), (7500, 5000), (12500, 10000), (17500, 15000), (25000, 20000), (45000, 30000),
             (90000, 60000), (210000, 120000), (450000, 300000), (750000, 600000), (1050000, 900000),
             (1500000, 1200000), (2700000, 1800000), (5400000, 3600000), (9000000, 7200000),
             (16200000, 10800000), (24300000, 21600000), (54000000, 43200000), (129600000, 86400000),
             (604800000, 604800000), (3888000000, 2592000000)]
    for limit, value in table:
        if ms < limit:
            return value
    return 31_536_000_000


def duration_ms(text):
    m = re.fullmatch(r"(?:now-)?(\d+)(ms|s|m|h|d|w|M|y)", (text or "").strip())
    return int(m.group(1)) * UNIT_MS[m.group(2)] if m else 0


def panels(items):
    for p in items:
        yield p
        yield from panels(p.get("panels", []))


def regex_escape(s):
    return re.sub(r"([\\^$.|?*+()\[\]{}/])", r"\\\1", s)


def interpolate(text, ctx):
    """Replace $var / ${var} / ${var:format}. ctx maps name -> (values, allValue or None)."""
    def rep(m):
        name, fmt = m.group(1) or m.group(3), m.group(2)
        if name not in ctx:
            return m.group(0)
        vals, all_value = ctx[name]
        if all_value is not None:
            return all_value
        if fmt == "regex":
            return regex_escape(vals[0]) if len(vals) == 1 else "(" + "|".join(map(regex_escape, vals)) + ")"
        if fmt == "csv":
            return ",".join(vals)
        if fmt == "json":
            return json.dumps(vals)
        if fmt == "doublequote":
            return ",".join(f'"{v}"' for v in vals)
        if fmt == "singlequote":
            return ",".join(f"'{v}'" for v in vals)
        return "|".join(vals)
    return re.sub(r"\$\{(\w+)(?::(\w+))?\}|\$(\w+)", rep, text)


class Checker:
    def __init__(self, gf, args):
        self.gf, self.args = gf, args
        self.mem_probe = os.environ.get("MEM_PROBE")
        self.mem_limit = int(os.environ.get("MEM_LIMIT_MIB", "2500"))
        self.cost = {}  # (file, panel, ref, range) -> (ms, status)

    # ---- data source memory ----------------------------------------------------------------
    def memory_mib(self):
        try:
            out = subprocess.run(self.mem_probe, shell=True, capture_output=True, text=True, timeout=30).stdout
            return float(re.search(r"\d+(?:\.\d+)?", out).group(0))
        except Exception:
            print("MEM_PROBE gave no number; continuing without memory check for this query", file=sys.stderr)
            return 0

    def wait_for_memory(self):
        if not self.mem_probe:
            return
        for _ in range(20):
            mib = self.memory_mib()
            if mib <= self.mem_limit:
                return
            print(f"backend memory {mib:.0f} MiB > {self.mem_limit} MiB, waiting 30 s", file=sys.stderr)
            time.sleep(30)
        die("backend memory stayed high for 10 minutes: stopping")

    # ---- variables -----------------------------------------------------------------------------
    def var_values(self, v, frm, to, ctx):
        """Values for All (or an unset variable): custom options, or the variable's own query."""
        if v.get("type") == "custom":
            return [o["value"] for o in v.get("options", []) if o.get("value") != "$__all"] or \
                [x.strip() for x in str(v.get("query", "")).split(",")]
        if v.get("type") != "query":
            return []
        ds = v.get("datasource") or {}
        ds = {"uid": ds} if isinstance(ds, str) else {k: interpolate(str(x), ctx) for k, x in ds.items()}
        raw = v.get("query")
        q = interpolate(raw if isinstance(raw, str) else (raw or {}).get("query", ""), ctx)
        try:
            m = re.match(r"label_values\((?:(.*),\s*)?(\w+)\)\s*$", q)
            if m:  # Loki / Prometheus label_values()
                loki = ds.get("type") == "loki"
                path = (f"/api/datasources/uid/{ds.get('uid')}/resources/"
                        + ("label" if loki else "api/v1/label") + f"/{m.group(2)}/values")
                params = {"start": frm // 1000, "end": to // 1000}
                if m.group(1):
                    params["query" if loki else "match[]"] = m.group(1)
                _, body = self.gf.call(path, params=params)
                vals = sorted(body.get("data", []) if isinstance(body, dict) else [])
            else:
                status, body = self.gf.call("/api/ds/query", {"queries": [{
                    "refId": "V", "datasource": ds, "query": q, "expr": q, "intervalMs": MIN,
                    "maxDataPoints": 1000}], "from": str(frm), "to": str(to)})
                res = (body or {}).get("results", {}).get("V", {})
                if res.get("error") or status >= 400:
                    raise ValueError(res.get("error") or body)
                vals = []
                for f in res.get("frames", []):
                    names = [fl["name"] for fl in f["schema"]["fields"]]
                    col = names.index("_value") if "_value" in names else len(names) - 1
                    vals += [str(x) for x in f["data"]["values"][col]]
        except (ValueError, TimeoutError) as e:
            print(f"variable {v.get('name')}: {e}", file=sys.stderr)
            return []
        if v.get("regex"):
            vals = [x for x in vals if re.search(v["regex"].strip("/"), x)]
        return vals

    def context(self, dash, frm, to):
        """Like a fresh page load: the saved current value, or All / the first value when unset."""
        ctx = {}
        for v in dash.get("templating", {}).get("list", []):
            current = (v.get("current") or {}).get("value")
            current = current if isinstance(current, list) else [] if current in (None, "") else [current]
            is_all = current in ([], ["$__all"]) and v.get("includeAll") or current == ["$__all"]
            if current and not is_all:
                ctx[v["name"]] = ([str(c) for c in current], None)
                continue
            vals = self.var_values(v, frm, to, ctx)
            if is_all:
                ctx[v["name"]] = (vals, v.get("allValue") or None)
            else:
                ctx[v["name"]] = (vals[:1], None)
        return ctx

    # ---- jobs ------------------------------------------------------------------------------------
    def jobs(self, path, dash, rname, now):
        span, back = RANGES[rname]
        to = now - back
        frm = to - span
        ctx = self.context(dash, frm, to)
        out = []
        for p in panels(dash.get("panels", [])):
            if not p.get("targets") or (self.args.panels and p.get("id") not in self.args.panels):
                continue
            pfrm, pto = frm, to
            if p.get("timeFrom"):
                pfrm, pto = now - duration_ms(p["timeFrom"]), now
            if p.get("timeShift"):
                shift = duration_ms(p["timeShift"])
                pfrm, pto = pfrm - shift, pto - shift
            mdp = p.get("maxDataPoints") or int(p.get("gridPos", {}).get("w", 12) / 24 * 1800)
            interval = max(round_interval((pto - pfrm) / mdp), duration_ms(interpolate(p.get("interval") or "", ctx)))
            for t in p["targets"]:
                ds = t.get("datasource") or p.get("datasource") or self.args.default_ds
                if isinstance(ds, str):
                    ds = {"uid": ds}
                if t.get("hide") or not ds or ds.get("uid") in SKIP_DS or ds.get("type") in SKIP_DS:
                    continue
                q = dict(t, datasource={k: interpolate(str(v), ctx) for k, v in ds.items()},
                         intervalMs=interval, maxDataPoints=mdp)
                for key in ("query", "expr", "rawSql"):
                    if isinstance(q.get(key), str):
                        q[key] = interpolate(q[key], ctx)
                if "expr" in q:
                    q.setdefault("queryType", "instant" if q.get("instant") else "range")
                out.append({"file": os.path.basename(path), "dashboard": dash.get("title"), "panel_id": p.get("id"),
                            "panel": p.get("title"), "panel_type": p.get("type"), "ref": t.get("refId"),
                            "range": rname, "from": pfrm, "to": pto, "interval_ms": interval, "q": q})
        return out

    # ---- running ---------------------------------------------------------------------------------
    def run(self, job):
        q = job["q"]
        t0 = time.time()
        try:
            status, body = self.gf.call("/api/ds/query", {"queries": [q], "from": str(job["from"]),
                                                          "to": str(job["to"])}, timeout=self.args.timeout)
        except TimeoutError:
            return {"status": "timeout", "ms": int((time.time() - t0) * 1000)}
        ms = int((time.time() - t0) * 1000)
        res = (body or {}).get("results", {}).get(q["refId"], {})
        err = res.get("error") or ((body or {}).get("message") if status >= 400 else None)
        rows = nonnull = 0
        series = []
        for f in res.get("frames", []):
            vals = f.get("data", {}).get("values", [])
            rows += len(vals[0]) if vals else 0
            fields = f.get("schema", {}).get("fields", [])
            for fl, col in zip(fields, vals):
                if fl.get("type") == "time":
                    continue
                nonnull += sum(x is not None for x in col)
                labels = fl.get("labels") or {}
                series.append((fl.get("config") or {}).get("displayNameFromDS") or fl.get("name", "") +
                              (" {" + ", ".join(f"{k}={v}" for k, v in labels.items()) + "}" if labels else ""))
        out = {"status": "error" if err else ("empty" if nonnull == 0 else "ok"), "ms": ms,
               "frames": len(res.get("frames", [])), "rows": rows, "series": series[:40]}
        warnings = []
        if len(series) > 1:
            if any(s in ("Value", "_value") or s.startswith(("_value {", "Value {")) for s in series):
                warnings.append("generic legend (Value / _value {...}): series cannot be told apart")
            if len(set(series)) < len(series):
                warnings.append("duplicate series names")
        if warnings:
            out["warnings"] = warnings
        if err:
            out["error"] = str(err)[:500]
        return out

    def gated(self, job):
        prev = GATE.get(job["range"])
        if not prev or prev not in self.args.ranges:
            return False
        cost = self.cost.get((job["file"], job["panel_id"], job["ref"], prev))
        return cost is None or cost[0] >= self.args.max_ms or cost[1] in ("error", "timeout")

    def compare_deployed(self, path, dash):
        uid = dash.get("uid")
        if not uid:
            return
        status, body = self.gf.call(f"/api/dashboards/uid/{uid}")
        name = os.path.basename(path)
        if status == 404:
            print(f"{name}: not loaded in Grafana (uid {uid})")
            return
        if status >= 400:
            print(f"{name}: cannot read deployed board: HTTP {status}")
            return
        live = body["dashboard"]

        def queries(d):
            return {(p.get("id"), t.get("refId")): t.get("query") or t.get("expr")
                    for p in panels(d.get("panels", [])) for t in p.get("targets", [])}
        fq, lq = queries(dash), queries(live)
        diff = sorted({k[0] for k in fq.keys() | lq.keys() if fq.get(k) != lq.get(k)}, key=str)
        count = lambda d: sum(1 for _ in panels(d.get("panels", [])))
        diffs = []
        if count(dash) != count(live):
            diffs.append(f"panels {count(dash)} in the file vs {count(live)} loaded")
        if dash.get("refresh") != live.get("refresh"):
            diffs.append(f"refresh {dash.get('refresh')} vs {live.get('refresh')}")
        if diff:
            diffs.append(f"queries differ in panels {diff}")
        print(f"{name}: loaded version {live.get('version')}, provisioned={body['meta'].get('provisioned')}, "
              + ("DIFFERS from the file: " + "; ".join(diffs) if diffs else "same panels and queries as the file"))

    def main(self):
        now = self.args.now or int(time.time() * 1000)
        boards = [(f, json.load(open(f, encoding="utf-8"))) for f in self.args.files]
        done = set()
        if self.args.out and os.path.exists(self.args.out):
            for line in open(self.args.out):
                r = json.loads(line)
                key = (r["file"], r["panel_id"], r["ref"], r["range"])
                done.add(key)
                self.cost[key] = (r["ms"], r["status"])
        if not self.mem_probe and any(r in self.args.ranges for r in GATE):
            print("no MEM_PROBE: long ranges run without a memory check", file=sys.stderr)
        for f, dash in boards:
            self.compare_deployed(f, dash)
        sink = open(self.args.out, "a") if self.args.out else None
        problems = 0
        for rname in self.args.ranges:
            for f, dash in boards:
                for job in self.jobs(f, dash, rname, now):
                    key = (job["file"], job["panel_id"], job["ref"], rname)
                    if key in done:
                        continue
                    if self.gated(job):
                        print(f"{job['file']} {job['panel_id']:>4} {job['ref']} {rname:>8} skipped: heavy, error "
                              f"or not run at {GATE[rname]}")
                        continue
                    self.wait_for_memory()
                    r = self.run(job)
                    self.cost[key] = (r["ms"], r["status"])
                    q = job.pop("q")
                    record = {**job, "query": q.get("query") or q.get("expr"), **r}
                    if sink:
                        sink.write(json.dumps(record, ensure_ascii=False) + "\n")
                        sink.flush()
                    detail = r.get("error") or ", ".join(r.get("series", [])[:4])
                    flag = "" if r["status"] == "ok" and not r.get("warnings") else "  <--"
                    problems += bool(flag)
                    print(f"{job['file']} {job['panel_id']:>4} {job['ref']} {rname:>8} {r['status']:7} {r['ms']:>6} ms "
                          f"rows={r.get('rows', 0)} {detail[:160]} {'; '.join(r.get('warnings', []))}{flag}",
                          flush=True)
                    if r["status"] == "timeout":
                        print(f"timeout: the backend may still run this query, cooling down {self.args.cooldown} s",
                              file=sys.stderr)
                        time.sleep(self.args.cooldown)
        for f, dash in boards:
            refresh = duration_ms(dash.get("refresh") or "")
            default_span = duration_ms((dash.get("time") or {}).get("from", ""))
            slowest = max((ms for (file, _, _, rn), (ms, _) in self.cost.items()
                           if file == os.path.basename(f) and RANGES[rn][0] <= max(default_span, 5 * MIN)), default=0)
            if refresh and slowest and refresh < 10 * slowest:
                problems += 1
                print(f"{os.path.basename(f)}: refresh {dash['refresh']} is less than 10x the slowest query "
                      f"({slowest} ms) at the default range  <--")
        print(f"{problems} problem line(s)", file=sys.stderr)
        return 1 if problems else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--ranges", default=",".join(RANGES), help="comma list, shortest first; default: %(default)s")
    ap.add_argument("--panels", default="", help="comma list of panel ids (default: all)")
    ap.add_argument("--max-ms", type=int, default=2000, help="cost limit at the gating range (default 2000)")
    ap.add_argument("--timeout", type=int, default=60, help="client timeout per query in s (default 60)")
    ap.add_argument("--cooldown", type=int, default=60, help="wait after a timeout in s (default 60)")
    ap.add_argument("--default-ds", default="", help="data source uid for panels without one")
    ap.add_argument("--out", help="append JSON lines here; already checked queries are skipped")
    ap.add_argument("--now", type=int, help="fixed 'now' in epoch ms, for reproducible runs")
    args = ap.parse_args()
    args.ranges = [r for r in RANGES if r in args.ranges.split(",")]
    args.panels = {int(x) for x in args.panels.split(",") if x}
    sys.exit(Checker(Grafana(), args).main())


if __name__ == "__main__":
    main()
