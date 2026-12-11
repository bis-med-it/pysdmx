"""Collection of SDMX-JSON schemas for common artefacts."""

from datetime import datetime
from typing import (
    Dict,
    Literal,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    Union,
)

import msgspec

from pysdmx.model import (
    Agency,
    Annotation,
    ArrayBoundaries,
    Codelist,
    Contact,
    DataType,
    Facets,
    Organisation,
)
from pysdmx.model.message import Header
from pysdmx.util import ensure_tz_aware, parse_urn

CodelistIndex = Mapping[Tuple[str, str, str], Codelist]
"""Codelists and value lists, by agency, id and version."""


def index_codelists(codelists: Sequence[Codelist]) -> CodelistIndex:
    """Indexes codelists and value lists.

    The index allows finding the enumeration of a concept or of a
    component without going through all the codelists of the
    message.

    Args:
        codelists: The codelists and value lists to index. Should
            two of them have the same agency, id and version, the
            first one is kept.

    Returns:
        The codelists and value lists, by agency, id and version.
    """
    index: Dict[Tuple[str, str, str], Codelist] = {}
    for cl in codelists:
        agency = cl.agency.id if isinstance(cl.agency, Agency) else cl.agency
        index.setdefault((agency, cl.id, cl.version), cl)
    return index


def tuple_contacts(contacts: Sequence[Contact]) -> Sequence[Contact]:
    """Rebuilds contacts with tuple-typed sequence fields.

    ``Contact`` is used directly as the SDMX-JSON wire type for
    organisation contacts (there is no dedicated JSON wrapper struct),
    so its ``telephones``/``faxes``/``uris``/``emails`` fields come
    back as plain lists from msgspec decoding. This rebuilds each
    contact with those fields normalised to tuples, matching the
    container type used everywhere else in the model.

    Args:
        contacts: The decoded contacts, as produced by msgspec.

    Returns:
        The same contacts, with tuple-typed sequence fields.
    """
    # tuple([...]) rather than a generator: on Python 3.10 an empty
    # tuple built from a generator is not interned, so msgspec's
    # omit_defaults would emit [] (which the schema rejects as
    # empty).
    return tuple(
        [
            msgspec.structs.replace(
                c,
                telephones=tuple(c.telephones) if c.telephones else None,
                faxes=tuple(c.faxes) if c.faxes else None,
                uris=tuple(c.uris) if c.uris else None,
                emails=tuple(c.emails) if c.emails else None,
            )
            for c in contacts
        ]
    )


class JsonLink(msgspec.Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for link objects."""

    href: Optional[str] = None
    urn: Optional[str] = None
    rel: Optional[str] = None
    uri: Optional[str] = None
    type: Optional[str] = None
    title: Optional[str] = None
    hreflang: Optional[str] = None


def _self_link_href(links: Sequence[JsonLink]) -> Optional[str]:
    """Return the first non-empty href from a self link."""
    for link in links:
        if link.rel == "self" and link.href:
            return link.href
    return None


def _self_link(url: Optional[str]) -> tuple[JsonLink, ...]:
    """Return the SDMX-JSON self link for a structure URL."""
    return (JsonLink(rel="self", href=url),) if url else ()


class JsonAnnotation(msgspec.Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for annotations."""

    id: Optional[str] = None
    title: Optional[str] = None
    type: Optional[str] = None
    value: Optional[str] = None
    text: Optional[str] = None
    links: Sequence[JsonLink] = ()

    def to_model(self) -> Annotation:
        """Converts a JsonAnnotation to a standard Annotation."""
        m = [lnk for lnk in self.links if lnk.rel == "self"]
        lnk = m[0] if len(m) == 1 else None
        if lnk and lnk.href:
            url = lnk.href
        elif lnk and lnk.uri:
            url = lnk.uri
        else:
            url = None
        return Annotation(
            id=self.id,
            title=self.title,
            type=self.type,
            url=url,
            text=self.value or self.text,
        )

    @classmethod
    def from_model(self, annotation: Annotation) -> "JsonAnnotation":
        """Converts a pysdmx annotation to an SDMX-JSON one."""
        if annotation.url:
            links = (JsonLink(rel="self", href=annotation.url),)
        else:
            links = ()  # type: ignore[assignment]

        return JsonAnnotation(
            id=annotation.id,
            title=annotation.title,
            type=annotation.type,
            text=annotation.text,
            links=links,
        )


class IdentifiableType(msgspec.Struct, frozen=True, omit_defaults=True):
    """An abstract base type used for all nameable artefacts."""

    id: str
    annotations: Sequence[JsonAnnotation] = ()


class NameableType(msgspec.Struct, frozen=True, omit_defaults=True):
    """An abstract base type used for all nameable artefacts."""

    id: str
    name: str
    description: Optional[str] = None
    annotations: Sequence[JsonAnnotation] = ()


class MaintainableType(
    msgspec.Struct,
    frozen=True,
    rename={"agency": "agencyID"},
    omit_defaults=True,
):
    """An abstract base type used for all maintainable artefacts."""

    agency: str
    id: str
    name: str
    version: str = "1.0"
    isExternalReference: bool = False
    validFrom: Optional[datetime] = None
    validTo: Optional[datetime] = None
    description: Optional[str] = None
    annotations: Sequence[JsonAnnotation] = ()
    links: Sequence[JsonLink] = ()


class ItemSchemeType(MaintainableType, frozen=True, omit_defaults=True):
    """An abstract base type used for all item schemes."""

    isPartial: bool = False


def _time_facet(value: Optional[Union[datetime, str]]) -> Optional[str]:
    """Formats a time facet as an SDMX-JSON standard time period.

    A datetime is written as a timezone-aware date-time (UTC is assumed
    when it has no timezone information). Any other period (e.g.
    ``1950`` or ``2000-Q1``) is a string, written as it is.
    """
    if isinstance(value, datetime):
        return ensure_tz_aware(value).isoformat().replace("+00:00", "Z")
    return value


class JsonTextFormat(msgspec.Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for TextFormat."""

    dataType: Optional[str] = None
    minLength: Optional[int] = None
    maxLength: Optional[int] = None
    minValue: Optional[Union[int, float]] = None
    maxValue: Optional[Union[int, float]] = None
    startValue: Optional[Union[int, float]] = None
    endValue: Optional[Union[int, float]] = None
    decimals: Optional[int] = None
    pattern: Optional[str] = None
    startTime: Optional[str] = None
    endTime: Optional[str] = None
    isSequence: bool = False
    isMultiLingual: bool = False
    sentinelValues: Optional[Sequence[str]] = None
    timeInterval: Optional[str] = None
    interval: Optional[Union[int, float]] = None

    @classmethod
    def from_model(
        self, dtype: Optional[DataType], facets: Optional[Facets]
    ) -> Optional["JsonTextFormat"]:
        """Converts pysdmx format details to an SDMX-JSON JsonTextFormat."""
        if dtype is None and facets is None:
            return None
        else:
            typ = dtype.value if dtype else None
            if facets is None:
                return JsonTextFormat(typ)
            else:
                return JsonTextFormat(
                    typ,
                    facets.min_length,
                    facets.max_length,
                    facets.min_value,
                    facets.max_value,
                    facets.start_value,
                    facets.end_value,
                    facets.decimals,
                    facets.pattern,
                    _time_facet(facets.start_time),
                    _time_facet(facets.end_time),
                    facets.is_sequence,
                    facets.is_multilingual,
                    timeInterval=facets.time_interval,
                    interval=facets.interval,
                )


def get_facets(input: JsonTextFormat) -> Facets:
    """Create Facets out of a JsonTextFormat."""
    return Facets(
        min_length=input.minLength,
        max_length=input.maxLength,
        is_sequence=input.isSequence,
        min_value=input.minValue,
        max_value=input.maxValue,
        start_value=input.startValue,
        end_value=input.endValue,
        decimals=input.decimals,
        pattern=input.pattern,
        start_time=input.startTime,
        end_time=input.endTime,
        is_multilingual=input.isMultiLingual,
        time_interval=input.timeInterval,
        interval=input.interval,
    )


class JsonRepresentation(msgspec.Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for core representation."""

    enumerationFormat: Optional[JsonTextFormat] = None
    enumeration: Optional[str] = None
    format: Optional[JsonTextFormat] = None
    minOccurs: Optional[int] = None
    maxOccurs: Optional[int] = None

    def to_facets(self) -> Optional[Facets]:
        """Return a Facets domain object."""
        fmt = self.enumerationFormat if self.enumeration else self.format
        if fmt and (
            fmt.isSequence
            or fmt.isMultiLingual
            # Zero is a value too (e.g. ``decimals`` or ``interval``).
            or any(
                facet is not None
                for facet in (
                    fmt.minLength,
                    fmt.maxLength,
                    fmt.minValue,
                    fmt.maxValue,
                    fmt.startValue,
                    fmt.endValue,
                    fmt.decimals,
                    fmt.pattern,
                    fmt.startTime,
                    fmt.endTime,
                    fmt.timeInterval,
                    fmt.interval,
                )
            )
        ):
            return get_facets(fmt)
        else:
            return None

    def to_enumeration(
        self,
        codelists: CodelistIndex,
        valid: Sequence[str],
    ) -> Optional[Codelist]:
        """Returns the list of codes allowed for this component."""
        if self.enumeration:
            r = parse_urn(self.enumeration)
            a = codelists.get((r.agency, r.id, r.version))
            # A missing codelist is OK. In case of schema queries, if a
            # component has both a local and a core representations, only
            # the relevant one (i.e. the local one) will be included in
            # the schema.
            if a is not None and valid:
                codes = [c for c in a.codes if c.id in valid]
                return msgspec.structs.replace(a, items=tuple(codes))
            # Without a constraint, the codelist is shared, not copied.
            return a
        return None

    def to_array_def(self) -> Optional[ArrayBoundaries]:
        """Returns the array boundaries, if any."""
        if self.maxOccurs and self.maxOccurs > 1:
            m = self.minOccurs if self.minOccurs is not None else 0
            return ArrayBoundaries(m, self.maxOccurs)
        else:
            return None

    @classmethod
    def from_model(
        self,
        dtype: Optional[DataType],
        enumeration: Optional[str],
        facets: Optional[Facets],
        array_def: Optional[ArrayBoundaries],
    ) -> Optional["JsonRepresentation"]:
        """Converts pysdmx representation details to an SDMX-JSON one."""
        if (
            dtype is None
            and enumeration is None
            and facets is None
            and array_def is None
        ):
            return None
        else:
            fmt = JsonTextFormat.from_model(dtype, facets)
            if array_def:
                mino = array_def.min_size
                maxo = array_def.max_size
            else:
                mino = None
                maxo = None
            if enumeration:
                return JsonRepresentation(
                    enumerationFormat=fmt,
                    enumeration=enumeration,
                    minOccurs=mino,
                    maxOccurs=maxo,
                )
            else:
                return JsonRepresentation(
                    format=fmt, minOccurs=mino, maxOccurs=maxo
                )


class JsonHeader(msgspec.Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for message header."""

    id: str
    prepared: datetime
    sender: Organisation
    test: bool = False
    contentLanguages: Sequence[str] = ()
    name: Optional[str] = None
    receivers: Optional[Sequence[Organisation]] = None
    links: Sequence[JsonLink] = ()
    schema: Optional[str] = None

    def to_model(self) -> Header:
        """Map to pysdmx header class."""
        return Header(
            id=self.id,
            test=self.test,
            prepared=ensure_tz_aware(self.prepared),
            sender=self.sender,
            receiver=tuple(self.receivers) if self.receivers else (),
        )

    @classmethod
    def from_model(
        self,
        header: Header,
        msg_type: Literal["structure", "metadata"] = "structure",
        msg_version: Literal["2.0.0", "2.1"] = "2.0.0",
    ) -> "JsonHeader":
        """Create an SDMX-JSON header from a pysdmx Header."""
        if msg_version == "2.0.0":
            schema = (
                "https://raw.githubusercontent.com/sdmx-twg/sdmx-json/"
                f"develop/structure-message/tools/schemas/{msg_version}/"
                f"sdmx-json-{msg_type}-schema.json"
            )
        else:
            schema = (
                f"https://json.sdmx.org/2.1/sdmx-json-{msg_type}-schema.json"
            )
        return JsonHeader(
            header.id,
            ensure_tz_aware(header.prepared),
            header.sender,
            header.test,
            receivers=header.receiver or None,
            schema=schema,
        )
