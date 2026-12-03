from pathlib import Path

import pytest

from pysdmx.errors import Invalid
from pysdmx.io.reader import read_sdmx
from pysdmx.io.xml.sdmx20.reader.compact import read as read_compact
from pysdmx.model.dataset import ActionType

SAMPLES = Path(__file__).parent / "samples"
V20 = "http://www.SDMX.org/resources/SDMXML/schemas/v2_0/message"
COMPACT = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    f'<CompactData xmlns="{V20}">'
    "<Header><ID>IREF1</ID><Test>false</Test>"
    '<Prepared>2026-12-03T10:00:00</Prepared><Sender id="BIS"/>{header}'
    "</Header>"
    '<DataSet xmlns="{namespace}" {dataset}><Series FREQ="M">'
    '<Obs TIME_PERIOD="2025-01" OBS_VALUE="1.5"/></Series></DataSet>'
    "</CompactData>"
)


def test_read_compact():
    (ds,) = read_sdmx(SAMPLES / "compact.xml").data
    assert ds.structure == "Dataflow=BE2:DF_EXR(1.0)"
    assert list(ds.data.columns) == [
        "FREQ",
        "EXR_CURRENCY",
        "TIME_PERIOD",
        "OBS_VALUE",
        "OBS_STATUS",
        "DECIMALS",
    ]
    assert ds.data["TIME_PERIOD"].tolist() == ["2025-01", "2025-02", "2025-03"]
    assert ds.action == ActionType.Information
    assert ds.attributes == {}


def test_read_compact_groups():
    (ds,) = read_sdmx(SAMPLES / "compact_groups.xml").data
    assert ds.structure == "DataStructure=ECB:ECB_EXR_WEB(~)"
    assert ds.attributes == {}
    # The monthly AUD series has no Obs
    assert ds.data["FREQ"].tolist() == ["D", "D", "M", "D"]
    assert ds.data["TITLE_COMPL"].tolist() == [
        "Australian dollar",
        "Australian dollar",
        "Australian dollar",
        "Bulgarian lev",
    ]
    assert ds.data["DECIMALS"].tolist() == ["4", "4", "4", "3"]


@pytest.mark.parametrize(
    ("namespace", "dataset", "header", "expected"),
    [
        (
            "urn:sdmx:org.sdmx.infomodel.datastructure.DataStructure="
            "ILO:UNE(1.0):ObsLevelDim:TIME_PERIOD",
            "",
            "",
            "DataStructure=ILO:UNE(1.0)",
        ),
        (
            "http://example.org/exr",
            'dataflowAgencyID="BIS" dataflowID="WS_CBPOL"',
            "",
            "Dataflow=BIS:WS_CBPOL(~)",
        ),
        (
            "http://example.org/exr",
            "",
            "<KeyFamilyRef>BIS_CBPOL</KeyFamilyRef>"
            "<KeyFamilyAgency>BIS</KeyFamilyAgency>",
            "DataStructure=BIS:BIS_CBPOL(~)",
        ),
    ],
)
def test_compact_structure_reference(namespace, dataset, header, expected):
    message = COMPACT.format(
        namespace=namespace, dataset=dataset, header=header
    )
    assert read_compact(message)[0].structure == expected


def test_compact_without_structure_reference():
    message = COMPACT.format(
        namespace="http://example.org/exr", dataset="", header=""
    )
    with pytest.raises(Invalid, match="structure reference"):
        read_sdmx(message)
