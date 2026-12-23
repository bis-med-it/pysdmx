"""Helpers of the SDMX-ML 2.0 data readers."""

from typing import Any, Dict, FrozenSet, List, Optional

import pandas as pd
from lxml import etree

from pysdmx.errors import Invalid
from pysdmx.io.pd import PandasDataset
from pysdmx.io.xml.__ss_aux_reader import Row, _merge_groups
from pysdmx.model.dataset import ActionType
from pysdmx.util import parse_maintainable_urn

TIME_PERIOD = "TIME_PERIOD"

# The attributes of an SDMX-ML 2.0 DataSet that are not data set attributes
DATASET_METADATA_20: FrozenSet[str] = frozenset(
    {
        "keyFamilyURI",
        "datasetID",
        "dataProviderSchemeAgencyId",
        "dataProviderSchemeId",
        "dataProviderID",
        "dataflowAgencyID",
        "dataflowID",
        "action",
        "reportingBeginDate",
        "reportingEndDate",
        "validFromDate",
        "validToDate",
        "publicationYear",
        "publicationPeriod",
    }
)

# The Header elements that reference the DSD, as agency and id
__HEADER_REFERENCES = (
    ("KeyFamilyAgency", "KeyFamilyRef"),
    ("DataSetAgency", "DataSetID"),
)


def __info(
    structure_type: str, agency: str, id_: str, version: str = "~"
) -> Dict[str, Any]:
    return {
        "unique_id": f"{agency}:{id_}({version})",
        "structure_type": structure_type,
    }


def __namespace_info(dataset: etree._Element) -> Optional[Dict[str, Any]]:
    """Returns the structure whose URN is the namespace of the DataSet."""
    namespace = etree.QName(dataset).namespace or ""
    if not namespace.startswith("urn:sdmx:"):
        return None
    try:
        # Without the suffix (":compact", ":ObsLevelDim:TIME_PERIOD")
        reference = parse_maintainable_urn(namespace.partition(")")[0] + ")")
    except Invalid:
        return None  # e.g. KeyFamily=ESTAT:DSD_X:compact, without a version
    # KeyFamily is the SDMX 2.0 name of a DataStructure
    structure_type = reference.sdmx_type
    if structure_type == "KeyFamily":
        structure_type = "DataStructure"
    return __info(
        structure_type, reference.agency, reference.id, reference.version
    )


def structure_20(
    header: Optional[Dict[str, Any]],
    dataset: etree._Element,
    attributes: Dict[str, str],
) -> Dict[str, Any]:
    """Works out the structure of an SDMX-ML 2.0 DataSet.

    It takes the first available of: the URN that is the namespace of the
    DataSet (Compact), the dataflow in the attributes of the DataSet, the
    KeyFamily in the Header, and the DataSet in the Header. The last three
    give no version, so they reference the latest one (``~``). A namespace
    that is not a URN with a version is skipped.

    Args:
        header: The Header, as xmltodict parses it.
        dataset: The DataSet element.
        attributes: The attributes of the DataSet.

    Returns:
        The id and the type of the structure.

    Raises:
        Invalid: If nothing references the structure.
    """
    info = __namespace_info(dataset)
    if info is not None:
        return info
    if "dataflowAgencyID" in attributes and "dataflowID" in attributes:
        return __info(
            "Dataflow",
            attributes["dataflowAgencyID"],
            attributes["dataflowID"],
        )
    header = header or {}
    for agency, id_ in __HEADER_REFERENCES:
        if agency in header and id_ in header:
            return __info("DataStructure", header[agency], header[id_])
    raise Invalid(
        "Missing structure reference",
        "The DataSet does not reference its dataflow or its DSD, "
        "nor does the Header.",
    )


def dataset_20(
    data: pd.DataFrame,
    groups: List[Row],
    structure: Dict[str, Any],
    attributes: Dict[str, str],
    dataset_attributes: Dict[str, Any],
) -> PandasDataset:
    """Returns the dataset of an SDMX-ML 2.0 DataSet.

    Args:
        data: The rows of the Series and Obs.
        groups: The rows of the groups, merged into the data.
        structure: The structure, as structure_20 gives it.
        attributes: The attributes of the DataSet, with its action.
        dataset_attributes: The data set attributes.
    """
    if groups:
        data = _merge_groups(data, groups)
    return PandasDataset(
        structure=f"{structure['structure_type']}={structure['unique_id']}",
        attributes=dataset_attributes,
        data=data,
        action=ActionType(attributes.get("action", "Information")),
    )


def dataset_attributes_20(attributes: Dict[str, str]) -> Dict[str, str]:
    """Returns the data set attributes among the attributes of a DataSet."""
    return {
        name: value
        for name, value in attributes.items()
        if name not in DATASET_METADATA_20 and ":" not in name
    }
