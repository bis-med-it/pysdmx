"""SDMX-EDI (GESMES/TS) data reader.

SDMX-EDI is defined in Section 4 of SDMX 2.0 and 2.1, the same in both.
Only data messages are read.
"""

from datetime import datetime, timezone
from itertools import chain
from typing import Callable, Dict, Iterable, List, Optional, Tuple

import pandas as pd

from pysdmx.errors import NotImplemented
from pysdmx.io.edi.__periods import PERIOD_LENGTHS, observations, periods
from pysdmx.io.edi.__syntax import segments
from pysdmx.io.pd import PandasDataset
from pysdmx.model import Organisation
from pysdmx.model.dataset import ActionType
from pysdmx.model.message import Header

Segment = List[List[str]]

# The components of an observation, in their order
_OBSERVATION = ("OBS_VALUE", "OBS_STATUS", "OBS_CONF", "OBS_PRE_BREAK")


def _value(segment: Segment, element: int, component: int = 0) -> str:
    """Returns a component of a segment, or "" if the segment lacks it."""
    try:
        return segment[element][component]
    except IndexError:
        return ""


def _split(
    components: List[str],
) -> Tuple[List[str], str, str, List[str]]:
    """Splits the composite of a data ARR segment.

    The number of dimensions is not in the message, so the time format
    is the first component that is a time format code, after a period
    of the length of that format.

    Returns:
        The key, the period, the time format and the first observation.
        Without a time format, as when a series is deleted, the key is
        the whole composite.
    """
    for i in range(1, len(components)):
        period, code = components[i - 1], components[i]
        if PERIOD_LENGTHS.get(code) == len(period) and period.isdigit():
            return components[: i - 1], period, code, components[i + 1 :]
    return components, "", "", []


def _in_group(group: List[str], series: str) -> bool:
    """Whether a series is in a group, whose empty values match any."""
    values = series.split(".")
    return len(values) == len(group) and all(
        not g or g == v for g, v in zip(group, values)
    )


def _header(segment: Segment) -> Header:
    """Returns the header of the message, from the UNB segment."""
    # The date and time have no time zone, so they are taken as UTC
    prepared = datetime.strptime(
        _value(segment, 4) + _value(segment, 4, 1), "%y%m%d%H%M"
    ).replace(tzinfo=timezone.utc)
    return Header(
        id=_value(segment, 5),
        test=_value(segment, 11) == "1",
        prepared=prepared,
        sender=Organisation(id=_value(segment, 2)),
        receiver=[Organisation(id=_value(segment, 3))],
    )


class _Message:
    """A data message, read segment by segment."""

    def __init__(self) -> None:
        self.__agency = ""
        self.__key_family = ""
        self.__action = ActionType.Replace
        self.__missing = "-"
        self.__rows: List[Dict[str, str]] = []
        self.__dataset_attributes: Dict[str, str] = {}
        # The rows of each series and of each observation, once the
        # attributes are read
        self.__series: Dict[str, List[Dict[str, str]]] = {}
        self.__observations: Dict[Tuple[str, str], Dict[str, str]] = {}
        # The level, the rows (or data set) and the id of the attribute
        # that the attribute segments are for
        self.__level = ""
        self.__targets: List[Dict[str, str]] = []
        self.__id = ""
        self.__read: Dict[str, Callable[[Segment], None]] = {
            "BGM": self.__bgm,
            "NAD": self.__nad,
            "STS": self.__sts,
            "IDE": self.__ide,
            "GIS": self.__gis,
            "ARR": self.__arr,
            "FNS": self.__fns,
        }

    def read(self, segment: Segment) -> None:
        """Reads a segment of the message."""
        read = self.__read.get(segment[0][0])
        if read is not None:
            read(segment)

    def dataset(self) -> PandasDataset:
        """Returns the data set of the message."""
        return PandasDataset(
            structure=f"DataStructure={self.__agency}:{self.__key_family}(~)",
            data=pd.DataFrame(self.__rows),
            attributes=self.__dataset_attributes,
            action=self.__action,
        )

    def __bgm(self, segment: Segment) -> None:
        name = _value(segment, 1)
        if name != "74":
            raise NotImplemented(
                "Unsupported SDMX-EDI message",
                "Only data messages (BGM+74) can be read, not structure "
                f"definitions or data set lists (BGM+{name}).",
            )

    def __nad(self, segment: Segment) -> None:
        # The maintenance agency of the key family (and its code lists)
        if _value(segment, 1) == "Z02":
            self.__agency = _value(segment, 2)

    def __sts(self, segment: Segment) -> None:
        delete = _value(segment, 2) == "6"
        self.__action = ActionType.Delete if delete else ActionType.Replace

    def __ide(self, segment: Segment) -> None:
        if _value(segment, 1) == "5":
            self.__key_family = _value(segment, 2)

    def __gis(self, segment: Segment) -> None:
        # The symbol of the missing values
        if _value(segment, 1) == "1":
            self.__missing = _value(segment, 1, 3)

    def __fns(self, segment: Segment) -> None:
        # The attribute section, which follows all the data
        for row in self.__rows:
            self.__index(row)
        self.__read = {
            "REL": self.__rel,
            "ARR": self.__attachment,
            "IDE": self.__attribute,
            "CDV": self.__code,
            "FTX": self.__text,
        }

    def __index(self, row: Dict[str, str]) -> None:
        series = row["SERIES_KEY"]
        self.__series.setdefault(series, []).append(row)
        if "TIME_PERIOD" in row:
            self.__observations[series, row["TIME_PERIOD"]] = row

    def __add(self, row: Dict[str, str]) -> Dict[str, str]:
        # A row for attributes of a series or observation without data
        self.__rows.append(row)
        self.__index(row)
        return row

    def __rel(self, segment: Segment) -> None:
        # 1 for the data set, 4 for series or groups, 5 for observations
        self.__level = _value(segment, 2)

    def __attachment(self, segment: Segment) -> None:
        if self.__level == "1":
            self.__targets = [self.__dataset_attributes]
        elif self.__level == "5":
            *key, period, code = segment[2]
            series = ".".join(key)
            self.__targets = [
                self.__observations.get((series, p))
                or self.__add({"SERIES_KEY": series, "TIME_PERIOD": p})
                for p in periods(period, code)
            ]
        else:
            self.__targets = self.__group(segment[2])

    def __group(self, key: List[str]) -> List[Dict[str, str]]:
        # The rows of a series, or of the series of a group, whose key
        # has empty values for the dimensions it does not fix
        series = ".".join(key)
        if "" in key:
            rows = [
                row
                for name, rows in self.__series.items()
                if _in_group(key, name)
                for row in rows
            ]
        else:
            rows = self.__series.get(series, [])
        return rows or [self.__add({"SERIES_KEY": series})]

    def __attribute(self, segment: Segment) -> None:
        # Without a value after it, as in a delete message, it is empty
        self.__id = _value(segment, 2)
        for target in self.__targets:
            target[self.__id] = ""

    def __code(self, segment: Segment) -> None:
        for target in self.__targets:
            target[self.__id] = _value(segment, 1)

    def __text(self, segment: Segment) -> None:
        # A text may be split in components, and in several FTX segments,
        # anywhere, even within a word, so they are joined as they are
        text = "".join(chain.from_iterable(segment[4:5]))
        for target in self.__targets:
            target[self.__id] = target.get(self.__id, "") + text

    def __arr(self, segment: Segment) -> None:
        if _value(segment, 1) == "0":
            # The whole data set, in a delete message
            return
        key, period, code, first = _split(segment[2])
        series = ".".join(key)
        if not code:
            # A series, or a group of them, in a delete message
            self.__rows.append({"SERIES_KEY": series})
            return
        if not first:
            # Periods without observations, in a delete message
            self.__rows.extend(
                {"SERIES_KEY": series, "TIME_PERIOD": p}
                for p in periods(period, code)
            )
            return
        elements = [first, *segment[3:]]
        for time_period, element in observations(period, code, elements):
            row = {"SERIES_KEY": series, "TIME_PERIOD": time_period}
            row.update(
                (name, "NaN" if value == self.__missing else value)
                for name, value in zip(_OBSERVATION, element)
                if value
            )
            self.__rows.append(row)


def read_stream(
    chunks: Iterable[str],
) -> Tuple[Optional[Header], List[PandasDataset]]:
    """Reads the data messages of an SDMX-EDI interchange.

    The interchange is read as its chunks come, without holding it whole.
    Each data message is returned as a data set:

    - Its structure is the latest version (``~``) of its key family, as
      the message has no version, e.g. ``DataStructure=BIS:BIS_CBPOL(~)``.
    - Its action is ``Replace`` (``STS+3+7``) or ``Delete`` (``STS+3+6``).
    - The key of each series is in the ``SERIES_KEY`` column, its values
      joined by ``.`` (``M:CH`` is ``M.CH``), as the message does not
      name the dimensions. A ``PandasDataset`` with a ``Schema`` turns
      it into the columns of the dimensions.
    - The observations are in the ``TIME_PERIOD``, ``OBS_VALUE``,
      ``OBS_STATUS``, ``OBS_CONF`` and ``OBS_PRE_BREAK`` columns, the
      periods in their SDMX form (e.g. ``2026-01``). A missing value
      (``-``) is ``NaN``, and an observation not reported has no row.
    - The attributes of the data set are in its ``attributes``, and the
      others in columns, on the rows of their series or observation. An
      attribute of a group, whose key leaves some values empty, is on
      the rows of every series with its other values. An attribute of a
      series or observation without data has a row of its own.
    - In a delete message, a row without ``TIME_PERIOD`` deletes a
      series (or the group of those with the same values for the other
      dimensions, when a value of the key is empty), and the attributes
      to delete have an empty value.

    Args:
        chunks: The text of the interchange, in chunks.

    Returns:
        The header of the interchange, from its UNB segment, and the data
        sets of its messages.

    Raises:
        NotImplemented: If a message is not a data message, but holds
            structure definitions (``BGM+73``) or a data set list
            (``BGM+DSL``).
        Invalid: If a range of periods does not have one observation per
            period, or a period is not valid.
    """
    header = None
    datasets = []
    message = _Message()
    for segment in segments(chunks):
        tag = segment[0][0]
        if tag == "UNB":
            header = _header(segment)
        elif tag == "UNH":
            message = _Message()
        elif tag == "UNT":
            datasets.append(message.dataset())
        else:
            message.read(segment)
    return header, datasets
