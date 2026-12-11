import json
from datetime import datetime, timedelta, timezone

import msgspec
import pytest

from pysdmx.io.json.sdmxjson2.messages import JsonHierarchiesMessage
from pysdmx.io.json.sdmxjson2.messages.code import JsonHierarchicalCode
from pysdmx.model import Hierarchy


@pytest.fixture
def body():
    with open(
        "tests/io/json/sdmxjson2/deser/samples/hier/hier.json", "rb"
    ) as f:
        return f.read()


@pytest.fixture
def with_codelists():
    with open("tests/api/fmr/samples/code/hier.json", "rb") as f:
        return json.loads(f.read())


def test_hierarchies_deser(body):
    res = msgspec.json.Decoder(JsonHierarchiesMessage).decode(body)
    hierarchies = res.to_model()

    assert len(hierarchies) == 2
    for h in hierarchies:
        assert isinstance(h, Hierarchy)
        assert h.version in ["1.0", "1.42"]


def test_hierarchy_without_one_of_its_codelists(with_codelists):
    with_codelists["data"]["codelists"] = [
        cl
        for cl in with_codelists["data"]["codelists"]
        if cl["id"] != "CL_PERIODIC_TABLE"
    ]

    res = msgspec.json.Decoder(JsonHierarchiesMessage).decode(
        json.dumps(with_codelists)
    )
    metal = res.to_model()[0].codes[0]
    alkali = metal.codes[0]

    # The codes of the codelist in the message have their details
    assert (metal.id, metal.name) == ("M0", "Metal")
    assert (alkali.id, alkali.name) == ("M1", "Alkali metal")
    # The codes of the missing codelist only have their id
    assert [c.id for c in alkali.codes] == ["Li", "Na", "K", "Rb", "Cs", "Fr"]
    for c in alkali.codes:
        assert c.name is None
        assert c.description is None


def test_hierarchy_without_one_of_its_codes(with_codelists):
    for cl in with_codelists["data"]["codelists"]:
        cl["codes"] = [c for c in cl["codes"] if c["id"] != "Li"]

    res = msgspec.json.Decoder(JsonHierarchiesMessage).decode(
        json.dumps(with_codelists)
    )
    lithium, sodium = res.to_model()[0].codes[0].codes[0].codes[:2]

    # The code that is not in its codelist only has its id
    assert (lithium.id, lithium.name) == ("Li", None)
    assert (sodium.id, sodium.name) == ("Na", "Sodium")


def test_hierarchical_code_relative_validity_keeps_its_timezone():
    cet = timezone(timedelta(hours=1))
    hc = JsonHierarchicalCode(
        id="A",
        code="urn:sdmx:org.sdmx.infomodel.codelist.Code=BIS:CL_FREQ(1.0).A",
        validFrom=datetime(2021, 1, 1, tzinfo=cet),
        validTo=datetime(2021, 12, 31),
    )

    out = hc.to_model({})

    assert out.rel_valid_from.isoformat() == "2021-01-01T00:00:00+01:00"
    assert out.rel_valid_to == datetime(2021, 12, 31, tzinfo=timezone.utc)
