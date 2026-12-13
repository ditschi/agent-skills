#!/usr/bin/env python3
"""Replace one target's query in a dashboard JSON file without reformatting the rest.

Usage: edit_query.py FILE PANEL_ID REFID NEWQUERY_FILE   (NEWQUERY_FILE "-" reads stdin)

Swaps only the encoded query string (key "query", or "expr" for Loki/Prometheus), so the git diff
shows the query change and nothing else. Refuses if the old string is not unique in the file.
"""
import json
import sys


def panels(items):
    for p in items:
        yield p
        yield from panels(p.get("panels", []))


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    path, pid, ref, src = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    new = (sys.stdin if src == "-" else open(src, encoding="utf-8")).read().rstrip("\n")
    raw = open(path, encoding="utf-8").read()
    dash = json.loads(raw)
    target = next((t for p in panels(dash.get("panels", [])) if p.get("id") == pid
                   for t in p.get("targets", []) if t.get("refId") == ref), None)
    if target is None:
        sys.exit(f"no target {ref} in panel {pid}")
    key = "query" if isinstance(target.get("query"), str) else "expr"
    old = target[key]
    keep_ascii = raw.isascii()  # write the new string in the file's own style
    for ascii_only in (True, False):
        enc = json.dumps(old, ensure_ascii=ascii_only)
        if raw.count(enc) == 1:
            raw = raw.replace(enc, json.dumps(new, ensure_ascii=keep_ascii))
            break
        if raw.count(enc) > 1:
            sys.exit(f"the old query of panel {pid} {ref} occurs more than once; edit it by hand")
    else:
        sys.exit(f"cannot find the encoded query of panel {pid} {ref} in the file; edit it by hand")
    check = json.loads(raw)
    target[key] = new
    if check != dash:
        sys.exit("result differs in more than this query; nothing written")
    open(path, "w", encoding="utf-8").write(raw)
    print(f"{path}: panel {pid} {ref} {key} replaced")


if __name__ == "__main__":
    main()
