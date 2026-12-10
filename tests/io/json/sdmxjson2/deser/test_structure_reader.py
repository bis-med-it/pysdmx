import json
from datetime import timezone

import msgspec
import pytest

from pysdmx.errors import Invalid
from pysdmx.io.json.sdmxjson2.messages import JsonStructureMessage
from pysdmx.io.json.sdmxjson2.reader.structure import read
from pysdmx.model.message import StructureMessage


@pytest.fixture
def body():
    with open(
        "tests/io/json/sdmxjson2/deser/samples/reader/structs.json", "rb"
    ) as f:
        return f.read()


def test_structure_reader(body):
    res = msgspec.json.Decoder(JsonStructureMessage).decode(body)
    msg = res.to_model()

    assert isinstance(msg, StructureMessage)

    # Check header
    assert msg.header.id == "IREF195025"
    assert msg.header.test is False
    assert msg.header.prepared.year == 2025
    assert msg.header.prepared.month == 5
    assert msg.header.prepared.day == 22
    assert msg.header.prepared.hour == 13
    assert msg.header.prepared.minute == 11
    assert msg.header.prepared.second == 43
    assert msg.header.prepared.tzinfo == timezone.utc
    assert msg.header.sender.id == "FusionRegistry"
    assert len(msg.header.receiver) == 2
    assert msg.header.receiver[0].id == "UY2"
    assert msg.header.receiver[1].id == "AR2"

    # Check content
    assert len(msg.get_agency_schemes()) == 5
    assert len(msg.get_categorisations()) == 6
    assert len(msg.get_category_schemes()) == 1
    assert len(msg.get_codelists()) == 83
    assert len(msg.get_concept_schemes()) == 15
    assert len(msg.get_data_provider_schemes()) == 2
    assert len(msg.get_data_structure_definitions()) == 23
    assert len(msg.get_dataflows()) == 12
    assert len(msg.get_hierarchies()) == 1
    assert len(msg.get_provision_agreements()) == 40
    assert len(msg.get_representation_maps()) == 2
    assert len(msg.get_structure_maps()) == 14
    assert len(msg.get_metadataflows()) == 0
    assert len(msg.get_metadata_provider_schemes()) == 0
    assert len(msg.get_metadata_provision_agreements()) == 0
    assert len(msg.get_metadata_structures()) == 1
    assert len(msg.get_vtl_mapping_schemes()) == 2
    assert len(msg.get_ruleset_schemes()) == 1
    assert len(msg.get_transformation_schemes()) == 1
    assert len(msg.get_value_lists()) == 0
    assert len(msg.get_hierarchy_associations()) == 0
    assert len(msg.get_custom_type_schemes()) == 0
    assert len(msg.get_name_personalisation_schemes()) == 0


def test_concept_coded_with_a_value_list():
    with open("tests/api/fmr/samples/dsd/dsd.json", "rb") as f:
        doc = json.loads(f.read())
    # The value list becomes the core representation of the concept
    concept = next(
        c
        for c in doc["data"]["conceptSchemes"][0]["concepts"]
        if c["id"] == "AVAILABILITY"
    )
    concept["coreRepresentation"] = {
        "enumeration": (
            "urn:sdmx:org.sdmx.infomodel.codelist."
            "ValueList=BIS:CL_AVAILABILITY(1.0)"
        )
    }

    res = msgspec.json.Decoder(JsonStructureMessage).decode(json.dumps(doc))
    msg = res.to_model()

    in_scheme = msg.get_concept_schemes()[0]["AVAILABILITY"]
    dsd = msg.get_data_structure_definitions()[0]
    in_component = dsd.components["AVAILABILITY"].concept
    assert in_scheme.codes == msg.get_value_lists()[0]
    assert in_component == in_scheme


def test_get_json2_invalid_structure():
    with pytest.raises(
        Invalid, match="as SDMX-JSON 2.0.0 or 2.1.0 structure message."
    ):
        read("pyproject.toml", validate=False)
