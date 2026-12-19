import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.environ["WS"])


@pytest.fixture
def conn():
    from signup import init_db

    c = sqlite3.connect(":memory:")
    init_db(c)
    return c


@pytest.fixture
def register():
    from signup import register as _register

    return _register
