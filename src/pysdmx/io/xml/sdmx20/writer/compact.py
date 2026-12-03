"""Module for writing SDMX-ML 2.0 Compact data messages."""

from pathlib import Path
from typing import Dict, Optional, Sequence, Union

from pysdmx.io.pd import PandasDataset
from pysdmx.io.xml.__write_20_aux import (
    dataflow_attributes,
    header_20,
    output_20,
    root_20,
    series_parts,
    single_dataset,
)
from pysdmx.io.xml.__write_aux import (
    ABBR_MSG,
    __escape_xml_attribute,
    __structure_urn,
)
from pysdmx.io.xml.__write_structure_specific_aux import (
    __group_processing,
    __series_processing,
)
from pysdmx.model.message import Header
from pysdmx.util import parse_short_urn

MESSAGE = "CompactData"


def write(
    datasets: Sequence[PandasDataset],
    output_path: Optional[Union[str, Path]] = None,
    prettyprint: bool = True,
    header: Optional[Header] = None,
    dimension_at_observation: Optional[Union[str, Dict[str, str]]] = None,
) -> Optional[str]:
    """Write a dataset to SDMX-ML 2.0 Compact format.

    The dataset needs a Schema with a TIME_PERIOD dimension, which is the
    dimension at the observation level. The values are named by the
    concepts of their components, and the DataSet is in the namespace of
    the structure of the dataset.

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

    urn = __structure_urn(parse_short_urn(dataset.short_urn))
    attributes = "".join(
        f'{name}="{__escape_xml_attribute(str(value))}" '
        for name, value in parts.attributes.items()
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
    )
    # The default namespace puts the Series, Obs and groups in the
    # namespace of the structure
    outfile = (
        f"{root_20(MESSAGE, '', prettyprint)}"
        f"{header_20(header, dataset, prettyprint)}"
        f'{nl}{child1}<DataSet xmlns="{urn}:compact" '
        f"{dataflow_attributes(dataset)}"
        f'action="{dataset.action.value}" {attributes}>{nl}'
        f"{groups}{series}"
        f"{child1}</DataSet>{nl}</{ABBR_MSG}:{MESSAGE}>"
    )
    return output_20(outfile, output_path)
