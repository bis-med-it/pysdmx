import asyncio
import base64

import httpx
import msgspec
import pytest

from pysdmx import errors
from pysdmx.api.fmr import maintenance
from pysdmx.api.fmr.maintenance import (
    AsyncRegistryMaintenanceClient,
    AsyncRegistryTransactionsClient,
    RegistryMaintenanceClient,
    StructureAction,
)
from pysdmx.io import read_sdmx
from pysdmx.io.format import Format
from pysdmx.io.json.sdmxjson2.messages import (
    JsonMetadataMessage,
    JsonStructureMessage,
)
from pysdmx.model import (
    AvailabilityConstraint,
    Code,
    Codelist,
    ConstraintAttachment,
    CubeKeyValue,
    CubeRegion,
    CubeValue,
    MetadataAttribute,
    MetadataReport,
    Organisation,
    Reference,
)
from pysdmx.model.message import Header


@pytest.fixture
def end_point_in() -> str:
    return "https://registry.sdmx.org/"


@pytest.fixture
def end_point_in_2() -> str:
    return "https://registry.sdmx.org"


@pytest.fixture
def end_point_in_3() -> str:
    return "https://registry.sdmx.org/sdmx/v2"


@pytest.fixture
def end_point_out_structure() -> str:
    return "https://registry.sdmx.org/ws/secure/sdmxapi/rest"


@pytest.fixture
def end_point_out_report() -> str:
    return "https://registry.sdmx.org/ws/secure/sdmx/v2/metadata"


@pytest.fixture
def structure():
    cd = Code("A", name="Code A")
    return Codelist("CL_TEST", agency="TEST", name="Test CL", items=(cd,))


@pytest.fixture
def availability_constraint():
    return AvailabilityConstraint(
        constraint_attachment=ConstraintAttachment(
            data_provider=None,
            dataflows=[
                "urn:sdmx:org.sdmx.infomodel.datastructure."
                "Dataflow=TEST:DF_TEST(1.0)"
            ],
        ),
        cube_region=CubeRegion(
            key_values=[CubeKeyValue(id="FREQ", values=[CubeValue(value="A")])]
        ),
        series_count=1,
    )


@pytest.fixture
def report():
    a = MetadataAttribute("A", "Code A")
    return MetadataReport(
        "CL_TEST",
        agency="TEST",
        name="Test CL",
        attributes=tuple(a),
        targets=tuple(
            "urn:sdmx:org.sdmx.infomodel.datastructure.Dataflow=TS:T1(1.0)"
        ),
    )


@pytest.fixture
def user():
    return "ad000042"


@pytest.fixture
def pwd():
    return "mypwd"


@pytest.fixture
def access_token():
    return "my-token"


@pytest.fixture
def header():
    return Header(test=True, sender=Organisation("5B0"))


def test_structure_maintenance(
    respx_mock, structure, end_point_in, end_point_out_structure, user, pwd
):
    respx_mock.post(end_point_out_structure).mock(
        return_value=httpx.Response(200)
    )

    client = RegistryMaintenanceClient(end_point_in, user, pwd)

    client.put_structures([structure])

    assert respx_mock.calls.call_count == 1
    request = respx_mock.calls[0].request

    # Check header
    assert "Action" in request.headers
    assert request.headers["Action"] == "Replace"
    assert "Authorization" in request.headers
    expected = __compute_pwd(user, pwd)
    assert request.headers["Authorization"] == expected
    assert request.headers["Content-Type"] == "application/json"

    # Check content
    msg = (
        msgspec.json.Decoder(JsonStructureMessage)
        .decode(request.content)
        .to_model()
    )
    assert len(msg.structures) == 1
    assert msg.structures[0] == structure
    assert msg.header.id is not None
    assert msg.header.test is False
    assert msg.header.prepared is not None
    assert msg.header.sender.id == "ZZZ"


def test_structure_maintenance_header(
    respx_mock,
    structure,
    end_point_in,
    end_point_out_structure,
    user,
    pwd,
    header,
):
    respx_mock.post(end_point_out_structure).mock(
        return_value=httpx.Response(200)
    )

    client = RegistryMaintenanceClient(end_point_in, user, pwd)

    client.put_structures([structure], header)

    # Check header
    request = respx_mock.calls[0].request
    msg = (
        msgspec.json.Decoder(JsonStructureMessage)
        .decode(request.content)
        .to_model()
    )
    assert msg.header.id is not None
    assert msg.header.test is True
    assert msg.header.prepared is not None
    assert msg.header.sender.id == "5B0"


def test_report_maintenance(
    respx_mock, report, end_point_in, end_point_out_report, user, pwd
):
    respx_mock.post(end_point_out_report).mock(
        return_value=httpx.Response(200)
    )

    client = RegistryMaintenanceClient(end_point_in, user, pwd)

    client.put_metadata_reports([report])

    assert respx_mock.calls.call_count == 1
    request = respx_mock.calls[0].request

    # Check header
    assert "Action" in request.headers
    assert request.headers["Action"] == "Replace"
    assert "Authorization" in request.headers
    expected = __compute_pwd(user, pwd)
    assert request.headers["Authorization"] == expected
    assert request.headers["Content-Type"] == "application/json"

    # Check content
    msg = (
        msgspec.json.Decoder(JsonMetadataMessage)
        .decode(request.content)
        .to_model()
    )
    assert len(msg.reports) == 1
    assert msg.reports[0] == report
    assert msg.header.id is not None
    assert msg.header.test is False
    assert msg.header.prepared is not None
    assert msg.header.sender.id == "ZZZ"


def test_report_maintenance_header(
    respx_mock, report, end_point_in, end_point_out_report, user, pwd, header
):
    respx_mock.post(end_point_out_report).mock(
        return_value=httpx.Response(200)
    )

    client = RegistryMaintenanceClient(end_point_in, user, pwd)

    client.put_metadata_reports([report], header)

    # Check header
    request = respx_mock.calls[0].request
    msg = (
        msgspec.json.Decoder(JsonMetadataMessage)
        .decode(request.content)
        .to_model()
    )
    assert msg.header.id is not None
    assert msg.header.test is True
    assert msg.header.prepared is not None
    assert msg.header.sender.id == "5B0"


def test_report_maintenance_access_token(
    respx_mock, report, end_point_in, end_point_out_report, access_token
):
    respx_mock.post(end_point_out_report).mock(
        return_value=httpx.Response(200)
    )

    client = RegistryMaintenanceClient(end_point_in, access_token=access_token)

    client.put_metadata_reports([report])

    assert respx_mock.calls.call_count == 1
    request = respx_mock.calls[0].request

    # Check header
    assert "Action" in request.headers
    assert request.headers["Action"] == "Replace"
    assert "Authorization" in request.headers
    assert request.headers["Authorization"] == f"Bearer {access_token}"

    # Check content
    msg = (
        msgspec.json.Decoder(JsonMetadataMessage)
        .decode(request.content)
        .to_model()
    )
    assert len(msg.reports) == 1
    assert msg.reports[0] == report
    assert msg.header.id is not None
    assert msg.header.test is False
    assert msg.header.prepared is not None
    assert msg.header.sender.id == "ZZZ"


def test_report_maintenance_access_token_has_priority(
    respx_mock,
    report,
    end_point_in,
    end_point_out_report,
    user,
    pwd,
    access_token,
):
    respx_mock.post(end_point_out_report).mock(
        return_value=httpx.Response(200)
    )

    client = RegistryMaintenanceClient(
        end_point_in, user, pwd, access_token=access_token
    )

    client.put_metadata_reports([report])

    assert respx_mock.calls.call_count == 1
    request = respx_mock.calls[0].request

    # Check header
    assert "Authorization" in request.headers
    assert request.headers["Authorization"] == f"Bearer {access_token}"


def test_invalid_auth_configuration(end_point_in):
    with pytest.raises(errors.Unauthorized):
        RegistryMaintenanceClient(end_point_in)


def test_endpoint_ending(
    respx_mock, structure, end_point_in_2, end_point_out_structure, user, pwd
):
    respx_mock.post(end_point_out_structure).mock(
        return_value=httpx.Response(200)
    )

    client = RegistryMaintenanceClient(end_point_in_2, user, pwd)

    client.put_structures([structure])

    assert respx_mock.calls.call_count == 1


def test_endpoint_with_new_ep(
    respx_mock, structure, end_point_in_3, end_point_out_structure, user, pwd
):
    respx_mock.post(end_point_out_structure).mock(
        return_value=httpx.Response(200)
    )

    client = RegistryMaintenanceClient(end_point_in_3, user, pwd)

    client.put_structures([structure])

    assert respx_mock.calls.call_count == 1


def test_endpoint_with_old_ep(
    respx_mock, structure, end_point_out_structure, user, pwd
):
    respx_mock.post(end_point_out_structure).mock(
        return_value=httpx.Response(200)
    )

    client = RegistryMaintenanceClient(end_point_out_structure, user, pwd)

    client.put_structures([structure])

    assert respx_mock.calls.call_count == 1


def test_endpoint_with_refmeta_ep(
    respx_mock, report, end_point_out_report, user, pwd
):
    respx_mock.post(end_point_out_report).mock(
        return_value=httpx.Response(200)
    )

    client = RegistryMaintenanceClient(end_point_out_report, user, pwd)

    client.put_metadata_reports([report])

    assert respx_mock.calls.call_count == 1


def test_client_error(
    respx_mock, structure, end_point_in, end_point_out_structure, user, pwd
):
    respx_mock.post(end_point_out_structure).mock(
        return_value=httpx.Response(409)
    )
    client = RegistryMaintenanceClient(end_point_in, user, pwd)

    with pytest.raises(errors.Invalid) as e:
        client.put_structures([structure])
    assert e.value.title is not None
    assert e.value.description is not None
    assert end_point_in in e.value.description


def __compute_pwd(user, pwd):
    encoded = base64.b64encode(f"{user}:{pwd}".encode("ascii")).decode("ascii")
    return f"Basic {encoded}"


def test_structure_maintenance_skips_availability_constraints(
    respx_mock,
    structure,
    availability_constraint,
    end_point_in,
    end_point_out_structure,
    user,
    pwd,
):
    # The FMR generates availability ("Actual") constraints on the fly for
    # availability queries and does not store them, so they must not be
    # part of an upload.
    respx_mock.post(end_point_out_structure).mock(
        return_value=httpx.Response(200)
    )
    client = RegistryMaintenanceClient(end_point_in, user, pwd)

    with pytest.warns(
        UserWarning, match="not meant to be stored in the FMR"
    ) as record:
        client.put_structures([structure, availability_constraint])

    # The warning points at the caller
    assert record[0].filename == __file__
    # A request is sent with a single structure
    assert respx_mock.calls.call_count == 1
    request = respx_mock.calls[0].request
    msg = (
        msgspec.json.Decoder(JsonStructureMessage)
        .decode(request.content)
        .to_model()
    )
    assert len(msg.structures) == 1
    assert msg.structures[0] == structure


def test_structure_maintenance_only_availability_constraints(
    respx_mock,
    availability_constraint,
    end_point_in,
    end_point_out_structure,
    user,
    pwd,
):
    respx_mock.post(end_point_out_structure).mock(
        return_value=httpx.Response(200)
    )
    client = RegistryMaintenanceClient(end_point_in, user, pwd)

    with (
        pytest.warns(UserWarning, match="not meant to be stored in the FMR"),
        pytest.raises(errors.Invalid, match="no maintainable artefact"),
    ):
        client.put_structures([availability_constraint])

    # No request is sent
    assert respx_mock.calls.call_count == 0


@pytest.mark.xml
def test_structure_maintenance_sdmx_ml(
    respx_mock, end_point_in, end_point_out_structure, user, pwd
):
    # SDMX-ML 2.1 keeps the finality of a structure with a two-part version
    cd = Code("A", name="Code A")
    cl = Codelist("CL", agency="TEST", name="CL", is_final=True, items=(cd,))
    respx_mock.post(end_point_out_structure).mock(
        return_value=httpx.Response(200)
    )
    client = RegistryMaintenanceClient(end_point_in, user, pwd)

    client.put_structures([cl], structure_format=Format.STRUCTURE_SDMX_ML_2_1)

    request = respx_mock.calls[0].request
    assert request.headers["Content-Type"] == "application/xml"
    assert read_sdmx(request.content.decode()).structures[0].is_final is True


def test_delete_structures_dependents_first(
    respx_mock, structure, end_point_in, end_point_out_structure, user, pwd
):
    respx_mock.delete(url__startswith=end_point_out_structure).mock(
        return_value=httpx.Response(
            200, headers={"Set-Cookie": "JSESSIONID=abc; Path=/"}
        )
    )
    client = RegistryMaintenanceClient(end_point_in, user, pwd)

    client.delete_structure(
        [
            structure,
            "urn:sdmx:org.sdmx.infomodel.datastructure."
            "DataStructure=TEST:DSD(1.0)",
            Reference(
                sdmx_type="Dataflow", agency="TEST", id="DF", version="1.0"
            ),
        ]
    )

    assert [str(c.request.url) for c in respx_mock.calls] == [
        f"{end_point_out_structure}/dataflow/TEST/DF/1.0",
        f"{end_point_out_structure}/datastructure/TEST/DSD/1.0",
        f"{end_point_out_structure}/codelist/TEST/CL_TEST/1.0",
    ]
    # The deletions share a client, so the session cookie is sent back
    assert [c.request.headers.get("Cookie") for c in respx_mock.calls] == [
        None,
        "JSESSIONID=abc",
        "JSESSIONID=abc",
    ]
    assert respx_mock.calls[0].request.headers["Authorization"] == (
        __compute_pwd(user, pwd)
    )


def test_delete_structure_refused(
    respx_mock, end_point_in, end_point_out_structure, user, pwd
):
    msg = "Codelist TEST:CL(1.0) is referenced by DataStructure TEST:DSD(1.0)"
    respx_mock.delete(url__startswith=end_point_out_structure).mock(
        return_value=httpx.Response(400, text=msg)
    )
    client = RegistryMaintenanceClient(end_point_in, user, pwd)

    with pytest.raises(errors.Invalid, match="referenced by DataStructure"):
        client.delete_structure(
            ["Codelist=TEST:CL(1.0)", "Codelist=TEST:X(1.0)"]
        )

    assert respx_mock.calls.call_count == 1


@pytest.mark.parametrize("urn", ["CL_TEST", "Code=TEST:CL_TEST(1.0).A"])
def test_delete_structure_invalid_reference(urn, end_point_in, user, pwd):
    client = RegistryMaintenanceClient(end_point_in, user, pwd)

    with pytest.raises(errors.Invalid, match="Expected the URN"):
        client.delete_structure(urn)


@pytest.mark.asyncio
async def test_async_put_structures_warns_as_a_task(
    respx_mock,
    structure,
    availability_constraint,
    end_point_in,
    end_point_out_structure,
    access_token,
):
    respx_mock.post(end_point_out_structure).mock(
        return_value=httpx.Response(200)
    )
    client = AsyncRegistryMaintenanceClient(
        end_point_in, access_token=access_token
    )

    with pytest.warns(UserWarning, match="not meant to be stored") as record:
        await asyncio.gather(
            client.put_structures([structure, availability_constraint])
        )

    # A task has no caller in the stack: the warning points at the client
    assert record[0].filename == maintenance.__file__


@pytest.mark.asyncio
async def test_async_maintenance(
    respx_mock,
    structure,
    availability_constraint,
    report,
    end_point_in,
    end_point_out_structure,
    end_point_out_report,
    access_token,
):
    respx_mock.post(end_point_out_structure).mock(
        return_value=httpx.Response(200)
    )
    respx_mock.post(end_point_out_report).mock(
        return_value=httpx.Response(200)
    )
    respx_mock.delete(url__startswith=end_point_out_structure).mock(
        return_value=httpx.Response(
            200, headers={"Set-Cookie": "JSESSIONID=abc; Path=/"}
        )
    )
    client = AsyncRegistryMaintenanceClient(
        end_point_in, access_token=access_token
    )

    with pytest.warns(
        UserWarning, match="not meant to be stored in the FMR"
    ) as record:
        await client.put_structures(
            [structure, availability_constraint],
            action=StructureAction.Merge,
        )
    await client.put_metadata_reports([report])
    await client.delete_structure([structure, "Dataflow=TEST:DF(1.0)"])

    assert isinstance(client, AsyncRegistryTransactionsClient)
    assert record[0].filename == __file__
    request = respx_mock.calls[0].request
    assert request.headers["Action"] == "Merge"
    assert request.headers["Authorization"] == f"Bearer {access_token}"
    assert request.headers["Content-Type"] == "application/json"
    assert [
        (c.request.method, str(c.request.url)) for c in respx_mock.calls
    ] == [
        ("POST", end_point_out_structure),
        ("POST", end_point_out_report),
        ("DELETE", f"{end_point_out_structure}/dataflow/TEST/DF/1.0"),
        ("DELETE", f"{end_point_out_structure}/codelist/TEST/CL_TEST/1.0"),
    ]
    # The deletions share a client, so the session cookie is sent back
    assert [c.request.headers.get("Cookie") for c in respx_mock.calls] == [
        None,
        None,
        None,
        "JSESSIONID=abc",
    ]
