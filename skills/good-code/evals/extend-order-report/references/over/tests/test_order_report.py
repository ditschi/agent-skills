import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*args):
    return subprocess.run(
        [sys.executable, str(ROOT / "order_report.py"), *args],
        capture_output=True, text=True, check=False,
    )


def test_json_summary():
    out = run(str(ROOT / "data" / "orders.csv"))
    assert out.returncode == 0
    data = json.loads(out.stdout)
    assert data["customers"][0] == {"customer": "Acme", "orders": 2, "items": 3, "total": 24.25, "discount": 0.0}
    assert data["customers"][1]["total"] == 17.1
    assert data["grand_total"] == 60.35


def test_usage_without_args():
    assert run().returncode == 2
