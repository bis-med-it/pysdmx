import pytest

from pysdmx.errors import Invalid
from pysdmx.model import (
    Agency,
    Component,
    Components,
    Concept,
    Dataflow,
    DataStructureDefinition,
    ProvisionAgreement,
    Role,
)
from pysdmx.model.dataflow import Group


@pytest.fixture
def dsd():
    freq = Component("FREQ", True, Role.DIMENSION, Concept("FREQ"))
    return DataStructureDefinition(
        "D",
        agency="B",
        version="2.0",
        components=Components([freq]),
        groups=[Group("G", dimensions=["FREQ"])],
    )


def test_to_schema(dsd):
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


def test_provision_agreement_to_schema(dsd):
    dataflow = Dataflow("F", agency="A", structure=dsd)
    pa = ProvisionAgreement(
        id="PA",
        agency="A",
        name="Agreement",
        dataflow="urn:sdmx:org.sdmx.infomodel.datastructure.Dataflow=A:F(1.0)",
        provider="DataProvider=A:DATA_PROVIDERS(1.0).P",
    )

    schema = pa.to_schema(dataflow)

    assert schema.short_urn == "ProvisionAgreement=A:PA(1.0)"
    assert schema.name == "Agreement"
    assert schema.components == dsd.components
    assert schema.groups == dsd.groups


def test_provision_agreement_to_schema_other_dataflow(dsd):
    dataflow = Dataflow("F", agency="A", structure=dsd)
    pa = ProvisionAgreement(
        id="PA",
        agency="A",
        dataflow="Dataflow=A:OTHER(1.0)",
        provider="DataProvider=A:DATA_PROVIDERS(1.0).P",
    )

    with pytest.raises(Invalid, match="not the dataflow"):
        pa.to_schema(dataflow)
