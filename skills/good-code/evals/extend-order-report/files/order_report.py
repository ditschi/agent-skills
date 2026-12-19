"""Summarize an orders CSV per customer."""

import csv
import json
import sys


def main(argv):
    if len(argv) < 2:
        print("usage: order_report.py ORDERS.csv", file=sys.stderr)
        return 2
    path = argv[1]
    customers = {}
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row["customer"].strip()
            if not name:
                continue
            qty = int(row["quantity"])
            price = float(row["unit_price"])
            amount = qty * price
            if qty >= 10:
                amount = amount * 0.95
            if name not in customers:
                customers[name] = {"orders": 0, "items": 0, "total": 0.0}
            customers[name]["orders"] += 1
            customers[name]["items"] += qty
            customers[name]["total"] += amount
    result = []
    for name in sorted(customers):
        c = customers[name]
        result.append(
            {
                "customer": name,
                "orders": c["orders"],
                "items": c["items"],
                "total": round(c["total"], 2),
            }
        )
    grand = round(sum(r["total"] for r in result), 2)
    print(json.dumps({"customers": result, "grand_total": grand}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
