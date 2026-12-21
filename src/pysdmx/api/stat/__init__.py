"""Download and submission connectors for SDMX .Stat Suite services."""

from __future__ import annotations

import asyncio
import csv
import json
import re
import time
from enum import Enum
from io import BytesIO, StringIO
from typing import (
    TYPE_CHECKING,
    Any,
    AsyncGenerator,
    Generator,
    Iterable,
    Literal,
    Mapping,
    NamedTuple,
    NoReturn,
    Optional,
    Sequence,
    Union,
)

import httpx
from msgspec import Struct, structs

from pysdmx import errors
from pysdmx.api.dc import BasicConnector
from pysdmx.api.dc.util import prepare_basic_data_query
from pysdmx.api.fmr import (
    AsyncRegistryClient,
    DataflowDetails,
    RegistryClient,
)
from pysdmx.api.qb import (
    ApiVersion,
    AsyncRestService,
    DataFormat,
    RestService,
    SchemaContext,
    StructureDetail,
    StructureFormat,
    StructureQuery,
    StructureReference,
    StructureType,
)
from pysdmx.io import read_sdmx
from pysdmx.io.format import Format
from pysdmx.io.writer import write_sdmx
from pysdmx.model import (
    AgencyScheme,
    Categorisation,
    CategoryScheme,
    Codelist,
    ConceptScheme,
    Dataflow,
    DataProviderScheme,
    DataStructureDefinition,
    Hierarchy,
    Metadataflow,
    MetadataProviderScheme,
    MetadataProvisionAgreement,
    MetadataStructure,
    MultiRepresentationMap,
    ProvisionAgreement,
    RepresentationMap,
    StructureMap,
    TransformationScheme,
)
from pysdmx.model.__base import (
    ItemReference,
    MaintainableArtefact,
    Reference,
)
from pysdmx.model.dataset import ActionType, Dataset
from pysdmx.util import (
    experimental,
    parse_flow_urn,
    parse_urn,
)
from pysdmx.util._net_utils import BearerAuth, map_httpx_errors

if TYPE_CHECKING:  # pragma: no cover
    from pysdmx.api.dc import MaintainableIdentification
    from pysdmx.api.dc.query import BasicFilter
    from pysdmx.model import (
        Agency,
        DataflowInfo,
        DataProvider,
        MetadataReport,
        Schema,
    )


# The types of structures that .Stat Suite holds, in the order in which
# they are deleted. A type references only types that come after it, so
# the dependents go first.
_DELETION_ORDER = (
    "categorisation",
    "dataconstraint",
    "contentconstraint",
    "structureset",
    "provisionagreement",
    "metadataflow",
    "dataflow",
    "datastructure",
    "metadatastructure",
    "hierarchicalcodelist",
    "conceptscheme",
    "codelist",
    "categoryscheme",
    "agencyscheme",
    "dataproviderscheme",
    "dataconsumerscheme",
)
_DELETION_RANK = {t: i for i, t in enumerate(_DELETION_ORDER)}


def _deletion_rank(ref: Reference) -> int:
    """Return the position of the type of ``ref`` in a deletion.

    A type that .Stat Suite does not hold goes first, so that the
    service rejects it before anything is deleted.
    """
    return _DELETION_RANK.get(ref.sdmx_type.lower(), -1)


def _maintainable_ref(urn: str, title: str, example: str) -> Reference:
    """Return the reference that the URN of a maintainable artefact gives.

    Args:
        urn: The URN, short or full.
        title: The title of the error raised for any other string.
        example: The short URN that the error gives as an example.

    Raises:
        errors.Invalid: If ``urn`` is not the URN of a maintainable
            artefact.
    """
    try:
        ref: Optional[Union[ItemReference, Reference]] = parse_urn(urn)
    except errors.Invalid:
        ref = None
    if not isinstance(ref, Reference):
        raise errors.Invalid(
            title,
            "Expected the URN of a maintainable artefact, like "
            f"{example!r}; got {urn!r}.",
        )
    return ref


class SubmissionResult(Struct, frozen=True, repr_omit_defaults=True):
    """Outcome of a .Stat data submission or status poll.

    Attributes:
        success: Whether the operation succeeded.
        message: The service message (or raw body when not JSON).
        request_id: The async transaction id, when known.
        execution_status: The status poll's execution status, if any.
        outcome: The status poll's outcome, if any.
        logs: Any log lines returned by a status poll.
    """

    success: bool
    message: str = ""
    request_id: Optional[int] = None
    execution_status: Optional[str] = None
    outcome: Optional[str] = None
    logs: tuple[str, ...] = ()


class StructureSubmissionResult(Struct, frozen=True, repr_omit_defaults=True):
    """Outcome of a .Stat structure submission or deletion.

    Attributes:
        success: True when every reported artefact code is 200/201. A
            submission reporting no artefact is not a success; a
            deletion is, as its HTTP status alone confirms it.
        messages: The per-artefact messages the service returned.
    """

    success: bool
    messages: tuple[str, ...] = ()


def _submission_from_import(text: str) -> SubmissionResult:
    """Parse a Transfer ``OperationResult`` (import/delete ack)."""
    try:
        payload = json.loads(text)
    except ValueError:
        return SubmissionResult(success=False, message=text.strip())
    data = payload if isinstance(payload, dict) else {}
    lower = {k.lower(): v for k, v in data.items()}
    message = str(lower.get("message") or "")
    rid = re.search(r"ID\s+(\d+)", message)
    return SubmissionResult(
        # An OperationResult always carries "success"; a body without it
        # is not an acknowledgement, so it is not reported as a success.
        success=bool(lower.get("success", False)),
        message=message,
        request_id=int(rid.group(1)) if rid else lower.get("requestid"),
    )


def _submission_from_status(text: str) -> SubmissionResult:
    """Parse a Transfer ``ImportSummary`` (status poll)."""
    try:
        payload = json.loads(text)
    except ValueError:
        return SubmissionResult(success=False, message=text.strip())
    if not isinstance(payload, dict):
        return SubmissionResult(success=False, message=text.strip())
    lower = {k.lower(): v for k, v in payload.items()}
    outcome = lower.get("outcome")
    # Transfer answers "None" while the request has no outcome yet
    if outcome == "None":
        outcome = None
    logs = tuple(
        str(e.get("message") or e) if isinstance(e, dict) else str(e)
        for e in (lower.get("logs") or [])
    )
    return SubmissionResult(
        success=outcome in ("Success", "Warning"),
        message=str(outcome or lower.get("executionstatus") or ""),
        request_id=lower.get("requestid"),
        execution_status=lower.get("executionstatus"),
        outcome=outcome,
        logs=logs,
    )


def _structure_result(
    text: str, empty_ok: bool = False
) -> StructureSubmissionResult:
    """Parse an NSIWS ``SubmitStructureResponse`` error envelope.

    A body reporting no artefact is not a success, unless ``empty_ok``:
    a deletion is confirmed by its HTTP status alone (an HTTP error is
    raised before) and may have no body (204).
    """
    pairs = re.findall(
        r'code="(\d+)"[^>]*>\s*<[^>]*Text[^>]*>(.*?)</', text, re.DOTALL
    )
    codes = [c in {"200", "201"} for c, _ in pairs]
    return StructureSubmissionResult(
        success=all(codes) if codes else empty_ok,
        messages=tuple(t.strip() for _, t in pairs),
    )


class StatEndpoints(str, Enum):
    """Known .Stat Suite deployments, as SDMX-REST v2 base URLs.

    Each value is the deployment's **SDMX-REST v2 API base** -- not its
    Data Explorer web UI -- ready to pass to :class:`StatConnector`. The
    first group is anonymously readable. The second group points at a
    real endpoint that needs one extra step (an API key, a valid TLS
    certificate, or the service's backend to be up), noted per entry;
    passing it as-is will not work until that condition is met.

    All base URLs were confirmed live against each deployment's
    ``structure/dataflow`` endpoint; the second group needs its noted
    prerequisite before it returns data.
    """

    # Verified public SDMX-REST v2 bases (anonymous reads).
    OECD = "https://sdmx.oecd.org/public/rest/v2"
    ILO = "https://sdmx.ilo.org/rest/v2"
    ABS = "https://data.api.abs.gov.au/rest/v2"
    PACIFIC = "https://stats-sdmx-disseminate.pacificdata.org/rest/v2"
    STATEC = "https://lustat.statec.lu/rest/v2"
    SIMEL_SV = "https://disseminatesimel.mtps.gob.sv/rest/v2"
    INE_CHILE = "https://sdmx.ine.gob.cl/rest/v2"
    FAO = "https://nsi-release-ro-statsuite.fao.org/rest/v2"
    NBB = "https://nsidisseminate-stat.nbb.be/rest/v2"
    STATCAN_CCEI = "https://energy-information.canada.ca/sdmx/rest/v2"
    STATCAN_CITH = (
        "https://api.statcan.gc.ca/stcshared-partagestc/sdmx/rest/v2"
    )
    SAMOA = "https://data-sdmx-disseminate.sbs.gov.ws/rest/v2"
    FIJI = "https://data-sdmx-disseminate.statsfiji.gov.fj/rest/v2"
    THAI_NSO = "https://ns1-stathub.nso.go.th/rest/v2"
    SWISS_FSO = "https://disseminate.stats.swiss/rest/v2"

    # Real SDMX-REST v2 base, but not anonymously usable as-is.
    # Stats NZ requires an ``Ocp-Apim-Subscription-Key`` request header
    # (register at portal.apis.stats.govt.nz).
    SNZ = "https://api.data.stats.govt.nz/rest/v2"
    # ELSTAT's NSI backend is frequently unavailable (HTTP 500).
    ELSTAT = "https://explore.statistics.gr/elstat-design/rest/v2"
    # Botswana serves SDMX but its TLS certificate has expired; pass
    # ``pem=`` (or otherwise trust the host) to read it.
    BOTSWANA_LMO = "https://sdmx.lmis.hrdc.org.bw/rest/v2"


def _df_search_match(df: Dataflow, term: str) -> bool:
    """Return True if the term appears in the dataflow id/name/desc."""
    fields = (df.id, df.name, df.description)
    return any(term in f.lower() for f in fields if f)


def _df_sort_key(df: Dataflow) -> tuple[str, str, str]:
    """Sort key for a dataflow: (agency, id, version)."""
    agency = str(getattr(df.agency, "id", df.agency))
    return (agency, df.id, df.version)


@experimental
class StatConnector(RegistryClient, BasicConnector):
    """Read connector for .Stat Suite SDMX-REST v2 services.

    Inherits :class:`~pysdmx.api.fmr.RegistryClient`, so its ``get_*``
    methods return the same model objects -- but it reads .Stat's
    SDMX-ML 2.1 and parses it with :func:`~pysdmx.io.read_sdmx` (the FMR
    client's JSON deserializers do not apply). Structure types or
    endpoints .Stat does not serve raise :class:`~pysdmx.errors.Invalid`.

    Adds the SDMX data-discovery-and-retrieval profile
    (:class:`~pysdmx.api.dc.BasicConnector`) that the FMR client does not
    offer -- :meth:`dataflows`, :meth:`dataflow` and :meth:`data` -- with
    the same signatures as the generic ``SdmxConnector``. Reads are
    anonymous unless a bearer ``token`` is supplied.

    Obtain the ``agency``, ``id`` and ``version`` of a dataflow from the
    OECD Data Explorer (https://data-explorer.oecd.org) via its
    "Developer API" button.
    """

    def __init__(
        self,
        api_endpoint: str = StatEndpoints.OECD,
        pem: Optional[str] = None,
        timeout: float = 20.0,
        token: Optional[str] = None,
    ) -> None:
        """Instantiate a .Stat Suite read connector.

        Args:
            api_endpoint: The SDMX-REST v2 entry point. Defaults to the
                OECD public service.
            pem: Optional PEM file with trusted certificate authorities,
                for services using a self-signed certificate.
            timeout: Maximum number of seconds to wait per request.
            token: An optional OAuth2 bearer token, for access-controlled
                deployments; obtain one via a flow in
                :mod:`pysdmx.api.stat.authentication`. Reads are
                anonymous when omitted.
        """
        super().__init__(
            api_endpoint, StructureFormat.SDMX_JSON_2_0_0, pem, timeout
        )
        # .Stat services serve structures as SDMX-ML 2.1 and data as
        # SDMX-CSV; request those (read_sdmx auto-detects on parse).
        # SDMX-ML 2.1 for structures is deliberate -- OECD (the default
        # endpoint) returns 406 for SDMX-JSON structures, and SDMX-ML 2.1
        # is served by every StatEndpoints host.
        self._svc = RestService(
            self.api_endpoint,
            ApiVersion.V2_0_0,
            data_format=DataFormat.SDMX_CSV_2_0_0,
            structure_format=StructureFormat.SDMX_ML_2_1,
            timeout=timeout,
            pem=pem,
            token=token,
        )

    def _structures(self, query: StructureQuery) -> Sequence[Any]:
        """Fetch a structure query and parse it into model artefacts."""
        raw = self._svc.structure(query)
        if not raw:
            # An empty body (HTTP 204 No Content -- e.g. an unknown
            # artefact) is not parseable SDMX; treat it as no artefacts,
            # so _one raises NotFound and _many returns an empty list.
            return ()
        return read_sdmx(BytesIO(raw), validate=False).structures or ()

    def _one(self, query: StructureQuery, typ: Any) -> Any:
        for artefact in self._structures(query):
            if isinstance(artefact, typ):
                return artefact
        raise errors.NotFound(
            "Artefact not found",
            "The service returned no matching artefact.",
        )

    def _many(self, query: StructureQuery, typ: Any) -> Any:
        return [a for a in self._structures(query) if isinstance(a, typ)]

    @staticmethod
    def _unsupported(name: str) -> NoReturn:
        raise errors.Invalid(
            "Not available on .Stat",
            f"'{name}' is not served by .Stat Suite deployments.",
        )

    def get_agencies(self, agency: str) -> Sequence["Agency"]:
        """Get the sub-agencies for the supplied agency."""
        scheme = self._one(self._agencies_q(agency), AgencyScheme)
        return scheme.items

    def get_providers(
        self, agency: str, with_flows: bool = False
    ) -> Sequence["DataProvider"]:
        """Get the data providers for the supplied agency."""
        query = self._providers_q(agency, with_flows)
        return self._one(query, DataProviderScheme).items

    def get_metadata_providers(
        self, agency: str, with_flows: bool = False
    ) -> Sequence["DataProvider"]:
        """Get the metadata providers for the supplied agency."""
        query = self._metadata_providers_q(agency, with_flows)
        return self._one(query, MetadataProviderScheme).items

    def get_categories(
        self, agency: str, id: str, version: str = "~"
    ) -> CategoryScheme:
        """Get the category scheme matching the parameters."""
        query = self._categories_q(agency, id, version)
        return self._one(query, CategoryScheme)

    def get_categorisation(
        self, agency: str, id: str, version: str = "~"
    ) -> Categorisation:
        """Get the categorisation matching the parameters."""
        query = self._categorisation_q(agency, id, version)
        return self._one(query, Categorisation)

    def get_provision_agreement(
        self, agency: str, id: str, version: str = "~"
    ) -> ProvisionAgreement:
        """Get the provision agreement matching the parameters."""
        query = self._pa_q(agency, id, version)
        return self._one(query, ProvisionAgreement)

    def get_codes(self, agency: str, id: str, version: str = "~") -> Codelist:
        """Get the codelist matching the parameters."""
        return self._one(self._codes_cl_q(agency, id, version), Codelist)

    def get_concepts(
        self, agency: str, id: str, version: str = "~"
    ) -> ConceptScheme:
        """Get the concept scheme matching the parameters."""
        return self._one(self._concepts_q(agency, id, version), ConceptScheme)

    def get_schema(
        self,
        context: Union[
            SchemaContext,
            Literal["dataflow", "datastructure", "provisionagreement"],
        ],
        agency: str,
        id: str,
        version: str,
    ) -> "Schema":
        """Not served by .Stat (no SDMX-REST ``/schema`` endpoint)."""
        self._unsupported("get_schema")

    def get_dataflow_details(
        self,
        agency: str,
        id: str,
        version: str = "~",
        detail: Union[
            DataflowDetails,
            Literal["all", "core", "providers", "schema"],
        ] = DataflowDetails.ALL,
    ) -> "DataflowInfo":
        """Not served by .Stat."""
        self._unsupported("get_dataflow_details")

    def get_dataflows(
        self, agency: str = "*", id: str = "*", version: str = "~"
    ) -> Sequence[Dataflow]:
        """Get the dataflow(s) matching the parameters."""
        return self._many(self._dataflows_q(agency, id, version), Dataflow)

    def get_data_structures(
        self, agency: str = "*", id: str = "*", version: str = "~"
    ) -> Sequence[DataStructureDefinition]:
        """Get the data structure(s) matching the parameters."""
        query = self._data_structures_q(agency, id, version)
        return self._many(query, DataStructureDefinition)

    def get_hierarchy(
        self, agency: str, id: str, version: str = "~"
    ) -> Hierarchy:
        """Get the hierarchy matching the parameters."""
        return self._one(self._hierarchy_q(agency, id, version), Hierarchy)

    def get_report(
        self, provider: str, id: str, version: str = "~"
    ) -> "MetadataReport":
        """Not served by .Stat."""
        self._unsupported("get_report")

    def get_reports(
        self,
        artefact_type: str,
        agency: str,
        id: str,
        version: str = "~",
    ) -> Sequence["MetadataReport"]:
        """Not served by .Stat."""
        self._unsupported("get_reports")

    def get_metadata_structures(
        self, agency: str = "*", id: str = "*", version: str = "~"
    ) -> Sequence[MetadataStructure]:
        """Get the metadata structure(s) matching the parameters."""
        query = self._msds_q(agency, id, version)
        return self._many(query, MetadataStructure)

    def get_metadataflows(
        self, agency: str = "*", id: str = "*", version: str = "~"
    ) -> Sequence[Metadataflow]:
        """Get the metadataflow(s) matching the parameters."""
        query = self._metadataflows_q(agency, id, version)
        return self._many(query, Metadataflow)

    def get_metadata_provision_agreement(
        self, agency: str, id: str, version: str = "~"
    ) -> MetadataProvisionAgreement:
        """Get the metadata provision agreement matching the parameters."""
        query = self._mpa_q(agency, id, version)
        return self._one(query, MetadataProvisionAgreement)

    def get_mapping(
        self, agency: str, id: str, version: str = "~"
    ) -> StructureMap:
        """Get the structure map matching the parameters."""
        return self._one(self._mapping_q(agency, id, version), StructureMap)

    def get_code_map(
        self, agency: str, id: str, version: str = "~"
    ) -> Union[MultiRepresentationMap, RepresentationMap]:
        """Get the representation map matching the parameters."""
        query = self._code_map_q(agency, id, version)
        return self._one(query, (MultiRepresentationMap, RepresentationMap))

    def get_vtl_transformation_scheme(
        self, agency: str, id: str, version: str = "~"
    ) -> TransformationScheme:
        """Get the VTL transformation scheme matching the parameters."""
        query = self._vtl_ts_q(agency, id, version)
        return self._one(query, TransformationScheme)

    def dataflows(
        self, search_term: Optional[str] = None
    ) -> tuple[Dataflow, ...]:
        """List available dataflows (SDMX data-discovery profile).

        Implements the ``dataflows`` method of the SDMX "data discovery
        and retrieval" profile (:class:`~pysdmx.api.dc.BasicConnector`).
        The dataflows are retrieved as complete stubs
        (``detail=allcompletestubs``), as prescribed by the profile's
        Structure Catalogue step.

        Args:
            search_term: If set, only dataflows whose id, name or
                description contains the term (case-insensitive) are
                returned.

        Returns:
            The matching dataflows, sorted by agency, id and version.
        """
        query = StructureQuery(
            StructureType.DATAFLOW,
            detail=StructureDetail.ALL_COMPLETE_STUBS,
        )
        flows = list(self._many(query, Dataflow))
        if search_term:
            term = search_term.strip().lower()
            if term:
                flows = [f for f in flows if _df_search_match(f, term)]
        return tuple(sorted(flows, key=_df_sort_key))

    def data(
        self,
        dataflow: Union[str, MaintainableIdentification],
        filters: Optional[Union[BasicFilter, str]] = None,
    ) -> Generator[dict[str, Any], None, None]:
        """Get data for a dataflow (SDMX data-discovery profile).

        Implements the ``data`` method of the SDMX "data discovery and
        retrieval" profile (:class:`~pysdmx.api.dc.BasicConnector`),
        yielding the observations as dictionaries.

        Args:
            dataflow: The dataflow to query -- a short or full URN, or any
                object implementing ``MaintainableIdentification`` (e.g. a
                ``Dataflow`` or ``DataflowRef``).
            filters: The query filters, if any -- a SQL-like string
                (``"FREQ='A' AND REF_AREA='UY'"``), a Python expression, or
                a ``pysdmx.api.dc.query`` filter.

        Yields:
            One dict per observation (the SDMX-CSV rows).
        """
        query = prepare_basic_data_query(dataflow, filters)
        raw = self._svc.data(query)
        reader = csv.DictReader(StringIO(raw.decode("utf-8")))
        for row in reader:
            yield row

    def dataflow(
        self,
        dataflow: Union[str, MaintainableIdentification],
        filters: Optional[Union[BasicFilter, str]] = None,
    ) -> Dataflow:
        """Get a dataflow and its structure (SDMX data-discovery profile).

        Implements the ``dataflow`` method of the SDMX "data discovery
        and retrieval" profile (:class:`~pysdmx.api.dc.BasicConnector`),
        returning the dataflow together with its data structure.

        Args:
            dataflow: The dataflow -- a short or full URN, the
                ``agency:id(version)`` shorthand, or any object
                implementing ``MaintainableIdentification`` (e.g. a
                ``Dataflow`` or ``DataflowRef``).
            filters: Not supported on .Stat. .Stat does not serve the
                SDMX-JSON availability the profile relies on (it returns
                HTTP 500, while SDMX-ML returns a raw content
                constraint), so passing filters raises
                :class:`~pysdmx.errors.Invalid`; use :meth:`data` to
                query filtered data.

        Returns:
            The dataflow with its data structure.
        """
        if filters is not None:
            raise errors.Invalid(
                "Availability filtering not supported",
                "Scoping a dataflow by availability filters is not "
                "supported on .Stat. Use data(dataflow, filters) to "
                "query filtered data instead.",
            )
        if isinstance(dataflow, str):
            try:
                ref: Any = parse_urn(dataflow)
            except errors.Invalid:
                ref = parse_flow_urn(dataflow)
        else:
            ref = dataflow
        agency = getattr(ref.agency, "id", ref.agency)
        query = StructureQuery(
            StructureType.DATAFLOW,
            agency,
            ref.id,
            ref.version,
            detail=StructureDetail.FULL,
            references=StructureReference.DESCENDANTS,
        )
        return self._one(query, Dataflow)


@experimental
class AsyncStatConnector(AsyncRegistryClient):
    """Asynchronous read connector for .Stat Suite SDMX-REST v2 services.

    The async counterpart of :class:`StatConnector`: inherits
    :class:`~pysdmx.api.fmr.AsyncRegistryClient`, reads .Stat's SDMX-ML
    2.1 and parses it with :func:`~pysdmx.io.read_sdmx`, and raises
    :class:`~pysdmx.errors.Invalid` for endpoints .Stat does not serve.
    Adds the async data-discovery-and-retrieval profile: :meth:`dataflows`,
    :meth:`dataflow` and :meth:`data`. Reads are anonymous unless a bearer
    ``token`` is supplied.
    """

    def __init__(
        self,
        api_endpoint: str = StatEndpoints.OECD,
        pem: Optional[str] = None,
        timeout: float = 20.0,
        token: Optional[str] = None,
    ) -> None:
        """Instantiate an async .Stat Suite read connector.

        Args:
            api_endpoint: The SDMX-REST v2 entry point. Defaults to the
                OECD public service.
            pem: Optional PEM file with trusted certificate authorities,
                for services using a self-signed certificate.
            timeout: Maximum number of seconds to wait per request.
            token: An optional OAuth2 bearer token, for access-controlled
                deployments; obtain one via a flow in
                :mod:`pysdmx.api.stat.authentication`. Reads are
                anonymous when omitted.
        """
        super().__init__(
            api_endpoint, StructureFormat.SDMX_JSON_2_0_0, pem, timeout
        )
        # .Stat services serve structures as SDMX-ML 2.1 and data as
        # SDMX-CSV; request those (read_sdmx auto-detects on parse).
        # SDMX-ML 2.1 for structures is deliberate -- OECD (the default
        # endpoint) returns 406 for SDMX-JSON structures, and SDMX-ML 2.1
        # is served by every StatEndpoints host.
        self._svc = AsyncRestService(
            self.api_endpoint,
            ApiVersion.V2_0_0,
            data_format=DataFormat.SDMX_CSV_2_0_0,
            structure_format=StructureFormat.SDMX_ML_2_1,
            timeout=timeout,
            pem=pem,
            token=token,
        )

    async def _structures(self, query: StructureQuery) -> Sequence[Any]:
        """Fetch a structure query and parse it into model artefacts."""
        raw = await self._svc.structure(query)
        if not raw:
            # An empty body (HTTP 204 No Content -- e.g. an unknown
            # artefact) is not parseable SDMX; treat it as no artefacts,
            # so _one raises NotFound and _many returns an empty list.
            return ()
        return read_sdmx(BytesIO(raw), validate=False).structures or ()

    async def _one(self, query: StructureQuery, typ: Any) -> Any:
        for artefact in await self._structures(query):
            if isinstance(artefact, typ):
                return artefact
        raise errors.NotFound(
            "Artefact not found",
            "The service returned no matching artefact.",
        )

    async def _many(self, query: StructureQuery, typ: Any) -> Any:
        found = await self._structures(query)
        return [a for a in found if isinstance(a, typ)]

    @staticmethod
    def _unsupported(name: str) -> NoReturn:
        raise errors.Invalid(
            "Not available on .Stat",
            f"'{name}' is not served by .Stat Suite deployments.",
        )

    async def get_agencies(self, agency: str) -> Sequence["Agency"]:
        """Get the sub-agencies for the supplied agency."""
        scheme = await self._one(self._agencies_q(agency), AgencyScheme)
        return scheme.items

    async def get_providers(
        self, agency: str, with_flows: bool = False
    ) -> Sequence["DataProvider"]:
        """Get the data providers for the supplied agency."""
        query = self._providers_q(agency, with_flows)
        scheme = await self._one(query, DataProviderScheme)
        return scheme.items

    async def get_metadata_providers(
        self, agency: str, with_flows: bool = False
    ) -> Sequence["DataProvider"]:
        """Get the metadata providers for the supplied agency."""
        query = self._metadata_providers_q(agency, with_flows)
        scheme = await self._one(query, MetadataProviderScheme)
        return scheme.items

    async def get_categories(
        self, agency: str, id: str, version: str = "~"
    ) -> CategoryScheme:
        """Get the category scheme matching the parameters."""
        query = self._categories_q(agency, id, version)
        return await self._one(query, CategoryScheme)

    async def get_categorisation(
        self, agency: str, id: str, version: str = "~"
    ) -> Categorisation:
        """Get the categorisation matching the parameters."""
        query = self._categorisation_q(agency, id, version)
        return await self._one(query, Categorisation)

    async def get_provision_agreement(
        self, agency: str, id: str, version: str = "~"
    ) -> ProvisionAgreement:
        """Get the provision agreement matching the parameters."""
        query = self._pa_q(agency, id, version)
        return await self._one(query, ProvisionAgreement)

    async def get_codes(
        self, agency: str, id: str, version: str = "~"
    ) -> Codelist:
        """Get the codelist matching the parameters."""
        query = self._codes_cl_q(agency, id, version)
        return await self._one(query, Codelist)

    async def get_concepts(
        self, agency: str, id: str, version: str = "~"
    ) -> ConceptScheme:
        """Get the concept scheme matching the parameters."""
        query = self._concepts_q(agency, id, version)
        return await self._one(query, ConceptScheme)

    async def get_schema(
        self,
        context: Union[
            SchemaContext,
            Literal["dataflow", "datastructure", "provisionagreement"],
        ],
        agency: str,
        id: str,
        version: str,
    ) -> "Schema":
        """Not served by .Stat (no SDMX-REST ``/schema`` endpoint)."""
        self._unsupported("get_schema")

    async def get_dataflow_details(
        self,
        agency: str,
        id: str,
        version: str = "~",
        detail: Union[
            DataflowDetails,
            Literal["all", "core", "providers", "schema"],
        ] = DataflowDetails.ALL,
    ) -> "DataflowInfo":
        """Not served by .Stat."""
        self._unsupported("get_dataflow_details")

    async def get_dataflows(
        self, agency: str = "*", id: str = "*", version: str = "~"
    ) -> Sequence[Dataflow]:
        """Get the dataflow(s) matching the parameters."""
        query = self._dataflows_q(agency, id, version)
        return await self._many(query, Dataflow)

    async def get_data_structures(
        self, agency: str = "*", id: str = "*", version: str = "~"
    ) -> Sequence[DataStructureDefinition]:
        """Get the data structure(s) matching the parameters."""
        query = self._data_structures_q(agency, id, version)
        return await self._many(query, DataStructureDefinition)

    async def get_hierarchy(
        self, agency: str, id: str, version: str = "~"
    ) -> Hierarchy:
        """Get the hierarchy matching the parameters."""
        query = self._hierarchy_q(agency, id, version)
        return await self._one(query, Hierarchy)

    async def get_report(
        self, provider: str, id: str, version: str = "~"
    ) -> "MetadataReport":
        """Not served by .Stat."""
        self._unsupported("get_report")

    async def get_reports(
        self,
        artefact_type: str,
        agency: str,
        id: str,
        version: str = "~",
    ) -> Sequence["MetadataReport"]:
        """Not served by .Stat."""
        self._unsupported("get_reports")

    async def get_metadata_structures(
        self, agency: str = "*", id: str = "*", version: str = "~"
    ) -> Sequence[MetadataStructure]:
        """Get the metadata structure(s) matching the parameters."""
        query = self._msds_q(agency, id, version)
        return await self._many(query, MetadataStructure)

    async def get_metadataflows(
        self, agency: str = "*", id: str = "*", version: str = "~"
    ) -> Sequence[Metadataflow]:
        """Get the metadataflow(s) matching the parameters."""
        query = self._metadataflows_q(agency, id, version)
        return await self._many(query, Metadataflow)

    async def get_metadata_provision_agreement(
        self, agency: str, id: str, version: str = "~"
    ) -> MetadataProvisionAgreement:
        """Get the metadata provision agreement matching the parameters."""
        query = self._mpa_q(agency, id, version)
        return await self._one(query, MetadataProvisionAgreement)

    async def get_mapping(
        self, agency: str, id: str, version: str = "~"
    ) -> StructureMap:
        """Get the structure map matching the parameters."""
        query = self._mapping_q(agency, id, version)
        return await self._one(query, StructureMap)

    async def get_code_map(
        self, agency: str, id: str, version: str = "~"
    ) -> Union[MultiRepresentationMap, RepresentationMap]:
        """Get the representation map matching the parameters."""
        query = self._code_map_q(agency, id, version)
        return await self._one(
            query, (MultiRepresentationMap, RepresentationMap)
        )

    async def get_vtl_transformation_scheme(
        self, agency: str, id: str, version: str = "~"
    ) -> TransformationScheme:
        """Get the VTL transformation scheme matching the parameters."""
        query = self._vtl_ts_q(agency, id, version)
        return await self._one(query, TransformationScheme)

    async def dataflows(
        self, search_term: Optional[str] = None
    ) -> tuple[Dataflow, ...]:
        """List available dataflows (SDMX data-discovery profile).

        Async counterpart of :meth:`StatConnector.dataflows`.

        Args:
            search_term: If set, only dataflows whose id, name or
                description contains the term (case-insensitive) are
                returned.

        Returns:
            The matching dataflows, sorted by agency, id and version.
        """
        query = StructureQuery(
            StructureType.DATAFLOW,
            detail=StructureDetail.ALL_COMPLETE_STUBS,
        )
        flows = list(await self._many(query, Dataflow))
        if search_term:
            term = search_term.strip().lower()
            if term:
                flows = [f for f in flows if _df_search_match(f, term)]
        return tuple(sorted(flows, key=_df_sort_key))

    async def data(
        self,
        dataflow: Union[str, MaintainableIdentification],
        filters: Optional[Union[BasicFilter, str]] = None,
    ) -> AsyncGenerator[dict[str, Any], None]:
        """Get data for a dataflow (SDMX data-discovery profile).

        Async counterpart of :meth:`StatConnector.data`, yielding the
        observations as dictionaries.

        Args:
            dataflow: The dataflow to query -- a short or full URN, or any
                object implementing ``MaintainableIdentification``.
            filters: The query filters, if any (see
                :meth:`StatConnector.data`).

        Yields:
            One dict per observation (the SDMX-CSV rows).
        """
        query = prepare_basic_data_query(dataflow, filters)
        raw = await self._svc.data(query)
        reader = csv.DictReader(StringIO(raw.decode("utf-8")))
        for row in reader:
            yield row

    async def dataflow(
        self,
        dataflow: Union[str, MaintainableIdentification],
        filters: Optional[Union[BasicFilter, str]] = None,
    ) -> Dataflow:
        """Get a dataflow and its structure (SDMX data-discovery profile).

        Async counterpart of :meth:`StatConnector.dataflow`.

        Args:
            dataflow: The dataflow -- a short/full URN, the
                ``agency:id(version)`` shorthand, or a
                ``MaintainableIdentification``.
            filters: Not supported on .Stat (raises
                :class:`~pysdmx.errors.Invalid`); use :meth:`data`.

        Returns:
            The dataflow with its data structure.
        """
        if filters is not None:
            raise errors.Invalid(
                "Availability filtering not supported",
                "Scoping a dataflow by availability filters is not "
                "supported on .Stat. Use data(dataflow, filters) to "
                "query filtered data instead.",
            )
        if isinstance(dataflow, str):
            try:
                ref: Any = parse_urn(dataflow)
            except errors.Invalid:
                ref = parse_flow_urn(dataflow)
        else:
            ref = dataflow
        agency = getattr(ref.agency, "id", ref.agency)
        query = StructureQuery(
            StructureType.DATAFLOW,
            agency,
            ref.id,
            ref.version,
            detail=StructureDetail.FULL,
            references=StructureReference.DESCENDANTS,
        )
        return await self._one(query, Dataflow)


# The execution statuses of a finished data submission
_TERMINAL = frozenset({"Completed", "Failed", "TimedOut", "Canceled"})


class _Request(NamedTuple):
    """A request to a .Stat Suite service.

    It has one body style: a raw ``content`` body (with ``content_type``),
    or form ``data`` optionally combined with multipart ``files`` (the
    client sets the content type itself, with the multipart boundary).
    """

    method: str
    url: str
    content: Optional[str] = None
    content_type: Optional[str] = None
    data: Optional[Mapping[str, str]] = None
    files: Optional[Mapping[str, Any]] = None

    @property
    def headers(self) -> dict[str, str]:
        """The headers of the request."""
        return {"Content-Type": self.content_type} if self.content_type else {}


class _StatUploaderBase:
    """The requests and responses of the .Stat Suite uploaders."""

    def __init__(
        self,
        nsi_endpoint: str,
        transfer_endpoint: str,
        dataspace: Optional[str] = None,
        token: Optional[str] = None,
        pem: Optional[str] = None,
        timeout: Optional[float] = 60.0,
    ) -> None:
        """Instantiate a .Stat Suite submission connector.

        Args:
            nsi_endpoint: The NSI web service entry point used for
                structure submission (host of ``/rest/structure``).
            transfer_endpoint: The Transfer service entry point,
                INCLUDING the API-version segment, e.g.
                ``https://transfer-demo.siscc.org/3`` (the service
                versions its routes: ``/3/import/sdmxFile``,
                ``/3/status/request``).
            dataspace: The default .Stat data space that data submission
                and status polling target (e.g. ``"design"``). May be
                overridden per call; one of the two is required by those
                operations.
            token: An OAuth2 bearer token. Required for every submission
                and status call; obtain one via a flow in
                :mod:`pysdmx.api.stat.authentication` (e.g.
                ``KeycloakDeviceAuthentication(...).get_token()``).
            pem: Optional PEM file with trusted certificate authorities,
                for services using a self-signed certificate.
            timeout: Maximum number of seconds to wait per request.
        """
        self._nsi = nsi_endpoint.rstrip("/")
        self._transfer = transfer_endpoint.rstrip("/")
        self._dataspace = dataspace
        self._token = token
        self._ssl = (
            httpx.create_ssl_context(verify=pem)
            if pem
            else httpx.create_ssl_context()
        )
        self._timeout = timeout

    def _resolve_dataspace(self, dataspace: Optional[str]) -> str:
        """Return the per-call or default data space, or raise."""
        space = dataspace if dataspace is not None else self._dataspace
        if space is None:
            raise errors.Invalid(
                "Missing data space",
                "A data space is required for .Stat data submission and "
                "status polling. Pass dataspace=... to the method or the "
                "constructor.",
            )
        return space

    def _auth(self) -> BearerAuth:
        """Return the bearer authentication of the requests.

        Raises:
            errors.Unauthorized: If no token was configured.
        """
        if self._token is None:
            raise errors.Unauthorized(
                "Missing token",
                "A bearer token is required for .Stat submission "
                "operations. Pass token=..., e.g. obtained from a flow "
                "in pysdmx.api.stat.authentication.",
            )
        return BearerAuth(self._token)

    @staticmethod
    def _checked(response: httpx.Response, url: str) -> httpx.Response:
        """Return the response if it is successful.

        Raises:
            errors.Unauthorized: If the service rejected the token (HTTP
                401/403).
            httpx.HTTPStatusError: If the service returned another error.
        """
        if response.status_code in (401, 403):
            raise errors.Unauthorized(
                "Unauthorized",
                f"The service rejected the token ({response.status_code}): "
                "it is missing/expired, or lacks permission for the "
                "submitted content or agency (.Stat uses 401 for "
                f"content authorization too). Request: `{url}`.",
            )
        response.raise_for_status()
        return response

    def _structure_request(
        self,
        structures: Union[MaintainableArtefact, Sequence[Any]],
        structure_format: Format,
    ) -> _Request:
        """Return the request submitting structures to the NSI."""
        return _Request(
            "POST",
            f"{self._nsi}/rest/structure",
            content=write_sdmx(structures, structure_format),
            content_type=structure_format.value,
        )

    @staticmethod
    def _datasets(
        dataset: Union[Dataset, Sequence[Dataset]],
    ) -> list[Dataset]:
        """Return the dataset(s) of a call as a list.

        Raises:
            errors.Invalid: If it is an empty sequence.
        """
        datasets = [dataset] if isinstance(dataset, Dataset) else list(dataset)
        if not datasets:
            raise errors.Invalid(
                "Missing dataset",
                "At least one dataset is required; got an empty sequence.",
            )
        return datasets

    def _import_request(
        self,
        dataset: Union[Dataset, Sequence[Dataset]],
        dataspace: Optional[str],
        data_format: Format,
    ) -> _Request:
        """Return the request uploading dataset(s) to the Transfer service.

        Raises:
            errors.Invalid: If there is no dataset, or no data space.
        """
        self._datasets(dataset)
        space = self._resolve_dataspace(dataspace)
        body = write_sdmx(dataset, data_format) or ""
        # The Transfer file part must declare a plain content-type from
        # the service's whitelist (it auto-detects the SDMX format from
        # the bytes); the SDMX media types are rejected there.
        if "csv" in data_format.value:
            filename, file_ct = "data.csv", "text/csv"
        else:
            filename, file_ct = "data.xml", "text/xml"
        return _Request(
            "POST",
            f"{self._transfer}/import/sdmxFile",
            data={"dataspace": space},
            files={"file": (filename, body, file_ct)},
        )

    def _delete_data_request(
        self,
        dataset: Union[Dataset, Sequence[Dataset]],
        dataspace: Optional[str],
    ) -> _Request:
        """Return the request deleting the observations of dataset(s)."""
        marked = [
            structs.replace(d, action=ActionType.Delete)
            for d in self._datasets(dataset)
        ]
        # Delete always uses SDMX-CSV 2.0 (the per-row ACTION column).
        return self._import_request(
            marked if len(marked) > 1 else marked[0],
            dataspace,
            Format.DATA_SDMX_CSV_2_0_0,
        )

    def _deletion_requests(
        self,
        artefacts: Union[
            MaintainableArtefact,
            Reference,
            str,
            Iterable[Union[MaintainableArtefact, Reference, str]],
        ],
    ) -> list[_Request]:
        """Return the requests deleting artefacts, dependents first.

        Raises:
            errors.Invalid: If a reference is not the URN of a
                maintainable artefact.
        """
        items = (
            [artefacts]
            if isinstance(artefacts, (str, MaintainableArtefact, Reference))
            else list(artefacts)
        )
        refs = []
        for item in items:
            urn = (
                item.short_urn
                if isinstance(item, MaintainableArtefact)
                else str(item)
            )
            refs.append(
                _maintainable_ref(
                    urn, "Invalid artefact reference", "Dataflow=MD:DF(1.0)"
                )
            )
        return [
            _Request(
                "DELETE",
                f"{self._nsi}/rest/{ref.sdmx_type.lower()}"
                f"/{ref.agency}/{ref.id}/{ref.version}",
            )
            for ref in sorted(refs, key=_deletion_rank)
        ]

    def _cleanup_request(
        self,
        dsd: Union[str, DataStructureDefinition],
        dataspace: Optional[str],
        cleanup_msd_only: bool,
    ) -> _Request:
        """Return the request clearing a DSD's data-side objects.

        Raises:
            errors.Invalid: If ``dsd`` is not a valid reference, or no
                data space is set.
        """
        space = self._resolve_dataspace(dataspace)
        urn = dsd if isinstance(dsd, str) else dsd.short_urn
        ref = _maintainable_ref(
            urn,
            "Invalid data structure reference",
            "DataStructure=MD:DSD(1.0)",
        )
        # /cleanup/dsd takes a multipart form with the data space and the
        # DSD in agency:id(version) form.
        fields: dict[str, Any] = {
            "dataspace": (None, space),
            "dsd": (None, f"{ref.agency}:{ref.id}({ref.version})"),
        }
        if cleanup_msd_only:
            fields["cleanupMsdOnly"] = (None, "true")
        return _Request(
            "DELETE", f"{self._transfer}/cleanup/dsd", files=fields
        )

    def _status_request(
        self,
        request_id: Optional[Union[int, str]],
        dataspace: Optional[str],
    ) -> _Request:
        """Return the request polling the status of a data submission.

        Raises:
            errors.Invalid: If there is no request id, or no data space.
        """
        if request_id is None:
            raise errors.Invalid(
                "Missing request id",
                "The status of a submission is polled with its request "
                "id; got None (the service acknowledged the submission "
                "without one).",
            )
        space = self._resolve_dataspace(dataspace)
        return _Request(
            "POST",
            f"{self._transfer}/status/request",
            data={"dataspace": space, "id": str(request_id)},
        )

    @staticmethod
    def _polls(wait: bool, attempts: int) -> int:
        """Return how many times the status of a submission is polled.

        Raises:
            errors.Invalid: If ``wait`` is set and ``attempts`` is lower
                than 1.
        """
        if not wait:
            return 1
        if attempts < 1:
            raise errors.Invalid(
                "Invalid attempts",
                "The status is polled at least once when waiting; got "
                f"attempts={attempts}.",
            )
        return attempts

    @staticmethod
    def _accepted(result: StructureSubmissionResult) -> None:
        """Raise if the structure of a submission was not accepted."""
        if not result.success:
            raise errors.Invalid(
                "Structure submission failed",
                "The structure was not accepted, so the data was not "
                f"submitted: {'; '.join(result.messages)}",
            )


@experimental
class StatUploader(_StatUploaderBase):
    """Submit structures and data to a .Stat Suite service.

    .Stat Suite splits submission across two services. Structural
    metadata goes to the **NSI web service**
    (``POST {nsi}/rest/structure``, SDMX-ML 2.1). Data goes to the
    **Transfer service** as a ``multipart/form-data`` upload
    (``POST {transfer}/import/sdmxFile``, file field ``file``) scoped to
    a **data space**; it is asynchronous and returns a transaction id
    polled via ``POST {transfer}/status/request``. Both services require
    an OAuth2 / Keycloak bearer token. Payloads are built with pysdmx's
    :func:`pysdmx.io.write_sdmx`.

    The SDMX action (Append/Replace/Merge/Delete) is carried inside the
    submitted file (the SDMX-CSV 2.0 ``ACTION`` column, or the SDMX-ML
    dataset action), not as a request parameter. A dataflow's structure
    must exist before its data is loaded, so use :meth:`submit`
    (structure first, then data) for a new dataflow.

    This class is standalone (it does not inherit
    :class:`pysdmx.api.dc.rest.SdmxConnector`): submission needs
    authenticated ``POST`` requests, whereas the connector's
    ``RestService`` only performs ``GET`` requests.

    It is the .Stat counterpart of the FMR's
    ``RegistryMaintenanceClient`` but is **not interchangeable** with it.
    That client targets the FMR and takes the SDMX ``StructureAction`` as
    a request parameter, returning ``None`` (raising on failure); this
    one carries the action inside the file, submits data asynchronously
    through the Transfer service, and returns result objects. Roughly,
    :meth:`submit_structure` corresponds to ``put_structures``.
    """

    def _client(self) -> httpx.Client:
        """Return a new client to send requests with."""
        return httpx.Client(verify=self._ssl, follow_redirects=True)

    def _request(
        self, client: httpx.Client, request: _Request
    ) -> httpx.Response:
        """Send an authenticated request with an open client.

        Raises:
            errors.Unauthorized: If no token was configured, or the
                service rejected it (HTTP 401/403).
            errors.Invalid: If the service returned another client error.
            errors.InternalError: If the service returned a server error.
            errors.Unavailable: If the service could not be reached.
        """
        auth = self._auth()
        try:
            response = client.request(
                request.method,
                request.url,
                content=request.content,
                data=request.data,
                files=request.files,
                headers=request.headers,
                auth=auth,
                timeout=self._timeout,
            )
            return self._checked(response, request.url)
        except (httpx.RequestError, httpx.HTTPStatusError) as e:
            map_httpx_errors(e)

    def _send(self, request: _Request) -> httpx.Response:
        """Send an authenticated request with a client of its own."""
        with self._client() as client:
            return self._request(client, request)

    def submit_structure(
        self,
        structures: Union[MaintainableArtefact, Sequence[Any]],
        structure_format: Format = Format.STRUCTURE_SDMX_JSON_2_0_0,
    ) -> StructureSubmissionResult:
        """Submit structural metadata to the NSI web service.

        The artefact(s) are serialized with :func:`write_sdmx` and posted
        to ``{nsi}/rest/structure``. The ``Content-Type`` is taken from
        ``structure_format``.

        Args:
            structures: A maintainable artefact (e.g. a ``Codelist`` or
                ``Dataflow``) or a sequence of maintainable artefacts.
            structure_format: The SDMX structure format to serialize to.
                Defaults to SDMX-JSON 2.0 -- the only format whose writer
                covers **every** SDMX artefact type (the SDMX-ML writers
                do not support the metadata artefacts and have narrower
                type coverage). Override with an SDMX-ML format
                (``STRUCTURE_SDMX_ML_2_1`` / ``3_0`` / ``3_1``) or
                ``STRUCTURE_SDMX_JSON_2_1_0`` for a deployment that
                requires it; :func:`write_sdmx` raises
                :class:`~pysdmx.errors.Invalid` for a type that the chosen
                format cannot serialize.

        Returns:
            A :class:`StructureSubmissionResult` parsed from the NSI
            ``SubmitStructureResponse`` body. A per-artefact failure, or
            a body reporting no artefact at all, surfaces as
            ``success=False`` (with the service messages),
            not as an exception: the service can report a failure inside
            the body even on an HTTP 200 response. The NSI may instead
            reject a submission with an HTTP error (e.g. 422 carrying an
            SDMX error document), which is raised as ``Invalid`` (see
            below) rather than returned -- so check both.

        Raises:
            errors.Invalid: If an artefact type cannot be serialized in
                ``structure_format``, or the service rejects the
                submission with an HTTP client error (e.g. 422).
            errors.Unauthorized: If the token is missing or rejected.
            errors.InternalError: If the service returns a server error.
            errors.Unavailable: If the service cannot be reached.
        """
        request = self._structure_request(structures, structure_format)
        return _structure_result(self._send(request).text)

    def put_structures(
        self,
        artefacts: Union[MaintainableArtefact, Sequence[Any]],
        structure_format: Format = Format.STRUCTURE_SDMX_JSON_2_0_0,
    ) -> StructureSubmissionResult:
        """Submit structures (the .Stat counterpart of ``put_structures``).

        Provided under the same method name and primary ``artefacts``
        parameter as
        :meth:`~pysdmx.api.fmr.maintenance.RegistryMaintenanceClient.put_structures`,
        so a caller can target either client; it delegates to
        :meth:`submit_structure`. The signatures differ where .Stat and the
        FMR genuinely diverge: .Stat returns a
        :class:`StructureSubmissionResult` (not ``None``), builds the SDMX
        message header itself (no ``header`` argument), and handles removal
        via a separate :meth:`delete_structure` (no ``action`` argument); it
        adds ``structure_format`` for per-deployment format selection.

        Args:
            artefacts: A maintainable artefact (e.g. a ``Codelist`` or
                ``Dataflow``) or a sequence of maintainable artefacts.
            structure_format: The SDMX structure format to serialize to
                (see :meth:`submit_structure`).

        Returns:
            The :class:`StructureSubmissionResult` from the submission.

        Raises:
            errors.Invalid: If an artefact cannot be serialized in
                ``structure_format``, or the service rejects the submission.
            errors.Unauthorized: If the token is missing or rejected.
            errors.InternalError: If the service returns a server error.
            errors.Unavailable: If the service cannot be reached.
        """
        return self.submit_structure(artefacts, structure_format)

    def submit_data(
        self,
        dataset: Union[Dataset, Sequence[Dataset]],
        dataspace: Optional[str] = None,
        data_format: Format = Format.DATA_SDMX_CSV_2_0_0,
    ) -> SubmissionResult:
        """Submit data to the Transfer service.

        The dataset is serialized with :func:`write_sdmx` and uploaded as
        a ``multipart/form-data`` request (file field ``file``, plus the
        required ``dataspace`` field) to ``{transfer}/import/sdmxFile``.
        The dataset must be Schema-backed (e.g. produced by
        ``pysdmx.io.get_datasets``); a dataset whose structure is a bare
        URN cannot be written. Its
        schema must reference a **dataflow** (``context="dataflow"``), not
        a data structure: .Stat rejects a datastructure-bound dataset and
        the failure surfaces only at status-poll time (``submit_data``
        uploads it without complaint). The per-row/per-dataset action is
        taken from the file (the SDMX-CSV 2.0 ``ACTION`` column, or the
        SDMX-ML dataset action).

        Submission is asynchronous: the returned ``SubmissionResult``
        carries the transaction id (``request_id``) to pass to
        :meth:`submission_status`.

        Args:
            dataset: A Schema-backed dataset, or a sequence of them.
            dataspace: The target data space; defaults to the one set on
                the connector.
            data_format: The SDMX data format to serialize to -- an
                SDMX-CSV (``DATA_SDMX_CSV_1_0_0`` / ``2_0_0`` / ``2_1_0``)
                or SDMX-ML 2.1/3.0/3.1 data writer. Defaults to SDMX-CSV
                2.0; the Transfer service auto-detects the format.

        Returns:
            A :class:`SubmissionResult` with the acknowledgement
            ``success``, the service ``message``, and the ``request_id``
            (the async transaction id) to poll with
            :meth:`submission_status`.

        Raises:
            errors.Unauthorized: If the token is missing or rejected.
            errors.Invalid: If ``dataset`` is an empty sequence, no data
                space is set, or the service returns a client error.
            errors.InternalError: If the service returns a server error.
            errors.Unavailable: If the service cannot be reached.
        """
        request = self._import_request(dataset, dataspace, data_format)
        return _submission_from_import(self._send(request).text)

    def delete_data(
        self,
        dataset: Union[Dataset, Sequence[Dataset]],
        dataspace: Optional[str] = None,
    ) -> SubmissionResult:
        """Delete data by submitting it with the SDMX Delete action.

        The dataset's observations are uploaded to the Transfer service
        as SDMX-CSV 2.0 with ``ACTION=D`` per row, which deletes the
        matching observations. Asynchronous, like :meth:`submit_data`.

        Args:
            dataset: A Schema-backed dataset (or a sequence of them)
                whose observations (keys) should be deleted.
            dataspace: The target data space; defaults to the one set on
                the connector.

        Returns:
            A :class:`SubmissionResult` with the acknowledgement
            ``success``, the service ``message``, and the ``request_id``
            (the async transaction id) to poll with
            :meth:`submission_status`.

        Raises:
            errors.Unauthorized: If the token is missing or rejected.
            errors.Invalid: If ``dataset`` is an empty sequence, no data
                space is set, or the service returns a client error.
            errors.InternalError: If the service returns a server error.
            errors.Unavailable: If the service cannot be reached.
        """
        request = self._delete_data_request(dataset, dataspace)
        return _submission_from_import(self._send(request).text)

    def delete_structure(
        self,
        artefacts: Union[
            MaintainableArtefact,
            Reference,
            str,
            Iterable[Union[MaintainableArtefact, Reference, str]],
        ],
    ) -> list[StructureSubmissionResult]:
        """Delete structural artefact(s) from the NSI web service.

        Each artefact is deleted with
        ``DELETE {nsi}/rest/{type}/{agency}/{id}/{version}`` (the type
        segment is the lower-cased SDMX type). Accepts a maintainable
        artefact, a :class:`~pysdmx.model.Reference`, a short or full URN
        (e.g. ``"DataConstraint=MD:CR_A_DF(1.0)"``), or a collection of
        them (a list, a set, ...).

        A collection may be given in any order: the artefacts are deleted
        **dependents first**, following a fixed order of types
        (constraints, dataflows, data structures, concept schemes,
        codelists, ...), because the NSI rejects the deletion of an
        artefact that another one still references (``409``). Artefacts
        of the same type are deleted in the order given.

        .Stat dependencies: a data import auto-creates an actual content
        constraint ``CR_A_<dataflow>``. To remove a dataflow, first
        :meth:`delete_data`, then delete that constraint along with the
        dataflow, its DSD and concept scheme.

        Args:
            artefacts: The artefact(s), reference(s) or URN(s), short or
                full, to delete.

        Deletion is fail-fast: on the first error the exception is
        raised and an indeterminate part of the collection may already
        have been deleted (re-run with the remaining artefacts). The NSI
        signals a delete failure with an HTTP status (mapped above)
        rather than an in-body error, but callers may still inspect the
        returned bodies.

        Returns:
            The parsed :class:`StructureSubmissionResult` for each
            artefact, in the order of deletion.

        Raises:
            errors.Unauthorized: If the token is missing or rejected.
            errors.Invalid: If a reference is not the URN of a
                maintainable artefact, or the service returns a client
                error (e.g. a ``409`` because a dependent artefact still
                references it).
            errors.NotFound: If the service reports a missing artefact.
                (Many .Stat NSIs treat DELETE as idempotent and return
                success for an already-absent artefact instead.)
            errors.InternalError: If the service returns a server error.
            errors.Unavailable: If the service cannot be reached.
        """
        requests = self._deletion_requests(artefacts)
        # One client for the batch: the deletions share a connection
        with self._client() as client:
            return [
                _structure_result(
                    self._request(client, request).text, empty_ok=True
                )
                for request in requests
            ]

    def cleanup_dsd(
        self,
        dsd: Union[str, DataStructureDefinition],
        dataspace: Optional[str] = None,
        cleanup_msd_only: bool = False,
    ) -> SubmissionResult:
        """Clear a DSD's data-side objects on the Transfer service.

        Deleting a data structure through the NSI leaves the Transfer
        service's per-DSD data-side objects in place, so re-creating the
        DSD with **changed component types** then fails on import
        (*non-backward-compatible change*). This wraps the Transfer
        ``DELETE {transfer}/cleanup/dsd`` method that drops them; run it
        as the final teardown step, after the NSI deletions.

        Args:
            dsd: The data structure to clean up, as a short or full URN
                (e.g. ``"DataStructure=MD:DSD(1.0)"``) or a
                ``DataStructureDefinition``.
            dataspace: The target data space; defaults to the one set on
                the connector.
            cleanup_msd_only: Clean up only the metadata-structure side.

        Returns:
            The Transfer :class:`SubmissionResult` acknowledgement.

        Raises:
            errors.Unauthorized: If the token is missing or rejected.
            errors.Invalid: If ``dsd`` is not a valid reference, no data
                space is set, or the service returns a client error.
            errors.InternalError: If the service returns a server error.
            errors.Unavailable: If the service cannot be reached.
        """
        request = self._cleanup_request(dsd, dataspace, cleanup_msd_only)
        return _submission_from_import(self._send(request).text)

    def submit(
        self,
        structures: Union[MaintainableArtefact, Sequence[Any]],
        dataset: Union[Dataset, Sequence[Dataset]],
        dataspace: Optional[str] = None,
        structure_format: Format = Format.STRUCTURE_SDMX_JSON_2_0_0,
    ) -> SubmissionResult:
        """Submit the structure(s) first, then the data.

        .Stat Suite requires a dataflow's structure to exist before its
        data can be loaded, so the structure is submitted synchronously
        and only then is the (asynchronous) data submission started.

        Args:
            structures: The structural metadata to submit first.
            dataset: The data to submit once the structure is in place.
            dataspace: The target data space for the data; defaults to
                the one set on the connector.
            structure_format: The SDMX structure format for the structure
                step; passed to :meth:`submit_structure` (defaults to
                SDMX-JSON 2.0 -- see it for the format trade-offs).

        Returns:
            The data submission's :class:`SubmissionResult` (with the
            ``request_id`` to poll with :meth:`submission_status`).

        Raises:
            errors.Unauthorized: If the token is missing or rejected.
            errors.Invalid: If no data space is set (nothing is then
                submitted), if the structure submission was not
                successful (the data is then not submitted), or the
                service returns a client error.
            errors.InternalError: If the service returns a server error.
            errors.Unavailable: If the service cannot be reached.
        """
        # Without a data space the data cannot be submitted: fail before
        # the structures are
        self._resolve_dataspace(dataspace)
        self._accepted(self.submit_structure(structures, structure_format))
        return self.submit_data(dataset, dataspace=dataspace)

    def submission_status(
        self,
        request_id: Optional[Union[int, str]],
        dataspace: Optional[str] = None,
        *,
        wait: bool = False,
        interval: float = 3.0,
        attempts: int = 20,
    ) -> SubmissionResult:
        """Poll the status of an asynchronous data submission.

        Issues ``POST {transfer}/status/request`` with the ``dataspace``
        and ``id`` form fields.

        Args:
            request_id: The transaction id returned by :meth:`submit_data`
                or :meth:`submit` (the ``request_id`` of their result).
            dataspace: The data space the request was submitted to;
                defaults to the one set on the connector.
            wait: When True, poll until the ``execution_status`` is
                terminal (Completed/Failed/TimedOut/Canceled) or
                ``attempts`` is reached.
            interval: Seconds between polls when ``wait`` is True.
            attempts: Maximum number of polls when ``wait`` is True, at
                least 1.

        Returns:
            The parsed :class:`SubmissionResult` (its ``execution_status``
            and ``outcome`` tell you whether the async job succeeded).

        Raises:
            errors.Unauthorized: If the token is missing or rejected.
            errors.Invalid: If ``request_id`` is None, no data space is
                set, ``attempts`` is lower than 1 when waiting, or the
                service returns a client error.
            errors.InternalError: If the service returns a server error.
            errors.Unavailable: If the service cannot be reached.
        """
        polls = self._polls(wait, attempts)
        request = self._status_request(request_id, dataspace)
        for poll in range(polls):
            if poll:
                time.sleep(interval)
            # A client per poll: the service may close a connection that
            # is kept idle between two polls
            result = _submission_from_status(self._send(request).text)
            if result.execution_status in _TERMINAL:
                break
        return result


@experimental
class AsyncStatUploader(_StatUploaderBase):
    """Asynchronous submission connector for .Stat Suite services.

    It takes the arguments of :class:`StatUploader` and has its methods,
    as coroutines: it keeps the event loop free while it waits for the
    services, so that several submissions can be awaited together (e.g.
    with ``asyncio.gather``), and :meth:`submission_status` waits between
    polls with ``asyncio.sleep``. Writing the structures and data to SDMX
    (:func:`pysdmx.io.write_sdmx`) still runs on the event loop.
    """

    def _client(self) -> httpx.AsyncClient:
        """Return a new client to send requests with."""
        return httpx.AsyncClient(verify=self._ssl, follow_redirects=True)

    async def _request(
        self, client: httpx.AsyncClient, request: _Request
    ) -> httpx.Response:
        """Send an authenticated request with an open client.

        Raises:
            errors.Unauthorized: If no token was configured, or the
                service rejected it (HTTP 401/403).
            errors.Invalid: If the service returned another client error.
            errors.InternalError: If the service returned a server error.
            errors.Unavailable: If the service could not be reached.
        """
        auth = self._auth()
        try:
            response = await client.request(
                request.method,
                request.url,
                content=request.content,
                data=request.data,
                files=request.files,
                headers=request.headers,
                auth=auth,
                timeout=self._timeout,
            )
            return self._checked(response, request.url)
        except (httpx.RequestError, httpx.HTTPStatusError) as e:
            map_httpx_errors(e)

    async def _send(self, request: _Request) -> httpx.Response:
        """Send an authenticated request with a client of its own."""
        async with self._client() as client:
            return await self._request(client, request)

    async def submit_structure(
        self,
        structures: Union[MaintainableArtefact, Sequence[Any]],
        structure_format: Format = Format.STRUCTURE_SDMX_JSON_2_0_0,
    ) -> StructureSubmissionResult:
        """Submit structural metadata to the NSI web service.

        See :meth:`StatUploader.submit_structure`.
        """
        request = self._structure_request(structures, structure_format)
        return _structure_result((await self._send(request)).text)

    async def put_structures(
        self,
        artefacts: Union[MaintainableArtefact, Sequence[Any]],
        structure_format: Format = Format.STRUCTURE_SDMX_JSON_2_0_0,
    ) -> StructureSubmissionResult:
        """Submit structures (the .Stat counterpart of ``put_structures``).

        See :meth:`StatUploader.put_structures`.
        """
        return await self.submit_structure(artefacts, structure_format)

    async def submit_data(
        self,
        dataset: Union[Dataset, Sequence[Dataset]],
        dataspace: Optional[str] = None,
        data_format: Format = Format.DATA_SDMX_CSV_2_0_0,
    ) -> SubmissionResult:
        """Submit data to the Transfer service.

        See :meth:`StatUploader.submit_data`.
        """
        request = self._import_request(dataset, dataspace, data_format)
        return _submission_from_import((await self._send(request)).text)

    async def delete_data(
        self,
        dataset: Union[Dataset, Sequence[Dataset]],
        dataspace: Optional[str] = None,
    ) -> SubmissionResult:
        """Delete data by submitting it with the SDMX Delete action.

        See :meth:`StatUploader.delete_data`.
        """
        request = self._delete_data_request(dataset, dataspace)
        return _submission_from_import((await self._send(request)).text)

    async def delete_structure(
        self,
        artefacts: Union[
            MaintainableArtefact,
            Reference,
            str,
            Iterable[Union[MaintainableArtefact, Reference, str]],
        ],
    ) -> list[StructureSubmissionResult]:
        """Delete structural artefact(s) from the NSI web service.

        The artefacts are deleted one after the other, dependents first.
        See :meth:`StatUploader.delete_structure`.
        """
        requests = self._deletion_requests(artefacts)
        # One client for the batch: the deletions share a connection
        async with self._client() as client:
            return [
                _structure_result(
                    (await self._request(client, request)).text,
                    empty_ok=True,
                )
                for request in requests
            ]

    async def cleanup_dsd(
        self,
        dsd: Union[str, DataStructureDefinition],
        dataspace: Optional[str] = None,
        cleanup_msd_only: bool = False,
    ) -> SubmissionResult:
        """Clear a DSD's data-side objects on the Transfer service.

        See :meth:`StatUploader.cleanup_dsd`.
        """
        request = self._cleanup_request(dsd, dataspace, cleanup_msd_only)
        return _submission_from_import((await self._send(request)).text)

    async def submit(
        self,
        structures: Union[MaintainableArtefact, Sequence[Any]],
        dataset: Union[Dataset, Sequence[Dataset]],
        dataspace: Optional[str] = None,
        structure_format: Format = Format.STRUCTURE_SDMX_JSON_2_0_0,
    ) -> SubmissionResult:
        """Submit the structure(s) first, then the data.

        See :meth:`StatUploader.submit`.
        """
        # Without a data space the data cannot be submitted: fail before
        # the structures are
        self._resolve_dataspace(dataspace)
        result = await self.submit_structure(structures, structure_format)
        self._accepted(result)
        return await self.submit_data(dataset, dataspace=dataspace)

    async def submission_status(
        self,
        request_id: Optional[Union[int, str]],
        dataspace: Optional[str] = None,
        *,
        wait: bool = False,
        interval: float = 3.0,
        attempts: int = 20,
    ) -> SubmissionResult:
        """Poll the status of an asynchronous data submission.

        When ``wait`` is True, it waits between polls with
        ``asyncio.sleep``. See :meth:`StatUploader.submission_status`.
        """
        polls = self._polls(wait, attempts)
        request = self._status_request(request_id, dataspace)
        for poll in range(polls):
            if poll:
                await asyncio.sleep(interval)
            # A client per poll: the service may close a connection that
            # is kept idle between two polls
            result = _submission_from_status((await self._send(request)).text)
            if result.execution_status in _TERMINAL:
                break
        return result


__all__ = [
    "AsyncStatConnector",
    "AsyncStatUploader",
    "StatConnector",
    "StatEndpoints",
    "StatUploader",
    "StructureSubmissionResult",
    "SubmissionResult",
]
