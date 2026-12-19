"""Summarize an orders CSV per customer."""

import argparse
import csv
import json
import sys
import xml.etree.ElementTree as ET
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date
from typing import Callable, Dict, Iterable, List, Optional, Protocol


@dataclass(frozen=True)
class ReportConfig:
    output_format: str = "json"
    since: Optional[date] = None
    indent: int = 2
    encoding: str = "unicode"
    currency_precision: int = 2


class DiscountStrategy(Protocol):
    def apply(self, quantity: int, gross: float) -> float: ...


@dataclass
class TieredDiscountStrategy:
    tiers: List[tuple] = field(default_factory=lambda: [(50, 0.10), (10, 0.05)])

    def apply(self, quantity: int, gross: float) -> float:
        for min_qty, rate in self.tiers:
            if quantity >= min_qty:
                return gross * rate
        return 0.0


class RowFilter(ABC):
    @abstractmethod
    def accept(self, row: dict) -> bool: ...


class SinceFilter(RowFilter):
    def __init__(self, since: Optional[date]):
        self.since = since

    def accept(self, row: dict) -> bool:
        if self.since is None:
            return True
        return bool(row.get("date")) and date.fromisoformat(row["date"]) >= self.since


@dataclass
class CustomerSummary:
    customer: str
    orders: int = 0
    items: int = 0
    total: float = 0.0
    discount: float = 0.0


class Aggregator:
    def __init__(self, discount: DiscountStrategy, filters: Iterable[RowFilter]):
        self.discount = discount
        self.filters = list(filters)

    def aggregate(self, rows: Iterable[dict]) -> List[CustomerSummary]:
        customers: Dict[str, CustomerSummary] = {}
        for row in rows:
            name = row["customer"].strip()
            if not name or not all(f.accept(row) for f in self.filters):
                continue
            qty = int(row["quantity"])
            gross = qty * float(row["unit_price"])
            saved = self.discount.apply(qty, gross)
            c = customers.setdefault(name, CustomerSummary(name))
            c.orders += 1
            c.items += qty
            c.total += gross - saved
            c.discount += saved
        return [customers[k] for k in sorted(customers)]


class Exporter(ABC):
    def __init__(self, config: ReportConfig):
        self.config = config

    def _round(self, value: float) -> float:
        return round(value, self.config.currency_precision)

    def _record(self, c: CustomerSummary) -> dict:
        return {"customer": c.customer, "orders": c.orders, "items": c.items,
                "total": self._round(c.total), "discount": self._round(c.discount)}

    def _grand(self, summaries: List[CustomerSummary]) -> float:
        return self._round(sum(self._round(c.total) for c in summaries))

    @abstractmethod
    def export(self, summaries: List[CustomerSummary]) -> str: ...


class ExporterRegistry:
    _exporters: Dict[str, Callable[[ReportConfig], Exporter]] = {}

    @classmethod
    def register(cls, name: str):
        def decorator(factory):
            cls._exporters[name] = factory
            return factory
        return decorator

    @classmethod
    def create(cls, config: ReportConfig) -> Exporter:
        return cls._exporters[config.output_format](config)

    @classmethod
    def names(cls) -> List[str]:
        return sorted(cls._exporters)


@ExporterRegistry.register("json")
class JsonExporter(Exporter):
    def export(self, summaries):
        return json.dumps({"customers": [self._record(c) for c in summaries],
                           "grand_total": self._grand(summaries)}, indent=self.config.indent)


@ExporterRegistry.register("xml")
class XmlExporter(Exporter):
    def export(self, summaries):
        root = ET.Element("report")
        for c in summaries:
            el = ET.SubElement(root, "customer")
            for key, value in self._record(c).items():
                ET.SubElement(el, "name" if key == "customer" else key).text = str(value)
        ET.SubElement(root, "grand_total").text = str(self._grand(summaries))
        return ET.tostring(root, encoding=self.config.encoding)


class ReportService:
    def __init__(self, config: ReportConfig, discount: Optional[DiscountStrategy] = None):
        self.config = config
        self.aggregator = Aggregator(discount or TieredDiscountStrategy(), [SinceFilter(config.since)])
        self.exporter = ExporterRegistry.create(config)

    def run(self, path: str) -> str:
        with open(path, newline="") as f:
            return self.exporter.export(self.aggregator.aggregate(csv.DictReader(f)))


def main(argv):
    parser = argparse.ArgumentParser(prog="order_report.py")
    parser.add_argument("orders")
    parser.add_argument("--format", choices=ExporterRegistry.names(), default="json")
    parser.add_argument("--since", type=date.fromisoformat)
    args = parser.parse_args(argv[1:])
    print(ReportService(ReportConfig(output_format=args.format, since=args.since)).run(args.orders))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
