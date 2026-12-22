"""The time formats of SDMX-EDI, as SDMX reporting periods."""

from datetime import date, time
from typing import Dict, List, Tuple

from pysdmx.errors import Invalid

# The time formats, with the length of their periods. A range (7xx) is
# its first and last periods, written one after the other.
PERIOD_LENGTHS: Dict[str, int] = {
    "102": 8,  # CCYYMMDD
    "203": 12,  # CCYYMMDDhhmm
    "602": 4,  # CCYY
    "604": 5,  # CCYYS
    "608": 5,  # CCYYQ
    "610": 6,  # CCYYMM
    "616": 6,  # CCYYWW
    "702": 8,
    "704": 10,
    "708": 10,
    "710": 12,
    "711": 16,
    "716": 12,
}
# The time format of the periods of each range
_RANGES = {
    "702": "602",
    "704": "604",
    "708": "608",
    "710": "610",
    "711": "102",
    "716": "616",
}
# The periods per year of the yearly formats, and their SDMX form
_PER_YEAR = {"602": 1, "604": 2, "608": 4, "610": 12}
_LABELS = {
    "602": "{year}",
    "604": "{year}-S{number}",
    "608": "{year}-Q{number}",
    "610": "{year}-{number:02d}",
}


def _ordinal(period: str, code: str) -> int:
    """Returns the position of a period among those of its time format."""
    if code in _PER_YEAR:
        year, number = int(period[:4]), int(period[4:] or 1)
        if not 1 <= number <= _PER_YEAR[code]:
            raise ValueError(period)
        return year * _PER_YEAR[code] + number - 1
    if code == "616":
        # Weeks are those of ISO 8601, from their Monday
        week = date.fromisocalendar(int(period[:4]), int(period[4:]), 1)
        return week.toordinal()
    return _date(period).toordinal()


def _date(period: str) -> date:
    """Returns the day of a period in the CCYYMMDD form."""
    return date(int(period[:4]), int(period[4:6]), int(period[6:8]))


def _label(ordinal: int, code: str) -> str:
    """Returns the SDMX form of the period at a position."""
    if code in _PER_YEAR:
        year, number = divmod(ordinal, _PER_YEAR[code])
        return _LABELS[code].format(year=year, number=number + 1)
    day = date.fromordinal(ordinal)
    if code == "616":
        year, week, _ = day.isocalendar()
        return f"{year}-W{week:02d}"
    return day.isoformat()


def periods(value: str, code: str) -> List[str]:
    """Returns the SDMX periods of a period or of a range of periods.

    Args:
        value: The period, or the range of periods, as in the message.
        code: Its time format (e.g. ``610`` for a month, ``710`` for a
            range of months).

    Returns:
        The periods in their SDMX form (e.g. ``2026-01``, ``2026-Q1``),
        from the first to the last one of a range.

    Raises:
        Invalid: If the value is not a period of its time format.
    """
    try:
        if code == "203":
            # A minute of a day, without time zone
            minute = time(int(value[8:10]), int(value[10:12]))
            return [f"{_date(value).isoformat()}T{minute.isoformat()}"]
        single = _RANGES.get(code)
        if single is None:
            return [_label(_ordinal(value, code), code)]
        half = len(value) // 2
        first = _ordinal(value[:half], single)
        last = _ordinal(value[half:], single)
        step = 7 if single == "616" else 1
        return [_label(n, single) for n in range(first, last + 1, step)]
    except ValueError:
        raise Invalid(
            "Invalid SDMX-EDI period",
            f"{value} is not a period of the time format {code}.",
        ) from None


def _nsi_days(value: str) -> List[Tuple[str, bool]]:
    """Returns the slots of a daily range as the NSI web service lays it.

    Each month has 31 slots, so a month that lacks some of these days has
    slots without a day (e.g. 29 to 31 February 2026), and whether the
    day exists is returned with each one.
    """
    year, month, day = int(value[:4]), int(value[4:6]), int(value[6:8])
    last = (int(value[8:12]), int(value[12:14]), int(value[14:16]))
    slots = []
    while (year, month, day) <= last:
        name = f"{year:04d}-{month:02d}-{day:02d}"
        try:
            date(year, month, day)
            slots.append((name, True))
        except ValueError:
            slots.append((name, False))
        day += 1
        if day > 31:
            year, month, day = year + month // 12, month % 12 + 1, 1
    return slots


def observations(
    value: str, code: str, elements: List[List[str]]
) -> List[Tuple[str, List[str]]]:
    """Pairs the observations of a range with their periods.

    Each observation has the period of its slot. The NSI web service
    gives each month of a daily range 31 slots, and this layout is
    accepted when the slots of the days a month lacks are empty.

    Args:
        value: The period, or the range of periods, as in the message.
        code: Its time format.
        elements: The data elements of the observations, one per slot.
            An empty one is an observation not reported.

    Returns:
        The period and the data element of each observation reported.

    Raises:
        Invalid: If the number of observations is not the number of
            periods, or if there is an observation for a day that does
            not exist.
    """
    found = periods(value, code)
    if len(found) == len(elements):
        slots = [(period, True) for period in found]
    elif code == "711" and len(nsi := _nsi_days(value)) == len(elements):
        slots = nsi
    else:
        raise Invalid(
            "Invalid SDMX-EDI time range",
            f"The range {value} ({code}) has {len(found)} periods, "
            f"but {len(elements)} observations.",
        )
    pairs = []
    for (period, exists), element in zip(slots, elements):
        if not any(element):
            continue
        if not exists:
            raise Invalid(
                "Invalid SDMX-EDI time range",
                f"{period} is not a day, but the range {value} ({code}) "
                "has an observation for it.",
            )
        pairs.append((period, element))
    return pairs
