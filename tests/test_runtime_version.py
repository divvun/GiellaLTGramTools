from datetime import date

import pytest

from giellaltgramtools.runtime_version import RuntimeVersionError, parse_runtime_date


def test_parse_runtime_date():
    assert parse_runtime_date(
        "Divvun Runtime v0.4.0 (2026-12-14, d5ee8bc)\n"
    ) == date(2026, 12, 14)


def test_parse_runtime_date_without_date():
    with pytest.raises(RuntimeVersionError):
        parse_runtime_date("Divvun Runtime v0.4.0")
