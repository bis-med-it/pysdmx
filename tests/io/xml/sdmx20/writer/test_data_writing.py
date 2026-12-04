from datetime import datetime, timezone
from pathlib import Path

import pytest
from msgspec.structs import replace

from pysdmx.errors import Invalid
from pysdmx.io.format import Format
from pysdmx.io.reader import get_datasets, read_sdmx
from pysdmx.io.writer import write_sdmx
from pysdmx.model import Components, Organisation
from pysdmx.model.message import Header

READER = Path(__file__).parents[1] / "reader" / "samples"
HEADER = Header(
    id="TEST",
    prepared=datetime(2026, 12, 3, tzinfo=timezone.utc),
    sender=Organisation(id="UNICEF", name="UNICEF"),
    receiver=[Organisation(id="guest")],
)


@pytest.fixture
def dataset():
    (ds,) = get_datasets(
        READER / "unicef_generic.xml", READER / "unicef_structure.xml"
    )
    return ds


def test_write_compact(dataset, tmp_path):
    out = write_sdmx(dataset, Format.DATA_SDMX_ML_2_0_COMPACT, header=HEADER)
    path = tmp_path / "compact.xml"
    write_sdmx(
        dataset,
        Format.DATA_SDMX_ML_2_0_STR,
        output_path=str(path),
        header=HEADER,
    )
    assert path.read_text(encoding="utf-8") == out
    assert "<mes:KeyFamilyRef>DSD_AGGREGATE</mes:KeyFamilyRef>" in out
    # The group is named after its id, its values after their concepts
    assert (
        '<SIBLING REF_AREA="CHE" UNICEF_INDICATOR="CME_MRY0T4" '
        'UNIT_MEASURE="D_PER_1000_B" />'
    ) in out
    (back,) = read_sdmx(out).data  # validates the Header against the XSD
    assert back.structure == "DataStructure=UNICEF:DSD_AGGREGATE(1.10)"
    assert back.attributes == {"UNICEF_DATA_SOURCE": "UN_IGME"}
    assert back.data["UNICEF_INDICATOR"].tolist() == (
        dataset.data["INDICATOR"].tolist()
    )
    for column in ("UNIT_MEASURE", "TIME_PERIOD", "OBS_VALUE", "OBS_STATUS"):
        assert back.data[column].tolist() == dataset.data[column].tolist()


def test_write_generic_dataflow():
    data = (READER / "unicef_generic.xml").read_text(encoding="utf-8")
    data = data.replace(
        "<message:DataSet>",
        '<message:DataSet dataflowAgencyID="UNICEF" '
        'dataflowID="GLOBAL_DATAFLOW">',
    )
    (dataset,) = get_datasets(data, READER / "unicef_structure.xml")
    out = write_sdmx(dataset, Format.DATA_SDMX_ML_2_0_GEN, header=HEADER)
    assert 'dataflowAgencyID="UNICEF" dataflowID="GLOBAL_DATAFLOW"' in out
    assert "<mes:KeyFamilyRef>DSD_AGGREGATE</mes:KeyFamilyRef>" in out
    assert "<gen:KeyFamilyRef>DSD_AGGREGATE</gen:KeyFamilyRef>" in out
    (back,) = read_sdmx(out).data
    assert back.structure == "Dataflow=UNICEF:GLOBAL_DATAFLOW(~)"


def test_write_generic(dataset):
    out = write_sdmx(dataset, Format.DATA_SDMX_ML_2_0_GEN, header=HEADER)
    (back,) = read_sdmx(out).data  # the XSD validates the whole message
    assert back.structure == "DataStructure=UNICEF:DSD_AGGREGATE(~)"
    assert back.attributes == {"UNICEF_DATA_SOURCE": "UN_IGME"}
    assert back.data["UNICEF_INDICATOR"].tolist() == (
        dataset.data["INDICATOR"].tolist()
    )
    for column in ("UNIT_MEASURE", "TIME_PERIOD", "OBS_VALUE", "OBS_STATUS"):
        assert back.data[column].tolist() == dataset.data[column].tolist()


def _shared_concept(dataset):
    schema = dataset.structure
    concept = schema.components["INDICATOR"].concept
    components = Components(
        [
            replace(c, concept=concept) if c.id == "SEX" else c
            for c in schema.components
        ]
    )
    dataset.structure = replace(schema, components=components)
    return [dataset], {}


@pytest.mark.parametrize(
    ("case", "match"),
    [
        (lambda ds: ([ds, ds], {}), "single dataset"),
        (_shared_concept, "Shared concept"),
        (
            lambda ds: ([ds], {"dimension_at_observation": "REF_AREA"}),
            "TIME_PERIOD",
        ),
    ],
    ids=["two datasets", "shared concept", "not time"],
)
def test_write_20_invalid(dataset, case, match):
    datasets, kwargs = case(dataset)
    with pytest.raises(Invalid, match=match):
        write_sdmx(datasets, Format.DATA_SDMX_ML_2_0_COMPACT, **kwargs)
