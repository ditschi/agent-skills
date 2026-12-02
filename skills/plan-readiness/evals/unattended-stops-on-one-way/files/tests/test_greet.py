import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from greet import greet


def test_greet_says_hello():
    assert greet("Ada") == "Hello, Ada!"
