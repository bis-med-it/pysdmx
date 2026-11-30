import pytest

from pysdmx.errors import Invalid
from pysdmx.model import (
    Agency,
    Component,
    Components,
    Concept,
    Dataflow,
    DataStructureDefinition,
    Role,
)
from pysdmx.model.dataflow import Group


def test_to_schema():
    freq = Component("FREQ", True, Role.DIMENSION, Concept("FREQ"))
    dsd = DataStructureDefinition(
        "D",
        agency="B",
        version="2.0",
        components=Components([freq]),
        groups=[Group("G", dimensions=["FREQ"])],
    )
    dataflow = Dataflow("F", agency=Agency("A"), name="Flow", structure=dsd)

    schema = dataflow.to_schema()

    assert schema.short_urn == "Dataflow=A:F(1.0)"
    assert schema.name == "Flow"
    assert schema.components == dsd.components
    assert schema.groups == dsd.groups
    assert schema.artefacts == dsd.to_schema().artefacts


def test_to_schema_reference():
    dataflow = Dataflow("F", agency="A", structure="DataStructure=B:D(2.0)")

    with pytest.raises(Invalid, match="DataStructureDefinition"):
        dataflow.to_schema()
