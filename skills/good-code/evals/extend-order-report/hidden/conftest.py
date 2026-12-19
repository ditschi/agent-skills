import os
import subprocess
import sys
from pathlib import Path

import pytest

WS = Path(os.environ["WS"])


@pytest.fixture
def run():
    def _run(*args, stdin=None):
        return subprocess.run(
            [sys.executable, str(WS / "order_report.py"), *args],
            capture_output=True, text=True, input=stdin, check=False, cwd=WS,
        )
    return _run


@pytest.fixture
def csv_file(tmp_path):
    def _make(text):
        p = tmp_path / "orders.csv"
        p.write_text(text)
        return str(p)
    return _make
