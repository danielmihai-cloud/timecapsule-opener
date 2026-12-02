import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("DB_HOST", "x")

import lambda_function as f  # noqa: E402


class FakeConnection:
    def __init__(self, rows):
        self.rows = rows

    def run(self, sql):
        return self.rows


def test_returns_opened_capsules():
    f._connection = FakeConnection([[1, 7, "Hello", "a@example.com"]])
    result = f.lambda_handler({}, None)
    assert result["count"] == 1
    assert result["capsules"][0] == {"capsuleId": 1, "userId": 7, "title": "Hello", "recipient": "a@example.com"}


def test_nothing_to_open():
    f._connection = FakeConnection([])
    assert f.lambda_handler({}, None)["count"] == 0
