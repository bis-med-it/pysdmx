from datetime import datetime, timedelta, timezone
from decimal import Decimal
from fractions import Fraction

import msgspec
import pytest

from pysdmx.errors import Invalid
from pysdmx.model import Facets


def test_basic_instantiation():
    f1 = Facets(min_length=2)
    f2 = Facets(max_length=1)

    assert f1.min_length == 2
    assert f1.max_length is None
    assert f1.min_value is None
    assert f1.max_value is None
    assert f1.start_value is None
    assert f1.end_value is None
    assert f1.interval is None
    assert f1.time_interval is None
    assert f1.decimals is None
    assert f1.pattern is None
    assert f1.start_time is None
    assert f1.end_time is None
    assert f1.is_sequence is False
    assert f2.min_length is None
    assert f2.max_length == 1


def test_immutable():
    f = Facets(min_length=2)
    with pytest.raises(AttributeError):
        f.max_length = 3


def test_equal():
    f1 = Facets(min_length=2)
    f2 = Facets(min_length=2)

    assert f1 == f2


def test_not_equal():
    f1 = Facets(min_length=2)
    f2 = Facets(max_length=2)

    assert f1 != f2


def test_tostr():
    f1 = Facets(min_length=2, max_length=3)

    s = str(f1)

    assert s == "min_length: 2, max_length: 3"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (
            "2000-01-01T12:30:00.5+02:00",
            datetime(
                2000,
                1,
                1,
                12,
                30,
                0,
                500000,
                tzinfo=timezone(timedelta(hours=2)),
            ),
        ),
        ("2000-01-01", datetime(2000, 1, 1, tzinfo=timezone.utc)),
        (
            "2000-01-01 12:30:00-0530",
            datetime(
                2000,
                1,
                1,
                12,
                30,
                tzinfo=timezone(-timedelta(hours=5, minutes=30)),
            ),
        ),
        ("2000-01-01t00:00:00z", datetime(2000, 1, 1, tzinfo=timezone.utc)),
        ("2000-W01", "2000-W01"),
    ],
)
def test_time_facets_are_datetimes_when_possible(value, expected):
    f = Facets(start_time=value, end_time=value)

    assert f.start_time == expected
    assert f.end_time == expected


def test_time_facets_without_timezone_are_utc():
    aware = datetime(2000, 1, 1, tzinfo=timezone(timedelta(hours=2)))

    f = Facets(start_time=datetime(2000, 1, 1), end_time=aware)

    assert f.start_time == datetime(2000, 1, 1, tzinfo=timezone.utc)
    assert f.end_time is aware


@pytest.mark.parametrize(
    "value", ["not a date", "2000-13-01", "2000-Q5", "2000-01-01T00:00"]
)
def test_time_facets_must_be_standard_time_periods(value):
    with pytest.raises(Invalid, match="not an SDMX standard time period"):
        Facets(start_time=value)


def test_number_facets_are_integers_or_floats():
    f = Facets(min_value=Decimal("1.5"), max_value=Fraction(5, 2))

    assert type(f.min_value) is float
    assert f.min_value == 1.5
    assert type(f.max_value) is float
    assert f.max_value == 2.5


@pytest.mark.parametrize("fmt", [msgspec.json, msgspec.msgpack])
def test_time_facets_serialization(fmt):
    f1 = Facets(start_time=datetime(2000, 1, 1, tzinfo=timezone.utc))
    f2 = Facets(start_time="1950", end_time="2000-Q1")
    f3 = Facets(start_time=datetime(2000, 1, 1))

    for f in (f1, f2, f3):
        assert fmt.decode(fmt.encode(f), type=Facets) == f


@pytest.mark.parametrize(
    ("facet", "value", "expected"),
    [
        ("min_length", "1", "an integer, not str"),
        ("max_length", 1.5, "an integer, not float"),
        ("decimals", True, "an integer, not bool"),
        ("min_value", "1.5", "a number, not str"),
        ("interval", False, "a number, not bool"),
        ("time_interval", 1, "a string, not int"),
        ("pattern", 1, "a string, not int"),
        ("start_time", 123, "a datetime or a string, not int"),
        ("end_time", 123, "a datetime or a string, not int"),
        ("is_sequence", "false", "a boolean, not str"),
        ("is_multilingual", None, "a boolean, not NoneType"),
    ],
)
def test_facets_must_have_the_expected_type(facet, value, expected):
    with pytest.raises(Invalid, match=f"{facet} must be {expected}"):
        Facets(**{facet: value})
