"""Helpers of the SDMX-ML 2.0 data writers."""

from pathlib import Path
from typing import (
    Any,
    Dict,
    List,
    NamedTuple,
    Optional,
    Sequence,
    Union,
    cast,
)

import pandas as pd

from pysdmx.errors import Invalid
from pysdmx.io.pd import PandasDataset
from pysdmx.io.xml.__data20_aux import TIME_PERIOD
from pysdmx.io.xml.__parse_xml import SCHEMA_ROOT_20
from pysdmx.io.xml.__write_aux import (
    ABBR_MSG,
    __escape_xml_attribute,
    __escape_xml_text,
    format_datetime,
)
from pysdmx.io.xml.__write_data_aux import (
    _should_skip_xml_value,
    check_content_dataset,
    check_dimension_at_observation,
    stringify_dataset,
)
from pysdmx.model import Organisation, Reference, Schema
from pysdmx.model.message import Header
from pysdmx.toolkit.pd._data_utils import get_codes
from pysdmx.util import parse_urn
from pysdmx.util._model_utils import concept_id


class SeriesParts(NamedTuple):
    """The data of a dataset, split as a 2.0 message gives it.

    The columns, codes and data set attributes are named by the concepts
    of their components.
    """

    data: pd.DataFrame
    series_codes: List[str]
    series_att_codes: List[str]
    obs_codes: List[str]
    obs_att_codes: List[str]
    group_codes: List[Dict[str, Any]]
    attributes: Dict[str, Any]


def single_dataset(
    datasets: Sequence[PandasDataset],
    dimension_at_observation: Optional[Union[str, Dict[str, str]]],
) -> PandasDataset:
    """Returns the dataset to write in an SDMX-ML 2.0 data message.

    Args:
        datasets: The datasets to write.
        dimension_at_observation: The dimension at the observation level,
            for all the datasets or by short URN.

    Returns:
        The dataset, validated against its Schema.

    Raises:
        Invalid: If there is not exactly one dataset, if the dimension at
            the observation level is not TIME_PERIOD, or if the dataset
            does not match its Schema.
    """
    if len(datasets) != 1:
        raise Invalid(
            "Unsupported number of datasets",
            "An SDMX-ML 2.0 data message holds a single dataset.",
        )
    dimensions = (
        [dimension_at_observation]
        if isinstance(dimension_at_observation, str)
        else list((dimension_at_observation or {}).values())
    )
    if any(dimension != TIME_PERIOD for dimension in dimensions):
        raise Invalid(
            "Unsupported dimension at observation",
            f"SDMX-ML 2.0 data messages have {TIME_PERIOD} at the "
            "observation level.",
        )
    check_content_dataset(datasets)
    (dataset,) = datasets
    # The dataset must match its Schema, which has a TIME_PERIOD dimension
    check_dimension_at_observation({dataset.short_urn: dataset}, TIME_PERIOD)
    return dataset


def concept_names(schema: Schema) -> Dict[str, str]:
    """Returns the concept id of each component, by component id.

    Raises:
        Invalid: If two components have the same concept, as SDMX-ML 2.0
            could not tell their values apart.
    """
    names: Dict[str, str] = {}
    components: Dict[str, str] = {}
    for component in schema.components:
        name = concept_id(component)
        if name in components:
            raise Invalid(
                "Shared concept",
                f"Components {components[name]} and {component.id} have the "
                f"same concept {name}, which names both in SDMX-ML 2.0.",
            )
        components[name] = component.id
        names[component.id] = name
    return names


def series_parts(dataset: PandasDataset) -> SeriesParts:
    """Splits the data of a dataset into series, groups and observations.

    The components are split as in the SDMX-ML 2.1 time series messages,
    then named by their concepts.
    """
    schema = cast(Schema, dataset.structure)
    stringify_dataset(dataset)
    series, obs, groups = get_codes(TIME_PERIOD, schema, dataset.data)
    names = concept_names(schema)
    attributes = {attribute.id for attribute in schema.components.attributes}

    def rename(codes: Sequence[str], attribute: bool) -> List[str]:
        return [
            names[code] for code in codes if (code in attributes) is attribute
        ]

    # A shallow copy is renamed: the dataset keeps its columns
    data = dataset.data.copy(deep=False)
    data.columns = [names.get(column, column) for column in data.columns]
    return SeriesParts(
        data=data,
        series_codes=rename(series, False),
        series_att_codes=rename(series, True),
        obs_codes=rename(obs, False),
        obs_att_codes=rename(obs, True),
        group_codes=[
            {
                "group_id": group["group_id"],
                "attribute": names[group["attribute"]],
                "dimensions": [names[code] for code in group["dimensions"]],
            }
            for group in groups
        ],
        attributes={
            names.get(name, name): value
            for name, value in dataset.attributes.items()
            if not _should_skip_xml_value(value)
        },
    )


def dsd_reference(dataset: PandasDataset) -> Optional[Reference]:
    """Returns the DSD of a dataset, if its Schema gives it.

    A Schema of a dataflow or a provision agreement gives its DSD when its
    artefacts have the URN of the DSD, as those of get_datasets and the FMR.
    """
    schema = cast(Schema, dataset.structure)
    if schema.context == "datastructure":
        return Reference(
            sdmx_type="DataStructure",
            agency=schema.agency,
            id=schema.id,
            version=schema.version,
        )
    return next(
        (
            cast(Reference, reference)
            for reference in map(parse_urn, schema.artefacts)
            if reference.sdmx_type == "DataStructure"
        ),
        None,
    )


def dataflow_attributes(dataset: PandasDataset) -> str:
    """Returns the DataSet attributes giving the dataflow, if any."""
    schema = cast(Schema, dataset.structure)
    if schema.context != "dataflow":
        return ""
    return (
        f'dataflowAgencyID="{__escape_xml_attribute(schema.agency)}" '
        f'dataflowID="{__escape_xml_attribute(schema.id)}" '
    )


def message_20(
    message: str,
    namespaces: str,
    header: Optional[Header],
    dsd: Optional[Reference],
    dataset: str,
    prettyprint: bool,
    output_path: Optional[Union[str, Path]],
) -> Optional[str]:
    """Returns an SDMX-ML 2.0 data message, or writes it to the output path.

    Args:
        message: The name of the message element.
        namespaces: The declarations of other namespaces, each followed by
            a space.
        header: The Header (generated if None).
        dsd: The DSD of the dataset, if known.
        dataset: The DataSet element.
        prettyprint: Prettyprint or not.
        output_path: The path to write the message to, if any.

    Returns:
        The message if there is no output path, None otherwise.
    """
    nl = "\n" if prettyprint else ""
    outfile = (
        f'<?xml version="1.0" encoding="UTF-8"?>{nl}'
        f'<{ABBR_MSG}:{message} xmlns:{ABBR_MSG}="{SCHEMA_ROOT_20}message" '
        f"{namespaces}"
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        f'xsi:schemaLocation="{SCHEMA_ROOT_20}message '
        'https://registry.sdmx.org/schemas/v2_0/SDMXMessage.xsd">'
        f"{__header_20(header or Header(), dsd, prettyprint)}"
        f"{dataset}{nl}</{ABBR_MSG}:{message}>"
    )
    if not output_path:
        return outfile
    with open(output_path, "w", encoding="UTF-8", errors="replace") as f:
        f.write(outfile)
    return None


def __header_20(
    header: Header, dsd: Optional[Reference], prettyprint: bool
) -> str:
    """Returns the Header of an SDMX-ML 2.0 data message.

    The DSD of the dataset is given as KeyFamilyRef and KeyFamilyAgency.
    """
    nl = "\n" if prettyprint else ""
    child1 = "\t" if prettyprint else ""
    child2 = "\t\t" if prettyprint else ""
    child3 = "\t\t\t" if prettyprint else ""

    def value(element: str, text: Optional[str]) -> str:
        if not text:
            return ""
        return (
            f"{nl}{child2}<{ABBR_MSG}:{element}>{__escape_xml_text(text)}"
            f"</{ABBR_MSG}:{element}>"
        )

    def party(element: str, organisation: Organisation) -> str:
        start = (
            f"{nl}{child2}<{ABBR_MSG}:{element} "
            f'id="{__escape_xml_attribute(organisation.id)}"'
        )
        if organisation.name is None:
            return f"{start}/>"
        return (
            f'{start}>{nl}{child3}<{ABBR_MSG}:Name xml:lang="en">'
            f"{__escape_xml_text(organisation.name)}</{ABBR_MSG}:Name>"
            f"{nl}{child2}</{ABBR_MSG}:{element}>"
        )

    action = header.dataset_action
    return (
        f"{nl}{child1}<{ABBR_MSG}:Header>"
        f"{value('ID', header.id)}"
        f"{value('Test', str(header.test).lower())}"
        f"{value('Prepared', format_datetime(header.prepared))}"
        f"{party('Sender', header.sender)}"
        f"{''.join(party('Receiver', r) for r in header.receiver)}"
        f"{value('KeyFamilyRef', dsd.id if dsd else None)}"
        f"{value('KeyFamilyAgency', dsd.agency if dsd else None)}"
        f"{value('DataSetID', header.dataset_id)}"
        f"{value('DataSetAction', action.value if action else None)}"
        f"{value('Source', header.source)}"
        f"{nl}{child1}</{ABBR_MSG}:Header>"
    )
