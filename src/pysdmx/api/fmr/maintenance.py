"""Upload metadata to an FMR instance."""

import sys
import warnings
from datetime import datetime, timedelta, timezone
from enum import Enum
from inspect import CO_ASYNC_GENERATOR, CO_COROUTINE, CO_ITERABLE_COROUTINE
from typing import (
    Dict,
    Iterable,
    List,
    Optional,
    Sequence,
    Tuple,
    Union,
    cast,
)

import httpx
import msgspec

from pysdmx.errors import InternalError, Invalid, NotImplemented, Unauthorized
from pysdmx.io.format import Format
from pysdmx.io.json.sdmxjson2.writer import serializers
from pysdmx.io.writer import write_sdmx
from pysdmx.model import AvailabilityConstraint, MetadataReport
from pysdmx.model.__base import (
    ItemReference,
    MaintainableArtefact,
    Reference,
)
from pysdmx.model.message import (
    Header,
    MetadataMessage,
    StructureMessage,
)
from pysdmx.util import experimental, parse_urn
from pysdmx.util._net_utils import BearerAuth, map_httpx_errors

# The types of structures that the FMR holds, in the order in which they
# are deleted. A type references only types that come after it, so the
# dependents go first. The types that .Stat Suite holds keep the order of
# StatUploader.delete_structure.
_DELETION_ORDER = (
    "categorisation",
    "process",
    "dataconstraint",
    "metadataconstraint",
    "structuremap",
    "representationmap",
    "conceptschememap",
    "categoryschememap",
    "organisationschememap",
    "reportingtaxonomymap",
    "reportingtaxonomy",
    "hierarchyassociation",
    "provisionagreement",
    "metadataprovisionagreement",
    "transformationscheme",
    "rulesetscheme",
    "userdefinedoperatorscheme",
    "customtypescheme",
    "namepersonalisationscheme",
    "vtlmappingscheme",
    "metadataflow",
    "dataflow",
    "datastructure",
    "metadatastructure",
    "hierarchy",
    "conceptscheme",
    "codelist",
    "valuelist",
    "categoryscheme",
    "agencyscheme",
    "dataproviderscheme",
    "metadataproviderscheme",
    "dataconsumerscheme",
    "organisationunitscheme",
)
_DELETION_RANK = {t: i for i, t in enumerate(_DELETION_ORDER)}
# The code flags of the frames that can await a coroutine
_AWAITING = CO_COROUTINE | CO_ASYNC_GENERATOR | CO_ITERABLE_COROUTINE


def _deletion_rank(ref: Reference) -> int:
    """Return the position of the type of ``ref`` in a deletion.

    A type that the FMR does not hold goes first, so that the FMR
    rejects it before anything is deleted.
    """
    return _DELETION_RANK.get(ref.sdmx_type.lower(), -1)


class StructureAction(Enum):
    """Enumeration that defines the action when updating metadata in the FMR.

    Arguments:
        Append: Metadata uploaded with action 'Append' may only add new
            metadata and may not overwrite any existing metadata, i.e. any
            attempt to update existing metadata will be rejected.
        Merge: Metadata uploaded with action 'Merge' may add new metadata and
            replace existing metadata. However, for Item Schemes (codelists,
            concept schemes, etc.), the items submitted will be added to the
            existing scheme. For example, if a codelist exists with codes A, B,
            and C, and the same codelist is submitted with codes B and X, then
            the resulting codelist will have codes A, B, C, X, i.e. code B has
            been replaced while code X has been added.
        Replace: Metadata uploaded with action 'Replace' may add new metadata,
            and can also replace existing metadata with new ones. This is the
            default.
    """

    Append = "Append"
    Merge = "Merge"
    Replace = "Replace"


class RegistryTxHeader(
    msgspec.Struct,
    frozen=True,
    rename={"transaction_id": "txId", "transaction_time": "txTs"},
):
    """Metainformation for a Registry transaction.

    Contains metadata about a transaction, such as its unique identifier.

    Attributes:
        transaction_id: The unique identifier for the transaction.

    Properties:
        transaction_time: The time at which the transaction occurred, in UTC.
    """

    transaction_id: str
    txTs: int

    @property
    def transaction_time(self) -> datetime:
        """Return the transaction time as a UTC datetime."""
        epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
        return epoch + timedelta(milliseconds=self.txTs)


class RegistryTxPayload(
    msgspec.Struct,
    frozen=True,
    rename={"inserted": "ins", "updated": "upd", "deleted": "del"},
):
    """Payload content for a Registry transaction.

    Contains lists of URNs for artefacts that were inserted, updated, or
    deleted in the Registry as part of a transaction.

    Attributes:
        inserted: Sequence of URNs for newly inserted artefacts
        updated: Sequence of URNs for modified artefacts
        deleted: Sequence of URNs for removed artefacts
    """

    inserted: Sequence[str] = ()
    updated: Sequence[str] = ()
    deleted: Sequence[str] = ()


class RegistryTx(msgspec.Struct, frozen=True):
    """Registry transaction structure.

    Attributes:
        meta: Metainformation about the transaction
        data: Payload containing the URNs of affected artefacts
    """

    meta: RegistryTxHeader
    data: RegistryTxPayload


class _RegistryTransactionsBase:
    """The requests and responses of the FMR transactions clients."""

    def __init__(
        self,
        api_endpoint: str,
        pem: Optional[str] = None,
        timeout: float = 60.0,
    ) -> None:
        """Instantiate a registry transactions client."""
        self._api_endpoint = self._sanitize_endpoint(api_endpoint)
        self._timeout = timeout
        self._ssl_context = (
            httpx.create_ssl_context(
                verify=pem,
            )
            if pem
            else httpx.create_ssl_context()
        )

    def _sanitize_endpoint(self, endpoint: str) -> str:
        if endpoint.endswith("/"):
            endpoint = endpoint[0:-1]
        endpoint = endpoint.replace("/ws/secure/sdmx/v2/metadata", "")
        endpoint = endpoint.replace("/sdmx/v2", "")
        endpoint = endpoint.replace("/ws/secure/sdmxapi/rest", "")
        return endpoint

    def _transactions_url(self, updated_after: Optional[datetime]) -> str:
        """Return the URL listing the transactions after a point in time."""
        endpoint = f"{self._api_endpoint}/ws/registry/transactions"
        if updated_after is not None:
            if updated_after.tzinfo is None:
                updated_after = updated_after.replace(tzinfo=timezone.utc)
            timestamp = int(updated_after.timestamp() * 1000)
            endpoint = f"{endpoint}?updatedAfter={timestamp}"
        return endpoint

    def _transaction_url(self, transaction_id: str) -> str:
        """Return the URL of the content of a transaction."""
        return (
            f"{self._api_endpoint}/ws/registry/transactions/{transaction_id}"
        )

    @staticmethod
    def _transactions(content: bytes) -> Sequence[RegistryTx]:
        """Return the transactions in a response."""
        return msgspec.json.decode(content, type=list[RegistryTx])

    def _transaction(
        self, response: bytes, endpoint: str
    ) -> Union[StructureMessage, MetadataMessage]:
        """Return the message that a transaction holds.

        Raises:
            InternalError: If the transaction content cannot be read as an
                SDMX structure or reference metadata message.
        """
        from pysdmx.io.reader import read_sdmx

        content = response.decode("utf-8", errors="replace")
        try:
            message = read_sdmx(content, validate=False)
        except (Invalid, NotImplemented) as error:
            raise InternalError(
                "Unexpected transaction format",
                (
                    "The transaction content could not be read as an "
                    "SDMX message."
                ),
                {
                    "read_error": str(error),
                    "endpoint": endpoint,
                },
            ) from error

        if message.structures is not None:
            return StructureMessage(message.header, message.structures)
        if message.reports is not None:
            return MetadataMessage(message.header, message.reports)

        raise InternalError(
            "Unexpected transaction format",
            (
                "The transaction content is neither an SDMX structure nor "
                "reference metadata message."
            ),
            {"endpoint": endpoint},
        )


@experimental
class RegistryTransactionsClient(_RegistryTransactionsBase):
    """EXPERIMENTAL: Client for accessing FMR registry transactions.

    Args:
        api_endpoint: The endpoint of the target FMR service.
        pem: A PEM file for an otherwise untrusted certificate authority.
        timeout: Seconds to wait for a request. Defaults to 60.
    """

    def _request(
        self,
        client: httpx.Client,
        method: str,
        url: str,
        *,
        auth: Optional[httpx.Auth] = None,
        headers: Optional[Dict[str, str]] = None,
        content: Optional[Union[str, bytes]] = None,
    ) -> bytes:
        """Send a request with an open client and return the body."""
        try:
            response = client.request(
                method,
                url,
                headers=headers,
                content=content,
                timeout=self._timeout,
                auth=auth,
            )
            response.raise_for_status()
        except (httpx.RequestError, httpx.HTTPStatusError) as error:
            map_httpx_errors(error)
        return response.content

    def _send(
        self,
        method: str,
        url: str,
        *,
        auth: Optional[httpx.Auth] = None,
        headers: Optional[Dict[str, str]] = None,
        content: Optional[Union[str, bytes]] = None,
    ) -> bytes:
        """Send a request and return the body of the response."""
        with httpx.Client(verify=self._ssl_context) as client:
            return self._request(
                client,
                method,
                url,
                auth=auth,
                headers=headers,
                content=content,
            )

    def list_transactions(
        self, updated_after: Optional[datetime] = None
    ) -> Sequence[RegistryTx]:
        """List transactions that occurred after an optional point in time.

        Args:
            updated_after: Return only transactions updated after this time.
                If not provided, return all transactions. A timezone-naive
                datetime is interpreted as UTC.

        Returns:
            The transactions returned by the FMR.
        """
        url = self._transactions_url(updated_after)
        return self._transactions(self._send("GET", url))

    def get_transaction(
        self, transaction_id: str
    ) -> Union[StructureMessage, MetadataMessage]:
        """Retrieve the content of a registry transaction.

        Args:
            transaction_id: The identifier of the transaction to retrieve.

        Returns:
            The SDMX structure or reference metadata message contained in the
            transaction.

        Raises:
            InternalError: If the transaction content cannot be read as an
                SDMX structure or reference metadata message.
        """
        url = self._transaction_url(transaction_id)
        return self._transaction(self._send("GET", url), url)


@experimental
class AsyncRegistryTransactionsClient(_RegistryTransactionsBase):
    """EXPERIMENTAL: Async client for accessing FMR registry transactions.

    It has the methods of :class:`RegistryTransactionsClient`, as
    coroutines.

    Args:
        api_endpoint: The endpoint of the target FMR service.
        pem: A PEM file for an otherwise untrusted certificate authority.
        timeout: Seconds to wait for a request. Defaults to 60.
    """

    async def _request(
        self,
        client: httpx.AsyncClient,
        method: str,
        url: str,
        *,
        auth: Optional[httpx.Auth] = None,
        headers: Optional[Dict[str, str]] = None,
        content: Optional[Union[str, bytes]] = None,
    ) -> bytes:
        """Send a request with an open client and return the body."""
        try:
            response = await client.request(
                method,
                url,
                headers=headers,
                content=content,
                timeout=self._timeout,
                auth=auth,
            )
            response.raise_for_status()
        except (httpx.RequestError, httpx.HTTPStatusError) as error:
            map_httpx_errors(error)
        return response.content

    async def _send(
        self,
        method: str,
        url: str,
        *,
        auth: Optional[httpx.Auth] = None,
        headers: Optional[Dict[str, str]] = None,
        content: Optional[Union[str, bytes]] = None,
    ) -> bytes:
        """Send a request and return the body of the response."""
        async with httpx.AsyncClient(verify=self._ssl_context) as client:
            return await self._request(
                client,
                method,
                url,
                auth=auth,
                headers=headers,
                content=content,
            )

    async def list_transactions(
        self, updated_after: Optional[datetime] = None
    ) -> Sequence[RegistryTx]:
        """List transactions that occurred after an optional point in time.

        Args:
            updated_after: Return only transactions updated after this time.
                If not provided, return all transactions. A timezone-naive
                datetime is interpreted as UTC.

        Returns:
            The transactions returned by the FMR.
        """
        url = self._transactions_url(updated_after)
        return self._transactions(await self._send("GET", url))

    async def get_transaction(
        self, transaction_id: str
    ) -> Union[StructureMessage, MetadataMessage]:
        """Retrieve the content of a registry transaction.

        Args:
            transaction_id: The identifier of the transaction to retrieve.

        Returns:
            The SDMX structure or reference metadata message contained in the
            transaction.

        Raises:
            InternalError: If the transaction content cannot be read as an
                SDMX structure or reference metadata message.
        """
        url = self._transaction_url(transaction_id)
        return self._transaction(await self._send("GET", url), url)


# The artefacts that delete_structure takes
_Artefacts = Union[
    MaintainableArtefact,
    Reference,
    str,
    Iterable[Union[MaintainableArtefact, Reference, str]],
]


class _RegistryMaintenanceBase(_RegistryTransactionsBase):
    """The requests of the FMR maintenance clients."""

    def __init__(
        self,
        api_endpoint: str,
        user: Optional[str] = None,
        password: Optional[str] = None,
        access_token: Optional[str] = None,
        pem: Optional[str] = None,
        timeout: float = 60.0,
    ):
        """Instantiate a new client to update metadata in the target endpoint.

        Args:
            api_endpoint: The endpoint of the targeted service.
            user: Username for HTTP Basic authentication. Optional if
                ``access_token`` is provided.
            password: Password for HTTP Basic authentication. Optional if
                ``access_token`` is provided.
            access_token: Bearer access token to use for authentication. If
                provided, it takes precedence over ``user`` and ``password``.
                The caller is responsible for obtaining this token.
            pem: In case the service exposed a certificate created by an
                unknown certificate authority, you can pass a pem file for
                this authority using this parameter.
            timeout: The maximum number of seconds to wait before considering
                that a request timed out. Defaults to 60 seconds.

        Raises:
            Unauthorized: If neither ``access_token`` nor both ``user`` and
                ``password`` are provided.
        """
        super().__init__(api_endpoint, pem, timeout)
        self._user = user
        self._password = password
        self._access_token = access_token

        if self._access_token is None and not (self._user and self._password):
            raise Unauthorized(
                "Missing authentication",
                (
                    "Authentication requires either access_token or both "
                    "user and password, but none were provided."
                ),
            )

        self._encoder = msgspec.json.Encoder()

    def _auth(self) -> httpx.Auth:
        """Build the authentication strategy for outgoing requests.

        Returns:
            An ``httpx.Auth`` instance.

        Notes:
            If ``access_token`` is set, bearer-token authentication is used
            and takes precedence over ``user`` and ``password``.
        """
        if self._access_token is not None:
            return BearerAuth(self._access_token)

        return httpx.BasicAuth(self._user, self._password)  # type: ignore[arg-type]

    def _structures_request(
        self,
        artefacts: Sequence[MaintainableArtefact],
        header: Optional[Header],
        action: StructureAction,
        structure_format: Format,
    ) -> Tuple[str, Dict[str, str], str]:
        """Return the URL, the headers and the body uploading structures.

        Raises:
            Invalid: If there is no structure to upload.

        Warns:
            UserWarning: If ``artefacts`` contains availability constraints,
                which are skipped. It points at the caller of
                ``put_structures`` (see :meth:`_warning_level`).
        """
        candidates: Sequence[
            Union[MaintainableArtefact, AvailabilityConstraint]
        ] = artefacts
        structures = [
            a for a in candidates if not isinstance(a, AvailabilityConstraint)
        ]
        if len(structures) != len(artefacts):
            warnings.warn(
                "Availability constraints are not maintainable artefacts "
                "and, therefore, they are not meant to be stored in the FMR: "
                f"{len(artefacts) - len(structures)} skipped.",
                UserWarning,
                stacklevel=self._warning_level(),
            )
        if not structures:
            raise Invalid(
                "No structures to upload",
                "There is no maintainable artefact to upload to the FMR.",
            )
        body = cast(
            str,
            write_sdmx(
                structures,
                structure_format,
                header=header or Header(),
                prettyprint=False,
            ),
        )
        # The FMR does not accept the SDMX media types as Content-Type
        xml = "+xml" in structure_format.value
        headers = {
            "Content-Type": "application/xml" if xml else "application/json",
            "Action": action.value,
        }
        return f"{self._api_endpoint}/ws/secure/sdmxapi/rest", headers, body

    @staticmethod
    def _warning_level() -> int:
        """Return the stack level of a warning raised for ``put_structures``.

        It is the level of the caller of ``put_structures``. A coroutine
        that runs as a task (e.g. in ``asyncio.gather``) has no caller in
        the stack, only the event loop: the warning then points at
        ``put_structures`` itself.
        """
        method = sys._getframe(2)
        caller = method.f_back
        awaited = (
            caller is not None
            and bool(caller.f_code.co_flags & _AWAITING)
            and not caller.f_globals.get("__name__", "").startswith("asyncio.")
        )
        is_task = bool(method.f_code.co_flags & CO_COROUTINE) and not awaited
        return 2 if is_task else 3

    def _reports_request(
        self,
        reports: Sequence[MetadataReport],
        header: Optional[Header],
        action: StructureAction,
    ) -> Tuple[str, Dict[str, str], bytes]:
        """Return the URL, the headers and the body uploading reports."""
        message = MetadataMessage(header=header or Header(), reports=reports)
        body = self._encoder.encode(
            serializers.metadata_message.from_model(message)
        )
        headers = {"Content-Type": "application/json", "Action": action.value}
        return (
            f"{self._api_endpoint}/ws/secure/sdmx/v2/metadata",
            headers,
            body,
        )

    def _deletion_urls(self, artefacts: _Artefacts) -> List[str]:
        """Return the URLs deleting the artefacts, dependents first.

        Raises:
            Invalid: If a reference is not the URN of a maintainable
                artefact.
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
            try:
                ref: Optional[Union[ItemReference, Reference]] = parse_urn(urn)
            except Invalid:
                ref = None
            if not isinstance(ref, Reference):
                raise Invalid(
                    "Invalid artefact reference",
                    "Expected the URN of a maintainable artefact, like "
                    f"'Codelist=MD:CL_FREQ(1.0)'; got {urn!r}.",
                )
            refs.append(ref)
        endpoint = f"{self._api_endpoint}/ws/secure/sdmxapi/rest"
        return [
            f"{endpoint}/{ref.sdmx_type.lower()}"
            f"/{ref.agency}/{ref.id}/{ref.version}"
            for ref in sorted(refs, key=_deletion_rank)
        ]


class RegistryMaintenanceClient(
    _RegistryMaintenanceBase, RegistryTransactionsClient
):
    """EXPERIMENTAL: A client to update metadata in the FMR.

    The client supports two authentication modes:

    - Bearer token authentication via ``access_token``
    - HTTP Basic authentication via ``user`` and ``password``

    If ``access_token`` is provided, it takes precedence over ``user`` and
    ``password``.

    The client does not obtain or refresh OIDC/OAuth2 tokens itself. It is the
    responsibility of the caller to acquire a valid access token from their
    authentication provider and pass it to this client.
    """

    def put_structures(
        self,
        artefacts: Sequence[MaintainableArtefact],
        header: Optional[Header] = None,
        action: StructureAction = StructureAction.Replace,
        structure_format: Format = Format.STRUCTURE_SDMX_JSON_2_0_0,
    ) -> None:
        """EXPERIMENTAL: Upload SDMX structures to the FMR.

        This method is experimental and its interface or behavior may change
        without notice.

        Args:
            artefacts: The sequence of SDMX maintainable artefacts to upload.
                Availability constraints are not maintainable artefacts
                and are skipped with a warning if present (e.g. when
                passing the ``structures`` of a message returned by an
                availability query).
            header: Optional SDMX Header to include in the message. If not
                supplied, pysdmx will generate one for you.
            action: How to apply the changes in case of already existing
                structures.
            structure_format: The SDMX structure format the structures are
                sent in. SDMX-ML formats are sent as ``application/xml``
                and need the ``pysdmx[xml]`` extra; SDMX-JSON formats are
                sent as ``application/json``.

        Raises:
            Invalid: If there is no structure to upload, the structures
                cannot be written in ``structure_format``, or the FMR
                rejects them.

        Warns:
            UserWarning: If ``artefacts`` contains availability constraints.
                They are not maintainable artefacts and, therefore, they
                are not meant to be stored in the FMR, so they are skipped.
        """
        url, headers, body = self._structures_request(
            artefacts, header, action, structure_format
        )
        self._send(
            "POST", url, auth=self._auth(), headers=headers, content=body
        )

    def put_metadata_reports(
        self,
        reports: Sequence[MetadataReport],
        header: Optional[Header] = None,
        action: StructureAction = StructureAction.Replace,
    ) -> None:
        """EXPERIMENTAL: Upload SDMX metadata reports to the FMR.

        This method is experimental and its interface or behavior may change
        without notice.

        Args:
            reports: A sequence of metadata reports to upload.
            header: Optional SDMX Header to include in the message. If not
                supplied, pysdmx will generate one for you.
            action: How to apply the changes in case of already existing
                structures.
        """
        url, headers, body = self._reports_request(reports, header, action)
        self._send(
            "POST", url, auth=self._auth(), headers=headers, content=body
        )

    def delete_structure(
        self,
        artefacts: Union[
            MaintainableArtefact,
            Reference,
            str,
            Iterable[Union[MaintainableArtefact, Reference, str]],
        ],
    ) -> None:
        """EXPERIMENTAL: Delete SDMX structures from the FMR.

        This method is experimental and its interface or behavior may change
        without notice.

        Each artefact is deleted with
        ``DELETE {fmr}/ws/secure/sdmxapi/rest/{type}/{agency}/{id}/{version}``
        (the type is the lower-cased SDMX type). Accepts a maintainable
        artefact, a :class:`~pysdmx.model.Reference`, a URN, either short
        (e.g. ``"Codelist=MD:CL_FREQ(1.0)"``) or full (e.g.
        ``"urn:sdmx:org.sdmx.infomodel.codelist.Codelist=MD:CL_FREQ(1.0)"``),
        or a collection of them.

        A collection may be given in any order: the artefacts are deleted
        **dependents first**, following a fixed order of types
        (categorisations, constraints, provision agreements, dataflows,
        data structures, concept schemes, codelists, ...), as in
        :meth:`pysdmx.api.stat.StatUploader.delete_structure`, because the
        FMR refuses to delete an artefact that another one still
        references. Artefacts of the same type are deleted in the order
        given.

        Deletion is fail-fast: on the first error the exception is raised,
        and the artefacts before it have already been deleted.

        Args:
            artefacts: The artefact(s), reference(s) or URN(s), short or
                full, to delete.

        Raises:
            Invalid: If a reference is not the URN of a maintainable
                artefact, or the FMR refuses a deletion (e.g. because
                another structure still references the artefact): the
                message gives the FMR's explanation.
            Unauthorized: If the credentials are rejected.
            InternalError: If the FMR returns a server error.
            Unavailable: If the FMR cannot be reached.
        """
        urls = self._deletion_urls(artefacts)
        auth = self._auth()
        # One client for the batch: the deletions share a connection and
        # the cookies set by the FMR
        with httpx.Client(verify=self._ssl_context) as client:
            for url in urls:
                self._request(client, "DELETE", url, auth=auth)


class AsyncRegistryMaintenanceClient(
    _RegistryMaintenanceBase, AsyncRegistryTransactionsClient
):
    """EXPERIMENTAL: An async client to update metadata in the FMR.

    The client supports two authentication modes:

    - Bearer token authentication via ``access_token``
    - HTTP Basic authentication via ``user`` and ``password``

    If ``access_token`` is provided, it takes precedence over ``user`` and
    ``password``.

    The client does not obtain or refresh OIDC/OAuth2 tokens itself. It is the
    responsibility of the caller to acquire a valid access token from their
    authentication provider and pass it to this client.

    It has the methods of :class:`RegistryMaintenanceClient`, as
    coroutines, and takes the same arguments.
    """

    async def put_structures(
        self,
        artefacts: Sequence[MaintainableArtefact],
        header: Optional[Header] = None,
        action: StructureAction = StructureAction.Replace,
        structure_format: Format = Format.STRUCTURE_SDMX_JSON_2_0_0,
    ) -> None:
        """EXPERIMENTAL: Upload SDMX structures to the FMR.

        This method is experimental and its interface or behavior may change
        without notice.

        Args:
            artefacts: The sequence of SDMX maintainable artefacts to upload.
                Availability constraints are not maintainable artefacts
                and are skipped with a warning if present (e.g. when
                passing the ``structures`` of a message returned by an
                availability query).
            header: Optional SDMX Header to include in the message. If not
                supplied, pysdmx will generate one for you.
            action: How to apply the changes in case of already existing
                structures.
            structure_format: The SDMX structure format the structures are
                sent in. SDMX-ML formats are sent as ``application/xml``
                and need the ``pysdmx[xml]`` extra; SDMX-JSON formats are
                sent as ``application/json``.

        Raises:
            Invalid: If there is no structure to upload, the structures
                cannot be written in ``structure_format``, or the FMR
                rejects them.

        Warns:
            UserWarning: If ``artefacts`` contains availability constraints.
                They are not maintainable artefacts and, therefore, they
                are not meant to be stored in the FMR, so they are skipped.
        """
        url, headers, body = self._structures_request(
            artefacts, header, action, structure_format
        )
        await self._send(
            "POST", url, auth=self._auth(), headers=headers, content=body
        )

    async def put_metadata_reports(
        self,
        reports: Sequence[MetadataReport],
        header: Optional[Header] = None,
        action: StructureAction = StructureAction.Replace,
    ) -> None:
        """EXPERIMENTAL: Upload SDMX metadata reports to the FMR.

        This method is experimental and its interface or behavior may change
        without notice.

        Args:
            reports: A sequence of metadata reports to upload.
            header: Optional SDMX Header to include in the message. If not
                supplied, pysdmx will generate one for you.
            action: How to apply the changes in case of already existing
                structures.
        """
        url, headers, body = self._reports_request(reports, header, action)
        await self._send(
            "POST", url, auth=self._auth(), headers=headers, content=body
        )

    async def delete_structure(
        self,
        artefacts: Union[
            MaintainableArtefact,
            Reference,
            str,
            Iterable[Union[MaintainableArtefact, Reference, str]],
        ],
    ) -> None:
        """EXPERIMENTAL: Delete SDMX structures from the FMR.

        This method is experimental and its interface or behavior may change
        without notice.

        Each artefact is deleted with
        ``DELETE {fmr}/ws/secure/sdmxapi/rest/{type}/{agency}/{id}/{version}``
        (the type is the lower-cased SDMX type). Accepts a maintainable
        artefact, a :class:`~pysdmx.model.Reference`, a URN, either short
        (e.g. ``"Codelist=MD:CL_FREQ(1.0)"``) or full (e.g.
        ``"urn:sdmx:org.sdmx.infomodel.codelist.Codelist=MD:CL_FREQ(1.0)"``),
        or a collection of them.

        A collection may be given in any order: the artefacts are deleted
        **dependents first**, following a fixed order of types
        (categorisations, constraints, provision agreements, dataflows,
        data structures, concept schemes, codelists, ...), as in
        :meth:`pysdmx.api.stat.StatUploader.delete_structure`, because the
        FMR refuses to delete an artefact that another one still
        references. Artefacts of the same type are deleted in the order
        given.

        Deletion is fail-fast: on the first error the exception is raised,
        and the artefacts before it have already been deleted.

        Args:
            artefacts: The artefact(s), reference(s) or URN(s), short or
                full, to delete.

        Raises:
            Invalid: If a reference is not the URN of a maintainable
                artefact, or the FMR refuses a deletion (e.g. because
                another structure still references the artefact): the
                message gives the FMR's explanation.
            Unauthorized: If the credentials are rejected.
            InternalError: If the FMR returns a server error.
            Unavailable: If the FMR cannot be reached.
        """
        urls = self._deletion_urls(artefacts)
        auth = self._auth()
        # One client for the batch: the deletions share a connection and
        # the cookies set by the FMR
        async with httpx.AsyncClient(verify=self._ssl_context) as client:
            for url in urls:
                await self._request(client, "DELETE", url, auth=auth)
