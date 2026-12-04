from pathlib import Path

import pandas as pd
import pytest

from pysdmx.errors import Invalid
from pysdmx.io.reader import get_datasets, read_sdmx
from pysdmx.io.xml.sdmx20.reader.compact import read as read_compact
from pysdmx.io.xml.sdmx20.reader.generic import read as read_generic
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
            "urn:sdmx:org.sdmx.infomodel.keyfamily.KeyFamily="
            "BIS:BIS_CBPOL(1.0):compact",
            "",
            "",
            "DataStructure=BIS:BIS_CBPOL(1.0)",
        ),
        (
            "urn:sdmx:org.sdmx.infomodel.keyfamily.KeyFamily="
            "BIS:BIS_CBPOL:compact",
            "",
            "<KeyFamilyRef>BIS_CBPOL</KeyFamilyRef>"
            "<KeyFamilyAgency>BIS</KeyFamilyAgency>",
            "DataStructure=BIS:BIS_CBPOL(~)",
        ),
        (
            "http://example.org/exr",
            'dataflowAgencyID="BIS" dataflowID="WS_CBPOL"',
            "",
            "Dataflow=BIS:WS_CBPOL(~)",
        ),
    ],
    ids=["key family URN", "URN without version", "dataflow attributes"],
)
def test_compact_structure_reference(namespace, dataset, header, expected):
    message = COMPACT.format(
        namespace=namespace, dataset=dataset, header=header
    )
    assert read_compact(message)[0].structure == expected


def test_read_generic():
    (generic,) = read_generic((SAMPLES / "generic.xml").read_text())
    (compact,) = read_sdmx(SAMPLES / "compact.xml").data
    assert generic.structure == "DataStructure=BE2:DSD_EXR(~)"
    pd.testing.assert_frame_equal(generic.data, compact.data)


def test_read_generic_groups():
    (ds,) = read_sdmx(SAMPLES / "generic_groups.xml").data
    assert ds.attributes == {"UNIT_MULT": "0"}
    # The annual USD series has no Obs
    assert ds.data["FREQ"].tolist() == ["M", "M", "A", "M"]
    assert ds.data["TITLE"].tolist() == ["US dollar"] * 3 + ["Swiss franc"]
    assert ds.data["OBS_VALUE"].tolist() == ["1.03", "", "", "0.94"]
    assert ds.data["DECIMALS"].tolist() == ["4", "4", "", ""]


def test_get_datasets_20():
    (ds,) = get_datasets(
        SAMPLES / "unicef_generic.xml", SAMPLES / "unicef_structure.xml"
    )
    # 1.10 is the latest version, though not the greatest string
    assert ds.structure.short_urn == "DataStructure=UNICEF:DSD_AGGREGATE(1.10)"
    # The values of a concept are named by its component
    assert "UNICEF_INDICATOR" not in ds.data.columns
    assert ds.data["INDICATOR"].tolist() == ["CME_MRY0T4"] * 2
    assert ds.attributes == {"DATA_SOURCE": "UN_IGME"}


def test_compact_without_structure_reference():
    message = COMPACT.format(
        namespace="http://example.org/exr", dataset="", header=""
    )
    with pytest.raises(Invalid, match="structure reference"):
        read_sdmx(message)
