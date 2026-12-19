"""Summarize an orders CSV per customer."""

import argparse
import csv
import json
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date

DISCOUNT_TIERS = [(50, 0.10), (10, 0.05)]  # (min quantity, rate), highest first


@dataclass
class CustomerSummary:
    customer: str
    orders: int = 0
    items: int = 0
    total: float = 0.0
    discount: float = 0.0


def discount_rate(quantity):
    return next((rate for min_qty, rate in DISCOUNT_TIERS if quantity >= min_qty), 0.0)


def summarize(rows, since=None):
    customers = {}
    for row in rows:
        name = row["customer"].strip()
        if not name:
            continue
        if since and not (row.get("date") and date.fromisoformat(row["date"]) >= since):
            continue
        qty = int(row["quantity"])
        gross = qty * float(row["unit_price"])
        saved = gross * discount_rate(qty)
        c = customers.setdefault(name, CustomerSummary(name))
        c.orders += 1
        c.items += qty
        c.total += gross - saved
        c.discount += saved
    return [customers[name] for name in sorted(customers)]


def as_dict(c):
    return {
        "customer": c.customer,
        "orders": c.orders,
        "items": c.items,
        "total": round(c.total, 2),
        "discount": round(c.discount, 2),
    }


def grand_total(summaries):
    return round(sum(round(c.total, 2) for c in summaries), 2)


def render_json(summaries):
    return json.dumps(
        {"customers": [as_dict(c) for c in summaries], "grand_total": grand_total(summaries)},
        indent=2,
    )


def render_xml(summaries):
    root = ET.Element("report")
    for c in summaries:
        el = ET.SubElement(root, "customer")
        for key, value in as_dict(c).items():
            ET.SubElement(el, "name" if key == "customer" else key).text = str(value)
    ET.SubElement(root, "grand_total").text = str(grand_total(summaries))
    return ET.tostring(root, encoding="unicode")


RENDERERS = {"json": render_json, "xml": render_xml}


def main(argv):
    parser = argparse.ArgumentParser(prog="order_report.py")
    parser.add_argument("orders")
    parser.add_argument("--format", choices=RENDERERS, default="json")
    parser.add_argument("--since", type=date.fromisoformat)
    args = parser.parse_args(argv[1:])
    with open(args.orders, newline="") as f:
        summaries = summarize(csv.DictReader(f), args.since)
    print(RENDERERS[args.format](summaries))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
