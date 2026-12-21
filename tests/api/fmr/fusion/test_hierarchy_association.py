import pytest

import tests.api.fmr.hassoc_checks as checks
from pysdmx.api.fmr import AsyncRegistryClient, RegistryClient, StructureFormat


@pytest.fixture
def fmr():
    return RegistryClient(
        "https://registry.sdmx.org/sdmx/v2/", StructureFormat.FUSION_JSON
    )


@pytest.fixture
def async_fmr() -> AsyncRegistryClient:
    return AsyncRegistryClient(
        "https://registry.sdmx.org/sdmx/v2/", StructureFormat.FUSION_JSON
    )


@pytest.fixture
def query(fmr):
    res = "/structure/hierarchyassociation/"
    agency = "TEST"
    id = "HA_TEST"
    return f"{fmr.api_endpoint}{res}{agency}/{id}/1.0"


@pytest.fixture
def body():
    with open(
        "tests/api/fmr/samples/hassoc/hierarchy_hca.fusion.json", "rb"
    ) as f:
        return f.read()


def test_returns_hierarchy_association(respx_mock, fmr, query, body):
    """get_hierarchy_association() should return an association."""
    checks.check_hierarchy_association(respx_mock, fmr, query, body, True)


@pytest.mark.asyncio
async def test_returns_hierarchy_association_async(
    respx_mock, async_fmr, query, body
):
    """get_hierarchy_association() should return an association, async."""
    await checks.check_hierarchy_association_async(
        respx_mock, async_fmr, query, body
    )
