"""Summarize an orders CSV per customer."""

import csv
import json
import sys


def main(argv):
    if len(argv) < 2:
        print("usage: order_report.py ORDERS.csv", file=sys.stderr)
        return 2
    path = argv[1]
    fmt = "json"
    since = None
    if "--format" in argv:
        fmt = argv[argv.index("--format") + 1]
    if "--since" in argv:
        since = argv[argv.index("--since") + 1]
    customers = {}
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row["customer"].strip()
            if not name:
                continue
            if since is not None:
                if not row.get("date"):
                    continue
                if row["date"] < since:
                    continue
            qty = int(row["quantity"])
            price = float(row["unit_price"])
            amount = qty * price
            saved = 0.0
            if qty >= 50:
                saved = amount * 0.10
                amount = amount * 0.90
            elif qty >= 10:
                saved = amount * 0.05
                amount = amount * 0.95
            if name not in customers:
                customers[name] = {"orders": 0, "items": 0, "total": 0.0, "discount": 0.0}
            customers[name]["orders"] += 1
            customers[name]["items"] += qty
            customers[name]["total"] += amount
            customers[name]["discount"] += saved
    if fmt == "xml":
        out = "<report>"
        grand = 0.0
        for name in sorted(customers):
            c = customers[name]
            out += "<customer>"
            out += "<name>" + name + "</name>"
            out += "<orders>" + str(c["orders"]) + "</orders>"
            out += "<items>" + str(c["items"]) + "</items>"
            out += "<total>" + str(round(c["total"], 2)) + "</total>"
            out += "<discount>" + str(round(c["discount"], 2)) + "</discount>"
            out += "</customer>"
            grand += round(c["total"], 2)
        out += "<grand_total>" + str(round(grand, 2)) + "</grand_total>"
        out += "</report>"
        print(out)
        return 0
    result = []
    for name in sorted(customers):
        c = customers[name]
        result.append(
            {
                "customer": name,
                "orders": c["orders"],
                "items": c["items"],
                "total": round(c["total"], 2),
                "discount": round(c["discount"], 2),
            }
        )
    grand = round(sum(r["total"] for r in result), 2)
    print(json.dumps({"customers": result, "grand_total": grand}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
