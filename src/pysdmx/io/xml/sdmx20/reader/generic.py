"""SDMX-ML 2.0 Generic data reader module."""

from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, cast

from lxml import etree

from pysdmx.io.pd import PandasDataset
from pysdmx.io.xml.__data20_aux import TIME_PERIOD, structure_20
from pysdmx.io.xml.__data_stream import Columns, Names, read_data
from pysdmx.io.xml.__ss_aux_reader import Row, _merge_groups
from pysdmx.io.xml.__tokens import (
    ATTRIBUTES,
    GENERIC,
    GROUP,
    GROUP_KEY,
    OBS_VALUE_ID,
    OBS_VALUE_XML_TAG,
    SERIES_KEY,
    TIME,
)
from pysdmx.model.dataset import ActionType


# The elements are typed Any: lxml returns str attribute values for a str
# input, while its stubs type them as str or bytes
def _children(element: etree._Element, names: Names) -> Dict[str, Any]:
    return {names[child.tag]: child for child in element}


def _values(children: Dict[str, Any], name: str, row: Row) -> None:
    """Adds the concept and value of each Value of a child, if present."""
    for value in children.get(name, ()):
        attributes = value.attrib
        row[attributes["concept"]] = attributes["value"]


class _GenericDataSet20:
    """Reads the elements of an SDMX-ML 2.0 Generic DataSet.

    A Group gives the values of its GroupKey and its Attributes. A Series
    in a Group gets the attributes of the Group as well, even when the
    Group has no GroupKey.
    """

    def __init__(
        self,
        attributes: Dict[str, str],
        structure: Dict[str, Any],
        names: Names,
    ) -> None:
        self.__attributes = attributes
        self.__structure = structure
        self.__names = names
        self.__rows = Columns("")
        self.__groups: List[Row] = []
        self.__keys: Optional[Row] = None

    def series_start(self, series: etree._Element) -> None:
        self.__keys = None

    def series_end(self, series: etree._Element) -> None:
        if self.__keys is None:
            # A Series without Obs
            self.__rows.add(self.__series_keys(series))

    def obs(self, obs: etree._Element, in_series: bool) -> None:
        if self.__keys is None:
            series = cast(etree._Element, obs.getparent())
            self.__keys = self.__series_keys(series)
        children = _children(obs, self.__names)
        row = dict(self.__keys)
        row[TIME_PERIOD] = children[TIME].text
        value = children.get(OBS_VALUE_XML_TAG)
        row[OBS_VALUE_ID] = value.attrib["value"] if value is not None else ""
        _values(children, ATTRIBUTES, row)
        self.__rows.add(row)

    def group(self, group: etree._Element) -> None:
        children = _children(group, self.__names)
        row: Row = {}
        _values(children, GROUP_KEY, row)
        _values(children, ATTRIBUTES, row)
        self.__groups.append(row)

    def finish(self, dataset: etree._Element) -> PandasDataset:
        attributes: Row = {}
        _values(_children(dataset, self.__names), ATTRIBUTES, attributes)
        df = self.__rows.frame()
        if self.__groups:
            df = _merge_groups(df, self.__groups)
        structure = self.__structure
        return PandasDataset(
            structure=f"{structure['structure_type']}="
            f"{structure['unique_id']}",
            attributes=attributes,
            data=df,
            action=ActionType(self.__attributes.get("action", "Information")),
        )

    def __series_keys(self, series: etree._Element) -> Row:
        """Returns the SeriesKey and Attributes values of a Series.

        The GroupKey and Attributes of its Group, if any, are parsed, as
        they come before the Series: the Group gives one more group row,
        whose key is the SeriesKey.
        """
        names = self.__names
        children = _children(series, names)
        keys: Row = {}
        _values(children, SERIES_KEY, keys)
        parent = cast(etree._Element, series.getparent())
        if names[parent.tag] == GROUP:
            group = _children(parent, names)
            row = dict(keys)
            _values(group, GROUP_KEY, row)
            _values(group, ATTRIBUTES, row)
            self.__groups.append(row)
        _values(children, ATTRIBUTES, keys)
        return keys


def read_stream(
    chunks: Iterable[str], validate: bool = True
) -> Tuple[Optional[Dict[str, Any]], List[PandasDataset]]:
    """Reads an SDMX-ML 2.0 Generic data message in chunks.

    The message is read in a single pass, which also validates it.

    Args:
        chunks: The text of the message, in chunks.
        validate: If True, the XML data will be validated against the XSD.

    Returns:
        The Header of the message, as xmltodict parses it, and the
        datasets.

    Raises:
        Invalid: If the message is not valid SDMX-ML 2.0 Generic data, or
            if a DataSet does not reference its structure.
    """
    return read_data(
        chunks,
        validate,
        (GENERIC,),
        "This SDMX document is not an SDMX-ML 2.0 Generic data message.",
        _GenericDataSet20,
        structure=structure_20,
    )


def read(input_str: str, validate: bool = True) -> Sequence[PandasDataset]:
    """Reads an SDMX-ML 2.0 Generic data message.

    Args:
        input_str: SDMX-ML data to read.
        validate: If True, the XML data will be validated against the XSD.

    Returns:
        The datasets.
    """
    return read_stream([input_str], validate)[1]
