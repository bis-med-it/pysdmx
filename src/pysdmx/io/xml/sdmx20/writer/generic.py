"""Module for writing SDMX-ML 2.0 Generic data messages."""

from pathlib import Path
from typing import Dict, Optional, Sequence, Union

from pysdmx.io.pd import PandasDataset
from pysdmx.io.xml.__parse_xml import SCHEMA_ROOT_20
from pysdmx.io.xml.__write_20_aux import (
    dataflow_attributes,
    dsd_reference,
    header_20,
    output_20,
    root_20,
    series_parts,
    single_dataset,
)
from pysdmx.io.xml.__write_aux import ABBR_GEN, ABBR_MSG, __escape_xml_text
from pysdmx.io.xml.sdmx21.writer.generic import (
    __group_processing,
    __series_processing,
    __value,
)
from pysdmx.model.message import Header
from pysdmx.util import parse_short_urn

MESSAGE = "GenericData"


def write(
    datasets: Sequence[PandasDataset],
    output_path: Optional[Union[str, Path]] = None,
    prettyprint: bool = True,
    header: Optional[Header] = None,
    dimension_at_observation: Optional[Union[str, Dict[str, str]]] = None,
) -> Optional[str]:
    """Write a dataset to SDMX-ML 2.0 Generic format.

    The dataset needs a Schema with a TIME_PERIOD dimension, which is the
    dimension at the observation level. The values are named by the
    concepts of their components.

    Args:
        datasets: The dataset to be written (a single one).
        output_path: The path to save the file.
        prettyprint: Prettyprint or not.
        header: The header to be used (generated if None).
        dimension_at_observation: TIME_PERIOD, if given.

    Returns:
        The XML string if path is empty, None otherwise.

    Raises:
        Invalid: If there is not exactly one dataset, if the dimension at
            the observation level is not TIME_PERIOD, if the dataset does
            not match its Schema, or if two components share a concept.
    """
    dataset = single_dataset(datasets, dimension_at_observation)
    header = header if header is not None else Header()
    parts = series_parts(dataset)
    nl = "\n" if prettyprint else ""
    child1 = "\t" if prettyprint else ""
    child2 = "\t\t" if prettyprint else ""
    child3 = "\t\t\t" if prettyprint else ""

    # The DSD, or the structure when its DSD is not known
    dsd = dsd_reference(dataset)
    key_family = dsd.id if dsd else parse_short_urn(dataset.short_urn).id
    values = "".join(
        f"{child3}{__value(name, value, sdmx_20=True)}{nl}"
        for name, value in parts.attributes.items()
    )
    attributes = (
        f"{child2}<{ABBR_GEN}:Attributes>{nl}{values}"
        f"{child2}</{ABBR_GEN}:Attributes>{nl}"
        if values
        else ""
    )
    groups = __group_processing(
        parts.data, parts.group_codes, prettyprint, sdmx_20=True
    )
    series = __series_processing(
        parts.data,
        parts.series_codes,
        parts.series_att_codes,
        parts.obs_codes,
        parts.obs_att_codes,
        prettyprint,
        sdmx_20=True,
    )
    namespace = f'xmlns:{ABBR_GEN}="{SCHEMA_ROOT_20}generic" '
    outfile = (
        f"{root_20(MESSAGE, namespace, prettyprint)}"
        f"{header_20(header, dataset, prettyprint)}"
        f"{nl}{child1}<{ABBR_MSG}:DataSet {dataflow_attributes(dataset)}"
        f'action="{dataset.action.value}">{nl}'
        f"{child2}<{ABBR_GEN}:KeyFamilyRef>{__escape_xml_text(key_family)}"
        f"</{ABBR_GEN}:KeyFamilyRef>{nl}"
        f"{attributes}{groups}{series}"
        f"{child1}</{ABBR_MSG}:DataSet>{nl}</{ABBR_MSG}:{MESSAGE}>"
    )
    return output_20(outfile, output_path)
