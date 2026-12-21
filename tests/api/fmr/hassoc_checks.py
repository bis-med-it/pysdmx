import httpx

from pysdmx.api.fmr import AsyncRegistryClient, RegistryClient
from pysdmx.io.format import Format
from pysdmx.model import HierarchyAssociation


def check_hierarchy_association(
    mock, fmr: RegistryClient, query, body, is_fusion: bool = False
):
    """get_hierarchy_association() should return an association."""
    mock.get(query).mock(
        return_value=httpx.Response(
            200,
            content=body,
        )
    )

    association = fmr.get_hierarchy_association("TEST", "HA_TEST", "1.0")

    if is_fusion:
        assert (
            mock.calls[0].request.headers["Accept"] == Format.FUSION_JSON.value
        )
    else:
        assert (
            mock.calls[0].request.headers["Accept"]
            == Format.STRUCTURE_SDMX_JSON_2_0_0.value
        )

    _check_results(mock, association)


async def check_hierarchy_association_async(
    mock, fmr: AsyncRegistryClient, query, body
):
    """get_hierarchy_association() should return an association, async."""
    mock.get(query).mock(
        return_value=httpx.Response(
            200,
            content=body,
        )
    )

    association = await fmr.get_hierarchy_association("TEST", "HA_TEST", "1.0")

    _check_results(mock, association)


def _check_results(mock, association):
    """Check the response and decoded hierarchy association."""
    assert len(mock.calls) == 1
    assert isinstance(association, HierarchyAssociation)
    assert association.id == "HA_TEST"
    assert association.name == "Test Hierarchy Association"
    assert association.agency == "TEST"
    assert association.description is None
    assert association.version == "1.0"
    assert (
        association.hierarchy
        == "urn:sdmx:org.sdmx.infomodel.codelist.Hierarchy="
        "BIS:H_OPTION_TYPE(1.0)"
    )
    assert (
        association.component_ref
        == "urn:sdmx:org.sdmx.infomodel.datastructure.Dimension="
        "BIS:TEST(1.0).OPTION_TYPE"
    )
    assert (
        association.context_ref
        == "urn:sdmx:org.sdmx.infomodel.datastructure.Dataflow="
        "BIS:DF_TEST(1.0)"
    )
    assert (
        association.operator
        == "urn:sdmx:org.sdmx.infomodel.transformation.UserDefinedOperator="
        "SDMX:OPS(1.0).SUM"
    )
