import re
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from numbers import Integral, Real
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Dict,
    Literal,
    Optional,
    Sequence,
    Tuple,
    Union,
)

from msgspec import Struct
from msgspec.structs import force_setattr

from pysdmx.errors import Invalid


class Annotation(
    Struct, frozen=True, omit_defaults=True, repr_omit_defaults=True
):
    """Annotation class.

    It is used to convey extra information to describe any
    SDMX construct.

    This information may be in the form of a URL reference and/or
    a multilingual text (represented by the association to
    InternationalString).

    Attributes:
        id: The identifier of the annotation.
        title: The title of the annotation.
        type: The type of the annotation.
        url: The URL of the annotation.
        text: The value of the annotation.
    """

    id: Optional[str] = None
    title: Optional[str] = None
    text: Optional[str] = None
    url: Optional[str] = None
    type: Optional[str] = None

    @property
    def value(self) -> Optional[str]:
        """Alias to text."""
        return self.text

    def __str__(self) -> str:
        """Custom string representation without the class name."""
        processed_output = []
        for attr, value, *_ in self.__rich_repr__():  # type: ignore[misc]
            processed_output.append(f"{attr}: {value}")
        return f"{', '.join(processed_output)}"

    def __repr__(self) -> str:
        """Custom __repr__ that omits empty sequences."""
        attrs = []
        for attr, value, *_ in self.__rich_repr__():  # type: ignore[misc]
            attrs.append(f"{attr}={repr(value)}")
        return f"{self.__class__.__name__}({', '.join(attrs)})"


class AnnotableArtefact(
    Struct,
    frozen=True,
    omit_defaults=True,
    repr_omit_defaults=True,
    kw_only=True,
):
    """Annotable Artefact class.

    Superclass of all SDMX artefacts.
    Contains the list of annotations.

    Attributes:
        annotations: The list of annotations attached to the artefact.
    """

    annotations: Sequence[Annotation] = ()

    def __str__(self) -> str:
        """Custom string representation without the class name."""
        processed_output = []
        for attr, value, *_ in self.__rich_repr__():  # type: ignore[misc]
            # str is taken as a Sequence, so we need to check it's not a str
            if isinstance(value, Sequence) and not isinstance(value, str):
                # Handle non-empty lists
                if value:
                    class_name = value[0].__class__.__name__
                    value = f"{len(value)} {class_name.lower()}s"
                # redundant if check for python 3.9 and lower versions cov
                if not value:
                    continue

            processed_output.append(f"{attr}: {value}")
        return f"{', '.join(processed_output)}"

    def __repr__(self) -> str:
        """Custom __repr__ that omits empty sequences."""
        attrs = []
        for attr, value, *_ in self.__rich_repr__():  # type: ignore[misc]
            # Omit empty sequences
            if isinstance(value, (list, tuple, set)) and not value:
                continue
            attrs.append(f"{attr}={repr(value)}")
        return f"{self.__class__.__name__}({', '.join(attrs)})"


class IdentifiableArtefact(AnnotableArtefact, frozen=True, omit_defaults=True):
    """Identifiable Artefact class.

    Provides identity to all derived classes. It also provides annotations
    to derive classes because it is a subclass of AnnotableArtefact.

    Attributes:
        id: The identifier of the artefact.
        uri: The URI of the artefact.
        urn: The URN of the artefact.
    """

    id: str  # type: ignore[misc, unused-ignore]
    uri: Optional[str] = None
    urn: Optional[str] = None


class NameableArtefact(IdentifiableArtefact, frozen=True, omit_defaults=True):
    """Nameable Artefact class.

    Provides a name and a description to all derived classes.

    Attributes:
        name: The name of the artefact.
        description: The description of the artefact.
    """

    name: Optional[str] = None
    description: Optional[str] = None


class VersionableArtefact(NameableArtefact, frozen=True, omit_defaults=True):
    """Versionable Artefact class.

    Provides a version to all derived classes.

    Attributes:
        version: The version of the artefact.
        valid_from: The date from which the artefact is valid.
        valid_to: The date to which the artefact is valid.
    """

    version: str = "1.0"
    valid_from: Optional[datetime] = None
    valid_to: Optional[datetime] = None


class Item(NameableArtefact, frozen=True, omit_defaults=True):
    """Item class.

    The Item is an item of content in an Item Scheme. This may be a
    concept in a concept scheme, a code in a codelist, etc.

    Parent and child attributes (hierarchy) have been removed for simplicity.
    """


class DataType(str, Enum):
    """The expected data type for a concept or representation."""

    ALPHA = "Alpha"
    """The alphabetic character set of A-Z, a-z.."""
    ALPHA_NUM = "AlphaNumeric"
    """The character set of A-Z, a-z and 0-9."""
    BASIC_TIME_PERIOD = "BasicTimePeriod"
    """The ISO standard periods."""
    BIG_INTEGER = "BigInteger"
    """Immutable arbitrary-precision signed integer."""
    BOOLEAN = "Boolean"
    """True or False."""
    COUNT = "Count"
    """A simple incrementing integer type."""
    DATE = "GregorianDay"
    """A ISO 8601 date (e.g. ``2011-06-17``)."""
    DATE_TIME = "DateTime"
    """An ISO 8601 point in time."""
    DAY = "Day"
    """A day in the ISO 8601 calendar (e.g. ``---31``)."""
    DECIMAL = "Decimal"
    """Immutable arbitrary-precision signed decimal number."""
    DOUBLE = "Double"
    """A decimal number (8 bytes)."""
    DURATION = "Duration"
    """An ISO 8601 duration."""
    EXC_VAL_RANGE = "ExclusiveValueRange"
    """Value facets provide the exclusive boundaries of a numeric range."""
    FLOAT = "Float"
    """A decimal number (4 bytes)."""
    GEO_INFO = "GeospatialInformation"
    """A string describing geographical features."""
    GREGORIAN_TIME_PERIOD = "GregorianTimePeriod"
    """This is the union of YEAR, YEAR_MONTH, and DATE."""
    INC_VAL_RANGE = "InclusiveValueRange"
    """Value facets provide the inclusive boundaries of a numeric range."""
    INCREMENTAL = "Incremental"
    """An incrementable value (either a whole or decimal number)."""
    INTEGER = "Integer"
    """A whole number (4 bytes)."""
    LONG = "Long"
    """A whole number (8 bytes)."""
    MONTH = "Month"
    """A month in the ISO 8601 calendar (e.g. ``--12``)."""
    MONTH_DAY = "MonthDay"
    """A month day in the ISO 8601 calendar (e.g. ``--12-31``)."""
    NUMERIC = "Numeric"
    """The simple numeric character set of 0-9, treated as a string."""
    PERIOD = "ObservationalTimePeriod"
    """A reporting period. The format varies with the frequency."""
    REP_DAY = "ReportingDay"
    """The SDMX reporting period for daily frequency (e.g. 2025-D001)."""
    REP_MONTH = "ReportingMonth"
    """The SDMX reporting period for monthly frequency (e.g. 2025-M01)."""
    REP_QUARTER = "ReportingQuarter"
    """The SDMX reporting period for quarterly frequency (e.g. 2025-Q1)."""
    REP_SEMESTER = "ReportingSemester"
    """The SDMX reporting period for half-yearly frequency (e.g. 2025-S1)."""
    REP_TIME_PERIOD = "ReportingTimePeriod"
    """Standard reporting periods in SDMX."""
    REP_TRIMESTER = "ReportingTrimester"
    """The SDMX reporting period for trimestrial frequency (e.g. 2025-T1)."""
    REP_WEEK = "ReportingWeek"
    """The SDMX reporting period for weekly frequency (e.g. 2025-W01)."""
    REP_YEAR = "ReportingYear"
    """The SDMX reporting period for yearly frequency (e.g. 2025-A1)."""
    SHORT = "Short"
    """A whole number (2 bytes)."""
    STD_TIME_PERIOD = "StandardTimePeriod"
    """The ISO standard periods and the SDMX reporting periods."""
    STRING = "String"
    """A string (as immutable sequence of Unicode code points)."""
    TIME = "Time"
    """An ISO 8601 time (e.g. ``12:50:42``)."""
    TIME_RANGE = "TimeRange"
    """A time period defined by a distinct start and a duration."""
    URI = "URI"
    """A uniform resource identifier, such as a URL."""
    XHTML = "XHTML"
    """XHTML (or HTML) markup."""
    YEAR = "GregorianYear"
    """An ISO 8601 year (e.g. ``2000``)."""
    YEAR_MONTH = "GregorianYearMonth"
    """An ISO 8601 year and month (e.g. ``2000-01``)."""

    def __str__(self) -> str:
        """Data Type String representation."""
        return self.value

    def __repr__(self) -> str:
        """Data Type String representation."""
        return f"{self.__class__.__name__}.{self._name_}"


if TYPE_CHECKING:  # pragma: no cover
    TimeFacet = Union[datetime, str]
else:
    # msgspec cannot decode a union of datetime and str, so the type is
    # relaxed at runtime and the values are set in Facets.__post_init__.
    TimeFacet = Any

# The time facets held as datetimes, i.e. dates and date-times. Besides
# the SDMX forms, the usual variants of a date-time are read (a space or
# a lowercase letter as separator, and an offset without colon).
_DATE_TIME = re.compile(
    r"(\d{4}-\d{2}-\d{2})(?:[Tt ](\d{2}:\d{2}:\d{2})(?:\.(\d+))?)?"
    r"(?:([Zz])|([+-]\d{2}):?(\d{2}))?"
)
# Any other SDMX standard time period, held as a string: a year, a month
# or a reporting period.
_TIME_PERIOD = re.compile(
    r"\d{4}(?:-(?:0[1-9]|1[0-2])|-(?:A1|S[12]|T[1-3]|Q[1-4]"
    r"|M(?:0[1-9]|1[0-2])|W(?:0[1-9]|[1-4]\d|5[0-3])"
    r"|D(?!000)(?:[0-2]\d{2}|3[0-5]\d|36[0-6])))?"
    r"(?:Z|[+-]\d{2}:\d{2})?"
)


def _to_time_facet(value: Union[datetime, str]) -> Union[datetime, str]:
    """Checks a time facet and converts it into a datetime, if possible.

    Args:
        value: The facet, as a datetime or as written in an SDMX message.

    Returns:
        A timezone-aware datetime if the value is a datetime, a date or
        a date-time (UTC is assumed when there is no timezone
        information), or the value as it is if it is any other SDMX
        standard time period (e.g. ``1950`` or ``2000-Q1``).

    Raises:
        Invalid: If the value is not an SDMX standard time period.
    """
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)
        return value
    m = _DATE_TIME.fullmatch(value)
    if m is not None:
        date, time, fraction, utc, hours, minutes = m.groups()
        iso = f"{date}T{time or '00:00:00'}.{(fraction or '0')[:6]:0<6}"
        iso += f"{hours}:{minutes}" if hours else "+00:00"
        try:
            return datetime.fromisoformat(iso)
        except ValueError:
            pass
    elif _TIME_PERIOD.fullmatch(value):
        return value
    raise Invalid(
        "Invalid facet",
        f"{value!r} is not an SDMX standard time period (e.g. 2000, "
        "2000-01, 2000-Q1, 2000-01-01 or 2000-01-01T00:00:00Z).",
    )


def _to_number(value: Any) -> Union[int, float]:
    """Converts a number into an integer, if it is one, or into a float."""
    return int(value) if isinstance(value, Integral) else float(value)


# The types allowed for each facet, how to describe them in an error and
# how to convert a value into the type held in the model.
_INTEGER = (Integral, "an integer", int)
_NUMBER = ((Real, Decimal), "a number", _to_number)
_STRING = (str, "a string", str)
_TIME = ((datetime, str), "a datetime or a string", _to_time_facet)
_BOOLEAN = (bool, "a boolean", bool)
_FACET_TYPES: Dict[str, Tuple[Any, str, Callable[[Any], Any]]] = {
    "min_length": _INTEGER,
    "max_length": _INTEGER,
    "min_value": _NUMBER,
    "max_value": _NUMBER,
    "start_value": _NUMBER,
    "end_value": _NUMBER,
    "interval": _NUMBER,
    "time_interval": _STRING,
    "decimals": _INTEGER,
    "pattern": _STRING,
    "start_time": _TIME,
    "end_time": _TIME,
    "is_sequence": _BOOLEAN,
    "is_multilingual": _BOOLEAN,
}


class Facets(Struct, frozen=True, omit_defaults=True, repr_omit_defaults=True):
    """Additional information about the expected values.

    The facets that apply vary with the type. For example,
    ``min_mength`` and ``max_length`` are typically used with
    strings, while ``start_value`` and ``end_value`` are typically
    used with numeric sequences.
    """

    min_length: Optional[int] = None
    """The minimum length for the value (e.g. ``1`` character)."""
    max_length: Optional[int] = None
    """The maximum length for the value (e.g. ``256`` characters)."""
    min_value: Optional[Union[int, float]] = None
    """Used by ranges to indicate what the lower bound of the range is."""
    max_value: Optional[Union[int, float]] = None
    """Used by ranges to indicate what the upper bound of the range is."""
    start_value: Optional[Union[int, float]] = None
    """Used in a numeric sequence to indicate its starting point."""
    end_value: Optional[Union[int, float]] = None
    """Used in a numeric sequence to indicate its ending point."""
    interval: Optional[Union[int, float]] = None
    """The permitted interval (increment) in a sequence."""
    time_interval: Optional[str] = None
    """The permitted duration in a time sequence."""
    decimals: Optional[int] = None
    """The number of characters allowed after the decimal separator."""
    pattern: Optional[str] = None
    """A regular expression the value must match."""
    start_time: Optional[TimeFacet] = None
    """Indicates the starting point of a sequence.

    Any SDMX standard time period is allowed. A date or a date-time is
    held as a ``datetime`` and any other period (e.g. ``1950`` or
    ``2000-Q1``) as a string. A string that is a date or a date-time is
    converted into a ``datetime``, and a ``datetime`` without timezone
    information is assumed to be expressed in UTC.
    """
    end_time: Optional[TimeFacet] = None
    """Indicates the ending point of a sequence.

    Any SDMX standard time period is allowed. A date or a date-time is
    held as a ``datetime`` and any other period (e.g. ``1950`` or
    ``2000-Q1``) as a string. A string that is a date or a date-time is
    converted into a ``datetime``, and a ``datetime`` without timezone
    information is assumed to be expressed in UTC.
    """
    is_sequence: bool = False
    """Whether the values are intended to be ordered."""
    is_multilingual: bool = False
    """Whether the text can be in multiple languages."""

    def __post_init__(self) -> None:
        """Checks the facets and converts them into the types of the model.

        Raises:
            Invalid: If a facet does not have the expected type, or a
                time facet is not an SDMX standard time period.
        """
        for facet, (types, expected, convert) in _FACET_TYPES.items():
            value = getattr(self, facet)
            if value is None and types is not bool:
                continue
            # A boolean is an integer in Python, but not in SDMX.
            if not isinstance(value, types) or (
                isinstance(value, bool) and types is not bool
            ):
                raise Invalid(
                    "Invalid facet",
                    f"{facet} must be {expected}, not {type(value).__name__}.",
                )
            converted = convert(value)
            if converted is not value:
                force_setattr(self, facet, converted)

    def __str__(self) -> str:
        """Custom string representation without the class name."""
        processed_output = []
        for attr, value, *_ in self.__rich_repr__():  # type: ignore[misc]
            processed_output.append(f"{attr}: {value}")
        return f"{', '.join(processed_output)}"

    def __repr__(self) -> str:
        """Custom __repr__ that omits empty sequences."""
        attrs = []
        for attr, value, *_ in self.__rich_repr__():  # type: ignore[misc]
            attrs.append(f"{attr}={repr(value)}")
        return f"{self.__class__.__name__}({', '.join(attrs)})"


class Contact(
    Struct, frozen=True, omit_defaults=True, repr_omit_defaults=True
):
    """Contact details such as the name of a contact and his email address.

    Attributes:
        id: An identifier for a contact. If the contact represents a person,
            this could be the person's username in the organisation.
        name: The contact name, which could be the name of a person, the name
            of a service ("e.g. Support"), etc.
        department: The department in which the contact is located (e.g.
            "Statistics").
        role: The contact's role, which could be his job title, or a role such
            as data owner, data steward, subject matter expert, etc.
        telephones: A list of telephone numbers.
        faxes: A list of fax numbers.
        uris: A list of URLs relevant for the contact (e.g. a link to an online
            form that can be used to send questions, a link to a support forum,
            etc.).
        emails: a list of email addresses.
    """

    id: Optional[str] = None
    name: Optional[str] = None
    department: Optional[str] = None
    role: Optional[str] = None
    telephones: Optional[Sequence[str]] = None
    faxes: Optional[Sequence[str]] = None
    uris: Optional[Sequence[str]] = None
    emails: Optional[Sequence[str]] = None

    def __str__(self) -> str:
        """Custom string representation without the class name."""
        processed_output = []
        for attr, value, *_ in self.__rich_repr__():  # type: ignore[misc]
            # str is taken as a Sequence, so we need to check it's not a str
            if isinstance(value, Sequence) and not isinstance(value, str):
                # Handle non-empty lists
                if not value:
                    continue
                class_name = value[0].__class__.__name__
                value = f"{len(value)} {class_name.lower()}s"

            processed_output.append(f"{attr}: {value}")
        return f"{', '.join(processed_output)}"

    def __repr__(self) -> str:
        """Custom __repr__ that omits empty sequences."""
        attrs = []
        for attr, value, *_ in self.__rich_repr__():  # type: ignore[misc]
            # Omit empty sequences
            if isinstance(value, (list, tuple, set)) and not value:
                continue
            attrs.append(f"{attr}={repr(value)}")
        return f"{self.__class__.__name__}({', '.join(attrs)})"


class Organisation(Item, frozen=True, omit_defaults=True):
    """Organisation class.

    Attributes:
        contacts: The contact of the agency.
        dataflows: The dataflows relevant for the organisation. For example,
            the list of dataflows for which a data provider provides data.
    """

    contacts: Sequence[Contact] = ()
    dataflows: Sequence["DataflowRef"] = ()

    def __hash__(self) -> int:
        """Returns the organisation's hash."""
        return hash(self.id)


class Agency(Organisation, frozen=True, omit_defaults=True):
    """An organisation that maintains structural metadata.

    This includes statistical classifications, glossaries,
    structural metadata such as Data and Metadata Structure
    Definitions, Concepts and Code lists.
    """


class DataProvider(Organisation, frozen=True, omit_defaults=True):
    """An organisation that provides data."""


class MetadataProvider(Organisation, frozen=True, omit_defaults=True):
    """An organisation that provides reference metadata."""


class DataConsumer(Organisation, frozen=True, omit_defaults=True):
    """An organisation that collects data or metadata."""


class MaintainableArtefact(
    VersionableArtefact, frozen=True, omit_defaults=True
):
    """Maintainable Artefact class.

    An abstract class to group together primary structural metadata
    artefacts that are maintained by an Agency.

    Attributes:
        is_final: Whether the artefact is final.
        is_external_reference: Whether the artefact is an external reference.
        service_url: The URL of the service.
        structure_url: The URL of the structure.
        agency: The maintainer of the artefact.
    """

    is_final: bool = False
    is_external_reference: bool = False
    service_url: Optional[str] = None
    structure_url: Optional[str] = None
    agency: Union[str, Agency] = ""

    def __post_init__(self) -> None:
        """Additional validation checks for maintainable artefacts."""
        if not self.agency:
            raise Invalid(
                "Missing agency",
                "Maintainable artefacts must reference an agency.",
            )

    @property
    def short_urn(self) -> str:
        """Returns the short URN for the artefact.

        A short URN follows the syntax: Type=Agency:Id(Version). For example:
        Codelist=SDMX:CL_FREQ(1.0)

        Returns:
            The short URN for the artefact.
        """
        agency = (
            self.agency.id if isinstance(self.agency, Agency) else self.agency
        )
        return f"{self.__class__.__name__}={agency}:{self.id}({self.version})"


class ItemScheme(MaintainableArtefact, frozen=True, omit_defaults=True):
    """ItemScheme class.

    The descriptive information for an arrangement or division of objects
    into groups based on characteristics, which the objects have in common.

    Attributes:
        items: The list of items in the scheme.
        is_partial: Whether the scheme is partial.
    """

    items: Sequence[Item] = ()
    is_partial: bool = False

    def search(
        self,
        query: str,
        use_regex: bool = False,
        fields: Literal["name", "description", "all"] = "all",
    ) -> Sequence[Item]:
        """Search for items matching the query.

        Args:
            query: The substring or regex pattern to search for.
            use_regex: Whether to treat the query as a regex (default: False).
            fields: The fields to search in (default: all textual fields).

        Returns:
           Items that match the query.
        """
        if not query:
            raise Invalid(
                "Invalid search", "The query string cannot be empty."
            )

        # Determine which fields to search in
        search_fields = (
            ["name", "description"] if fields == "all" else [fields]
        )

        # Transform plain text queries into a regex
        if not use_regex:
            query = re.escape(query)

        pattern = re.compile(query, re.IGNORECASE if not use_regex else 0)

        all_items = getattr(self, "all_items", "")
        items = all_items or self.items

        return [
            item  # type: ignore[misc]
            for item in items
            if any(
                pattern.search(str(getattr(item, field, "")))
                for field in search_fields
            )
        ]


class DataflowRef(
    Struct, frozen=True, omit_defaults=True, repr_omit_defaults=True, tag=True
):
    """A unique reference to a dataflow.

    Attributes:
        id: The dataflow identifier (e.g. BIS_MACRO).
        agency: The organisation (or unit) responsible for the dataflow.
        version: The version of the dataflow (e.g. 1.0).
        name: The name of the dataflow. This is optional as, typically,
            a dataflow reference wouldn't have this information, but it
            has been added as it can be useful in a data discovery
            scenario, for example, in category scheme queries.
    """

    agency: str
    id: str
    version: str = "1.0"
    name: Optional[str] = None

    def __hash__(self) -> int:
        """Returns the dataflow reference's hash."""
        return hash((self.agency, self.id, self.version))

    def __eq__(self, other: Any) -> bool:
        """Whether the 2 objects are equal."""
        return (
            self.__class__ == other.__class__
            and self.agency == other.agency
            and self.id == other.id
            and self.version == other.version
        )

    def __str__(self) -> str:
        """Short_urn representation of the dataflow reference."""
        return f"Dataflow={self.agency}:{self.id}({self.version})"

    def __repr__(self) -> str:
        """Custom __repr__ that omits empty sequences."""
        attrs = []
        for attr, value, *_ in self.__rich_repr__():  # type: ignore[misc]
            attrs.append(f"{attr}={repr(value)}")
        return f"{self.__class__.__name__}({', '.join(attrs)})"


class Reference(Struct, frozen=True, repr_omit_defaults=True, tag=True):
    """The coordinates of an SDMX maintainable artefact.

    Attributes:
        sdmx_type: The type of SDMX artefact (``codelist``, etc.)
        agency: The maintainer of the artefact (e.g. ``BIS``, ``SDMX``, etc.)
        id: The artefact ID (e.g. ``CL_FREQ``)
        version: The artefact version (e.g. ``1.0.0``)
    """

    sdmx_type: str
    agency: str
    id: str
    version: str

    def __str__(self) -> str:
        """Returns a string representation of the object."""
        return f"{self.sdmx_type}={self.agency}:{self.id}({self.version})"


class ItemReference(Struct, frozen=True, repr_omit_defaults=True, tag=True):
    """The coordinates of an SDMX non-nested item.

    Attributes:
        sdmx_type: The type of SDMX artefact (``concept``, etc.)
        agency: The maintainer of the artefact (e.g. ``BIS``, etc.)
        id: The maintainable ID (e.g. ``CL_FREQ``)
        version: The artefact version (e.g. ``1.0.0``)
        item_id: The item ID (e.g. ``A``)
    """

    sdmx_type: str
    agency: str
    id: str
    version: str
    item_id: str

    def __str__(self) -> str:
        """Returns a string representation of the object."""
        return (
            f"{self.sdmx_type}={self.agency}:{self.id}"
            f"({self.version}).{self.item_id}"
        )
