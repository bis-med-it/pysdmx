"""SDMX-ML 2.0 Compact data reader module."""

from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, cast

from lxml import etree

from pysdmx.io.pd import PandasDataset
from pysdmx.io.xml.__data20_aux import dataset_attributes_20, structure_20
from pysdmx.io.xml.__data_stream import Columns, Names, read_data
from pysdmx.io.xml.__ss_aux_reader import Row, _merge_groups
from pysdmx.io.xml.__tokens import COMPACT, DATASET
from pysdmx.model.dataset import ActionType


def _plain(attributes: Dict[str, str]) -> Row:
    """Returns the attributes without a prefix (not xsi:schemaLocation)."""
    return {
        name: value for name, value in attributes.items() if ":" not in name
    }


class _CompactDataSet:
    """Reads the elements of a Compact DataSet.

    A group is an element named Group or after the id of the group, whose
    attributes are the values of its dimensions and attributes. A Series
    in a group gets the attributes of the group as well.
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
        self.__rows = Columns(None)
        self.__groups: List[Row] = []
        self.__keys: Row = {}
        self.__series_has_obs = False

    def series_start(self, series: etree._Element) -> None:
        names = self.__names
        self.__keys = dict(names.attributes(series))
        self.__series_has_obs = False
        parent = cast(etree._Element, series.getparent())
        if names[parent.tag] != DATASET:
            # The group may not give all its dimensions: the key of the
            # series matches the series alone
            self.__groups.append(
                {**self.__keys, **_plain(names.attributes(parent))}
            )

    def series_end(self, series: etree._Element) -> None:
        if not self.__series_has_obs:
            self.__rows.add(self.__keys)
        self.__keys = {}

    def obs(self, obs: etree._Element, in_series: bool) -> None:
        self.__series_has_obs = True
        self.__rows.add({**self.__keys, **self.__names.attributes(obs)})

    def group(self, group: etree._Element) -> None:
        self.__groups.append(_plain(self.__names.attributes(group)))

    def finish(self, dataset: etree._Element) -> PandasDataset:
        # The groups named after their id are left in the DataSet
        self.__groups.extend(
            _plain(self.__names.attributes(child)) for child in dataset
        )
        df = self.__rows.frame()
        if self.__groups:
            df = _merge_groups(df, self.__groups)
        structure = self.__structure
        return PandasDataset(
            structure=f"{structure['structure_type']}="
            f"{structure['unique_id']}",
            attributes=dataset_attributes_20(self.__attributes),
            data=df,
            action=ActionType(self.__attributes.get("action", "Information")),
        )


def read_stream(
    chunks: Iterable[str], validate: bool = True
) -> Tuple[Optional[Dict[str, Any]], List[PandasDataset]]:
    """Reads an SDMX-ML 2.0 Compact data message in chunks.

    The message is read in a single pass, which also validates its Header:
    the DataSet is validated by the schema of its DSD, which is not known.

    Args:
        chunks: The text of the message, in chunks.
        validate: If True, the XML data will be validated against the XSD.

    Returns:
        The Header of the message, as xmltodict parses it, and the
        datasets.

    Raises:
        Invalid: If the message is not valid SDMX-ML 2.0 Compact data, or
            if a DataSet does not reference its structure.
    """
    return read_data(
        chunks,
        validate,
        (COMPACT,),
        "This SDMX document is not an SDMX-ML 2.0 Compact data message.",
        _CompactDataSet,
        structure=structure_20,
    )


def read(input_str: str, validate: bool = True) -> Sequence[PandasDataset]:
    """Reads an SDMX-ML 2.0 Compact data message.

    Args:
        input_str: SDMX-ML data to read.
        validate: If True, the XML data will be validated against the XSD.

    Returns:
        The datasets.
    """
    return read_stream([input_str], validate)[1]
