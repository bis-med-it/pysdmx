"""Parsers for reading metadata."""

from collections import defaultdict
from contextlib import suppress
from datetime import datetime
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Optional,
    Sequence,
    Set,
    Tuple,
    Type,
    Union,
)

from msgspec import Struct
from msgspec.structs import asdict, replace

from pysdmx.errors import Invalid
from pysdmx.io.xml.__tokens import (
    AFTER_PERIOD,
    AGENCIES,
    AGENCY,
    AGENCY_ID,
    AGENCY_SCHEME,
    ALIAS,
    ALIAS_LOW,
    ANNOTATION,
    ANNOTATION_TEXT,
    ANNOTATION_TITLE,
    ANNOTATION_TYPE,
    ANNOTATION_URL,
    ANNOTATIONS,
    AS_STATUS,
    ATT,
    ATT_LIST,
    ATT_LVL,
    ATT_REL,
    ATTACH_GROUP,
    AVAILABILITY_CONS,
    AVAILABILITY_CONSTRAINTS,
    BEFORE_PERIOD,
    CATEGORISATION,
    CATEGORISATIONS,
    CATEGORY,
    CATEGORY_SCHEME,
    CATEGORY_SCHEMES,
    CL,
    CL_LOW,
    CLASS,
    CLS,
    CODE,
    CODE_ID,
    CODELIST_ALIAS_REF,
    CODES_LOW,
    COMPONENT_MAP,
    COMPONENT_MAPS,
    COMPS,
    CON,
    CON_CONS,
    CON_ID,
    CON_LOW,
    CON_ROLE,
    CON_SCHEMES,
    CONCEPTS,
    CONS_ATT,
    CONSTRAINTS,
    CONTACT,
    CONTEXT_OBJECT,
    CORE_REP,
    CS,
    CUBE_REGION,
    CUSTOM_TYPE,
    CUSTOM_TYPE_SCHEME,
    CUSTOM_TYPE_SCHEMES,
    CUSTOM_TYPES,
    DATA_CONS,
    DATA_CONSTRAINTS,
    DATA_CONSUMER,
    DATA_CONSUMER_SCHEME,
    DATA_CONSUMER_SCHEMES,
    DATA_KEY_SET,
    DATA_PROV,
    DATA_PROVIDER_SCHEME,
    DATA_PROVIDER_SCHEMES,
    DATE_PATTERN_MAP,
    DEPARTMENT,
    DESC,
    DFW,
    DFW_ALIAS_LOW,
    DFW_LOW,
    DFWS,
    DIM,
    DIM_LIST,
    DIM_REF,
    DSD,
    DSD_COMPS,
    DSDS,
    DTYPE,
    EMAIL,
    EMAILS,
    END_PERIOD,
    ENUM,
    ENUM_FORMAT,
    FACETS,
    FAX,
    FAXES,
    FIXED_VALUE_MAP,
    FIXED_VALUE_MAPS,
    GROUP,
    GROUP_DIM,
    GROUPS_LOW,
    HAS_FORMAL_LEVELS,
    HIERARCHICAL_CODE,
    HIERARCHICAL_CODELIST,
    HIERARCHICAL_CODELISTS,
    HIERARCHIES,
    HIERARCHY,
    HIERARCHY_ASSOCIATION,
    HIERARCHY_ASSOCIATIONS,
    ID,
    INCLUDE,
    INCLUDED,
    INCLUDED_CODELIST,
    IS_EXTERNAL_REF,
    IS_EXTERNAL_REF_LOW,
    IS_FINAL,
    IS_FINAL_LOW,
    IS_INCLUSIVE,
    IS_PARTIAL,
    IS_PARTIAL_LOW,
    IS_PRESENTATIONAL,
    KEY,
    KEY_VALUE,
    LEVEL,
    LEVELED,
    LINK,
    LINKED_HIERARCHY,
    LINKED_OBJECT,
    LOCAL_CODES_LOW,
    LOCAL_DTYPE,
    LOCAL_ENUM_REF,
    LOCAL_FACETS_LOW,
    LOCAL_REP,
    MANDATORY,
    MANDATORY_LOW,
    MAX_OCCURS,
    ME_LIST,
    ME_REL,
    MEASURE,
    METADATA,
    METADATA_ATT,
    METADATA_ATT_LIST,
    METADATA_PROVIDER,
    METADATA_PROVIDER_SCHEME,
    METADATA_PROVIDER_SCHEMES,
    METADATAFLOW,
    METADATAFLOWS,
    MIN_OCCURS,
    MPA,
    MPAS,
    MSD,
    MSD_COMPS,
    MSDS,
    MSR,
    NAME,
    NAME_PER,
    NAME_PER_SCHEME,
    NAME_PER_SCHEMES,
    NAME_PERS,
    OBSERVATION,
    ORGS,
    PACKAGE,
    PAR_ID,
    PAR_VER,
    PROV_AGREEMENT,
    PROV_AGREEMENTS,
    QUERY_EXTRACTION,
    REF,
    REPRESENTATION_MAP,
    REPRESENTATION_MAPS,
    REQUIRED,
    ROLE,
    RULE,
    RULE_SCHEME,
    RULE_SCHEMES,
    RULESETS,
    SER_URL,
    SER_URL_LOW,
    SOURCE,
    START_PERIOD,
    STR_URL,
    STR_URL_LOW,
    STR_USAGE,
    STRUCTURE,
    STRUCTURE_MAP,
    STRUCTURE_MAPS,
    TARGET,
    TELEPHONE,
    TELEPHONES,
    TEXT,
    TEXT_FORMAT,
    TEXT_TYPE,
    TIME_DIM,
    TIME_RANGE,
    TITLE,
    TRANS_SCHEME,
    TRANS_SCHEMES,
    TRANSFORMATION,
    TRANSFORMATIONS,
    TYPE,
    UDO,
    UDO_SCHEME,
    UDO_SCHEMES,
    UDOS,
    URI,
    URIS,
    URL,
    URL_EXTRACTION,
    URN,
    USAGE,
    VALID_FROM,
    VALID_FROM_LOW,
    VALID_TO,
    VALID_TO_LOW,
    VALUE,
    VALUE_ITEM,
    VALUE_LIST,
    VALUE_LIST_LOW,
    VALUE_LISTS,
    VERSION,
    VTL_CL_MAPP,
    VTL_CON_MAPP,
    VTL_DS_MAPP,
    VTL_EXECUTION,
    VTL_EXECUTIONS,
    VTL_MAPPING_SCHEME,
    VTLMAPPING,
    VTLMAPPING_SCHEMES,
    VTLMAPPINGS,
)
from pysdmx.io.xml.utils import add_list
from pysdmx.model import (
    AgencyScheme,
    AvailabilityConstraint,
    Categorisation,
    Category,
    CategoryScheme,
    Code,
    Codelist,
    ComponentMap,
    Concept,
    ConceptScheme,
    ConstraintAttachment,
    CubeKeyValue,
    CubeRegion,
    CubeTimeRange,
    CubeValue,
    DataConstraint,
    DataConsumer,
    DataConsumerScheme,
    DataKey,
    DataKeyValue,
    DataProvider,
    DataProviderScheme,
    DataType,
    DatePatternMap,
    Facets,
    FixedValueMap,
    HierarchicalCode,
    Hierarchy,
    HierarchyAssociation,
    ImplicitComponentMap,
    KeySet,
    LevelType,
    MetadataComponent,
    Metadataflow,
    MetadataProvider,
    MetadataProviderScheme,
    MetadataProvisionAgreement,
    MetadataStructure,
    MultiComponentMap,
    MultiRepresentationMap,
    MultiValueMap,
    RepresentationMap,
    StructureMap,
    TimePeriodBoundary,
    ValueMap,
    VtlCodelistMapping,
    VtlConceptMapping,
)
from pysdmx.model.__base import (
    Agency,
    Annotation,
    Contact,
    DataflowRef,
    Item,
    ItemReference,
    ItemScheme,
    Reference,
)
from pysdmx.model.dataflow import (
    ArrayBoundaries,
    Component,
    Components,
    Dataflow,
    DataStructureDefinition,
    Group,
    ProvisionAgreement,
    Role,
)
from pysdmx.model.vtl import (
    CustomType,
    CustomTypeScheme,
    FromVtlMapping,
    NamePersonalisation,
    NamePersonalisationScheme,
    QueryExtraction,
    QueryParameter,
    Ruleset,
    RulesetScheme,
    ToVtlMapping,
    Transformation,
    TransformationScheme,
    UrlExtraction,
    UserDefinedOperator,
    UserDefinedOperatorScheme,
    VtlDataflowMapping,
    VtlDatasetMapping,
    VtlExecution,
    VtlMapping,
    VtlMappingScheme,
)
from pysdmx.util import (
    ensure_tz_aware,
    find_by_urn,
    is_final,
    parse_item_urn,
    parse_short_item_urn,
    parse_urn,
)

T = Any


def _identity(x: T) -> T:
    return x


def _convert(converter: Callable[[Any], Any], value: Any) -> Any:
    """Applies a converter to a value, or to each item if it is a list."""
    if isinstance(value, list):
        return [converter(v) for v in value]
    return converter(value)


STRUCTURES_MAPPING = {
    CL: Codelist,
    VALUE_LIST: Codelist,
    AGENCY_SCHEME: AgencyScheme,
    DATA_PROVIDER_SCHEME: DataProviderScheme,
    METADATA_PROVIDER_SCHEME: MetadataProviderScheme,
    DATA_CONSUMER_SCHEME: DataConsumerScheme,
    CS: ConceptScheme,
    DFWS: Dataflow,
    DSDS: DataStructureDefinition,
    RULE_SCHEME: RulesetScheme,
    UDO_SCHEME: UserDefinedOperatorScheme,
    TRANS_SCHEME: TransformationScheme,
    VTL_MAPPING_SCHEME: VtlMappingScheme,
    STRUCTURE_MAP: StructureMap,
    COMPONENT_MAP: ComponentMap,
    FIXED_VALUE_MAP: FixedValueMap,
    DATE_PATTERN_MAP: DatePatternMap,
    REPRESENTATION_MAP: RepresentationMap,
    NAME_PER_SCHEME: NamePersonalisationScheme,
    CUSTOM_TYPE_SCHEME: CustomTypeScheme,
    PROV_AGREEMENTS: ProvisionAgreement,
    VTL_EXECUTIONS: VtlExecution,
    METADATAFLOWS: Metadataflow,
    MSDS: MetadataStructure,
    MPAS: MetadataProvisionAgreement,
    CONSTRAINTS: DataConstraint,
    DATA_CONSTRAINTS: DataConstraint,
    CATEGORY_SCHEME: CategoryScheme,
    CATEGORISATION: Categorisation,
}
ITEMS_CLASSES = {
    AGENCY: Agency,
    DATA_PROV: DataProvider,
    METADATA_PROVIDER: MetadataProvider,
    DATA_CONSUMER: DataConsumer,
    CODE: Code,
    VALUE_ITEM: Code,
    CATEGORY: Category,
    CON: Concept,
    RULE: Ruleset,
    UDO: UserDefinedOperator,
    TRANSFORMATION: Transformation,
    VTLMAPPING: VtlDataflowMapping,
    VTL_CL_MAPP: VtlCodelistMapping,
    VTL_CON_MAPP: VtlConceptMapping,
    NAME_PER: NamePersonalisation,
    CUSTOM_TYPE: CustomType,
}

# Item-class tokens whose items are Organisations (and may carry contacts).
ORG_ITEM_CLASSES = (AGENCY, DATA_PROV, METADATA_PROVIDER, DATA_CONSUMER)

# Organisation scheme tokens mapped to their item tokens. In SDMX-ML 2.1 all
# of these schemes may appear together inside a single OrganisationSchemes
# wrapper.
ORG_SCHEME_ITEMS = {
    AGENCY_SCHEME: AGENCY,
    DATA_PROVIDER_SCHEME: DATA_PROV,
    DATA_CONSUMER_SCHEME: DATA_CONSUMER,
    METADATA_PROVIDER_SCHEME: METADATA_PROVIDER,
}

COMP_TYPES = [DIM, ATT, MEASURE, MSR, GROUP_DIM]

ROLE_MAPPING = {
    DIM: Role.DIMENSION,
    ATT: Role.ATTRIBUTE,
    MEASURE: Role.MEASURE,
    MSR: Role.MEASURE,
}

FACETS_MAPPING = {
    "minLength": "min_length",
    "maxLength": "max_length",
    "minValue": "min_value",
    "maxValue": "max_value",
    "startValue": "start_value",
    "endValue": "end_value",
    "interval": "interval",
    "timeInterval": "time_interval",
    "decimals": "decimals",
    "pattern": "pattern",
    "startTime": "start_time",
    "endTime": "end_time",
    "isSequence": "is_sequence",
    "isMultiLingual": "is_multilingual",
}

# Facets that are not strings: integers, numbers and booleans.
INT_FACETS = ("min_length", "max_length", "decimals")
NUMBER_FACETS = (
    "min_value",
    "max_value",
    "start_value",
    "end_value",
    "interval",
)
BOOL_FACETS = ("is_sequence", "is_multilingual")
XS_BOOLEAN = {"true": True, "1": True, "false": False, "0": False}


def _parse_facet(facet: str, value: str) -> Any:
    """Converts a facet read from SDMX-ML into its type in the model.

    Args:
        facet: The name of the facet in the model.
        value: The facet, as written in the SDMX-ML message.

    Returns:
        A boolean, an integer or a number (an integer, if possible, or a
        float), depending on the facet. Any other facet is a string, and
        so is a value that cannot be converted, which Facets rejects.
    """
    if facet in BOOL_FACETS:
        return XS_BOOLEAN.get(value, value)
    with suppress(ValueError):
        if facet in INT_FACETS or facet in NUMBER_FACETS:
            return int(value)
    with suppress(ValueError):
        if facet in NUMBER_FACETS:
            return float(value)
    return value


def _parse_datetime(value: str) -> datetime:
    """Parses an SDMX-ML datetime into a timezone-aware datetime.

    Datetimes without timezone information are assumed to be expressed
    in UTC.

    Args:
        value: The datetime to be parsed.

    Returns:
        A timezone-aware datetime.
    """
    return ensure_tz_aware(
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    )


def _extract_text(element: Any) -> str:
    """Extracts the text from the element.

    Args:
        element: The element to extract the text from

    Returns:
        The text extracted from the element
    """
    if isinstance(element, list):
        aux = {}
        for language_element in element:
            if "lang" in language_element and language_element["lang"] == "en":
                aux = language_element
        if not aux:
            aux = element[0]
        element = aux
    if isinstance(element, dict) and "#text" in element:
        element = element["#text"]
    return element


def _format_lower_key(key: str, json_info: Dict[str, Any]) -> None:
    """Formats the key to lower case with underscores and returns it.

    Args:
        key: The key to be formatted
        json_info: The JSON information to be updated

    Returns:
        The formatted key in lower case

    """
    # Replaces the capital letters in the key with lower case,
    # adding an underscore before it if is not the first letter

    if key not in json_info:
        return
    formatted_key = key[0].lower() + "".join(
        "_" + c.lower() if c.isupper() else c for c in key[1:]
    )
    json_info[formatted_key] = json_info.pop(key)


class StructureParser(Struct):
    """StructureParser class for SDMX-ML."""

    agencies: Dict[str, AgencyScheme] = {}
    data_provider_schemes: Dict[str, DataProviderScheme] = {}
    metadata_provider_schemes: Dict[str, MetadataProviderScheme] = {}
    data_consumer_schemes: Dict[str, DataConsumerScheme] = {}
    codelists: Dict[str, Codelist] = {}
    valuelists: Dict[str, Codelist] = {}
    concepts: Dict[str, ConceptScheme] = {}
    datastructures: Dict[str, DataStructureDefinition] = {}
    dataflows: Dict[str, Dataflow] = {}
    provision_agreements: Dict[str, ProvisionAgreement] = {}
    metadatastructures: Dict[str, MetadataStructure] = {}
    metadataflows: Dict[str, Metadataflow] = {}
    metadata_provision_agreements: Dict[str, MetadataProvisionAgreement] = {}
    constraints: Dict[str, DataConstraint] = {}
    rulesets: Dict[str, RulesetScheme] = {}
    udos: Dict[str, UserDefinedOperatorScheme] = {}
    vtl_mappings: Dict[str, VtlMappingScheme] = {}
    structure_maps: Dict[str, StructureMap] = {}
    component_maps: Dict[str, ComponentMap] = {}
    fixed_value_maps: Dict[str, FixedValueMap] = {}
    representation_maps: Dict[
        str, Union[RepresentationMap, MultiRepresentationMap]
    ] = {}
    name_personalisations: Dict[str, NamePersonalisationScheme] = {}
    custom_types: Dict[str, CustomTypeScheme] = {}
    transformations: Dict[str, TransformationScheme] = {}
    category_schemes: Dict[str, CategoryScheme] = {}
    categorisations: Dict[str, Categorisation] = {}
    is_sdmx_30: bool = False

    def __format_contact(self, json_contact: Dict[str, Any]) -> Contact:
        """Creates a Contact object from a json_contact.

        Args:
            json_contact: The element to create the Contact object from

        Returns:
            Contact object created from the json_contact
        """
        self.__format_name_description(json_contact)

        xml_node_to_attribute = {
            NAME: NAME.lower(),
            DEPARTMENT: DEPARTMENT.lower(),
            ROLE: ROLE.lower(),
            URI: URIS,
            EMAIL: EMAILS,
            TELEPHONE: TELEPHONES,
            FAX: FAXES,
        }

        for k, v in xml_node_to_attribute.items():
            if k in json_contact:
                if k in [DEPARTMENT, ROLE]:
                    json_contact[v] = _extract_text(json_contact.pop(k))
                    continue
                field_info = add_list(json_contact.pop(k))
                for i, element in enumerate(field_info):
                    field_info[i] = _extract_text(element)
                json_contact[v] = tuple(field_info)

        return Contact(**json_contact)

    @staticmethod
    def __format_annotations(item_elem: Any) -> Dict[str, Any]:
        """Formats the annotations in this element.

        Args:
            item_elem: The element to be formatted

        Returns:
            annotations formatted
        """
        if LINK in item_elem:
            del item_elem[LINK]
        if ANNOTATIONS not in item_elem:
            return item_elem
        annotations = []

        ann = item_elem[ANNOTATIONS]
        ann[ANNOTATION] = add_list(ann[ANNOTATION])
        for e in ann[ANNOTATION]:
            if ANNOTATION_TITLE in e:
                e[TITLE] = e.pop(ANNOTATION_TITLE)
            if ANNOTATION_TYPE in e:
                e[TYPE] = e.pop(ANNOTATION_TYPE)
            if ANNOTATION_TEXT in e:
                e[TEXT] = _extract_text(e[ANNOTATION_TEXT])
                del e[ANNOTATION_TEXT]
            if ANNOTATION_URL in e:
                e[URL] = e.pop(ANNOTATION_URL)

            annotations.append(Annotation(**e))

        item_elem[ANNOTATIONS.lower()] = tuple(annotations)
        del item_elem[ANNOTATIONS]

        return item_elem

    @staticmethod
    def __format_name_description(element: Any) -> Dict[str, Any]:
        node = [NAME, DESC]
        for field in node:
            if field in element:
                element[field.lower()] = _extract_text(element[field])
                del element[field]
        return element

    @staticmethod
    def __format_facets(
        json_fac: Dict[str, Any], json_obj: Dict[str, Any]
    ) -> None:
        """Formats the facets from the JSON information.

        Args:
            json_fac: The element with the facets to be formatted
            json_obj: The element to store the formatted facets
        """
        if json_fac is None:
            return
        for key in json_fac:
            if key == TEXT_TYPE and json_fac[TEXT_TYPE] in list(DataType):
                json_obj["dtype"] = DataType(json_fac[TEXT_TYPE])

            if key in FACETS_MAPPING:
                facet_kwargs = {
                    FACETS_MAPPING[k]: _parse_facet(FACETS_MAPPING[k], v)
                    for k, v in json_fac.items()
                    if k in FACETS_MAPPING
                }
                json_obj[FACETS.lower()] = Facets(**facet_kwargs)

    @staticmethod
    def __format_validity(element: Dict[str, Any]) -> Dict[str, Any]:
        if VALID_FROM in element:
            element[VALID_FROM_LOW] = _parse_datetime(element.pop(VALID_FROM))
        if VALID_TO in element:
            element[VALID_TO_LOW] = _parse_datetime(element.pop(VALID_TO))
        return element

    @staticmethod
    def __format_urls(json_elem: Dict[str, Any]) -> Dict[str, Any]:
        """Formats the STR_URL and SER_URL keys in the element.

        Args:
            json_elem: The element to be formatted

        Returns:
            The json_elem with STR_URL and SER_URL keys formatted.
        """
        if STR_URL in json_elem:
            json_elem[STR_URL_LOW] = json_elem.pop(STR_URL)
        if SER_URL in json_elem:
            json_elem[SER_URL_LOW] = json_elem.pop(SER_URL)
        return json_elem

    def __format_agency(self, element: Dict[str, Any]) -> Dict[str, Any]:
        """Formats the AGENCY_ID key in the element to the maintainer.

        Args:
            element: The element with the Agency ID to be formatted

        Returns:
            element with the Agency ID formatted
        """
        element[AGENCY.lower()] = self.agencies.get(
            element[AGENCY_ID], element[AGENCY_ID]
        )
        del element[AGENCY_ID]
        return element

    def __format_orgs(self, json_orgs: Dict[str, Any]) -> Dict[str, Any]:
        """Formats the SDMX-ML 2.1 OrganisationSchemes wrapper.

        In SDMX-ML 2.1 every organisation scheme (agency, data provider,
        data consumer and metadata provider schemes) is nested inside a
        single ``OrganisationSchemes`` wrapper, so the wrapper may hold
        several scheme types at once. Each present type is dispatched to
        the generic scheme parser.
        """
        orgs: Dict[str, Any] = {}
        json_list = add_list(json_orgs)
        for e in json_list:
            self.__strip_agency_scheme_defaults(e)
            for scheme, item in ORG_SCHEME_ITEMS.items():
                if scheme in e:
                    orgs = {**orgs, **self.__format_scheme(e, scheme, item)}
        return orgs

    @staticmethod
    def __strip_agency_scheme_defaults(
        element: Dict[str, Any],
    ) -> None:
        """Remove default AgencyScheme fields before construction.

        The SDMX standard defines fixed values for AgencyScheme id,
        name, and version. Stripping them when they match the defaults
        aligns the XML reader with the JSON reader behavior. Only the
        AgencyScheme is stripped: the other organisation schemes have
        different defaults and are left untouched (matching the JSON
        reader).
        """
        if AGENCY_SCHEME not in element:
            return
        for s in add_list(element[AGENCY_SCHEME]):
            for k, v in [("id", "AGENCIES"), ("version", "1.0")]:
                if s.get(k) == v:
                    del s[k]
            name = s.get(NAME)
            if name is not None and _extract_text(name) == "AGENCIES":
                del s[NAME]

    @staticmethod
    def __provider_dataflows(
        agreements: Sequence[Tuple[str, str]],
    ) -> Dict[str, Set[DataflowRef]]:
        """Maps "agency:provider_id" to the set of provided dataflows.

        Mirrors the SDMX-JSON behavior where the dataflows attached to a
        (metadata) provider are derived from the (metadata) provision
        agreements. Each agreement is supplied as a
        ``(flow_urn, provider_urn)`` pair so the same logic serves both
        data and metadata provision agreements.
        """
        paprs: Dict[str, Set[DataflowRef]] = defaultdict(set)
        for flow_urn, provider_urn in agreements:
            df = parse_urn(flow_urn)
            ref = parse_short_item_urn(provider_urn)
            df_ref = DataflowRef(
                id=df.id, agency=df.agency, version=df.version
            )
            paprs[f"{ref.agency}:{ref.item_id}"].add(df_ref)
        return paprs

    def __enrich_provider_schemes(
        self,
        schemes: Dict[str, ItemScheme],
        scheme_type: Type[ItemScheme],
        agreements: Sequence[Tuple[str, str]],
    ) -> Dict[str, ItemScheme]:
        """Populates provider dataflows from the (metadata) agreements.

        Rebuilds each provider scheme of ``scheme_type`` so that every
        provider item carries the dataflows it provides, as derived from
        the supplied ``(flow_urn, provider_urn)`` agreement pairs.
        """
        if not schemes or not agreements:
            return schemes
        paprs = self.__provider_dataflows(agreements)
        enriched: Dict[str, ItemScheme] = {}
        for urn, scheme in schemes.items():
            if not isinstance(scheme, scheme_type):
                enriched[urn] = scheme
                continue
            agency = scheme.agency
            agency_id = agency.id if isinstance(agency, Agency) else agency
            items = [
                replace(
                    item,
                    dataflows=tuple(paprs[f"{agency_id}:{item.id}"]),
                )
                for item in scheme.items
            ]
            enriched[urn] = replace(scheme, items=tuple(items))
        return enriched

    def __format_representation(
        self, json_rep: Dict[str, Any], json_obj: Dict[str, Any]
    ) -> None:
        """Formats the representation in the JSON Representation."""
        if TEXT_FORMAT in json_rep:
            self.__format_facets(json_rep[TEXT_FORMAT], json_obj)

        if ENUM in json_rep and (
            len(self.codelists) > 0 or len(self.valuelists) > 0
        ):
            enum = json_rep[ENUM]
            if isinstance(enum, str):
                ref = parse_urn(enum)
            else:
                ref = enum.get(REF, enum)
            if isinstance(ref, dict) and "URN" in ref:
                codelist = find_by_urn(
                    list(self.codelists.values()), ref["URN"]
                )

            elif isinstance(ref, Reference):
                codelist = find_by_urn(
                    list(
                        self.codelists.values()
                        if ref.sdmx_type == CL
                        else self.valuelists.values()
                    ),
                    str(ref),
                )
            else:
                short_urn = str(
                    Reference(
                        sdmx_type=ref[CLASS],  # type: ignore[index]
                        agency=ref[AGENCY_ID],  # type: ignore[index]
                        id=ref[ID],  # type: ignore[index]
                        version=ref[VERSION],  # type: ignore[index]
                    )
                )
                codelist = self.codelists[short_urn]

            json_obj[CODES_LOW] = codelist
        if ENUM_FORMAT in json_rep:
            self.__format_facets(json_rep[ENUM_FORMAT], json_obj)

    def __format_local_rep(self, representation_info: Dict[str, Any]) -> None:
        rep: Dict[str, Any] = {}

        local_enum_ref = self.__local_enum_ref(representation_info[LOCAL_REP])

        self.__format_representation(representation_info[LOCAL_REP], rep)
        del representation_info[LOCAL_REP]

        if local_enum_ref is not None:
            representation_info[LOCAL_ENUM_REF] = local_enum_ref

        if CODES_LOW in rep:
            representation_info[LOCAL_CODES_LOW] = rep.pop(CODES_LOW)

        if DTYPE in rep:
            representation_info[LOCAL_DTYPE] = rep.pop(DTYPE)

        if FACETS.lower() in rep:
            representation_info[LOCAL_FACETS_LOW] = rep.pop(FACETS.lower())

    def __format_con_id(
        self, concept_ref: Union[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        if isinstance(concept_ref, str):
            item_reference = parse_urn(concept_ref)
        else:
            item_reference = ItemReference(
                sdmx_type=concept_ref[CLASS],
                agency=concept_ref[AGENCY_ID],
                id=concept_ref[PAR_ID],
                version=concept_ref[PAR_VER],
                item_id=concept_ref[ID],
            )
        scheme_reference = Reference(
            sdmx_type=CS,
            agency=item_reference.agency,
            id=item_reference.id,
            version=item_reference.version,
        )

        concept_scheme = self.concepts.get(str(scheme_reference))

        if concept_scheme is None:
            return {CON: item_reference}

        short_urn = str(item_reference)
        for con in concept_scheme.concepts:
            con_short = str(
                ItemReference(
                    sdmx_type=item_reference.sdmx_type,
                    agency=item_reference.agency,
                    id=item_reference.id,
                    version=item_reference.version,
                    item_id=con.id,
                )
            )

            if con_short == short_urn:
                if con.urn is None:
                    con = Concept(
                        **{
                            **asdict(con),
                            "urn": (
                                "urn:sdmx:org.sdmx.infomodel.conceptscheme."
                                f"{short_urn}"
                            ),
                        }
                    )
                return {CON: con}

        return {CON: item_reference}

    @staticmethod
    def __get_attachment_level(  # noqa: C901
        attribute: Dict[str, Any], element_info: Dict[str, Any]
    ) -> str:
        if DIM in attribute:
            dims = add_list(attribute[DIM])
            if dims and isinstance(dims[0], dict):
                dims = [dim[REF][ID] for dim in dims]
            att_level = ",".join(dims)
            # AttachmentGroup can only appear as sequence of the Dimension,
            # therefore we need to check first if a Dimension is present,
            # then the AttachmentGroup
            if ATTACH_GROUP in attribute:
                att_grp = add_list(attribute[ATTACH_GROUP])
                att_grp = [att[REF][ID] for att in att_grp]
                for grp in att_grp:
                    group_dims: List[str] = next(
                        (
                            g.dimensions
                            for g in element_info[GROUPS_LOW]
                            if g.id == grp
                        ),
                        [],
                    )
                    att_level += (
                        "," + ",".join(group_dims)
                        if len(group_dims) > 0
                        else ""
                    )
        elif GROUP in attribute:
            if isinstance(attribute[GROUP], dict) and REF in attribute[GROUP]:
                group_id = attribute[GROUP][REF][ID]
            else:
                group_id = attribute[GROUP]
            group_dimensions: List[str] = next(
                (
                    g.dimensions
                    for g in element_info[GROUPS_LOW]
                    if g.id == group_id
                ),
                [],
            )
            att_level = (
                ",".join(group_dimensions) if len(group_dimensions) > 0 else ""
            )
        elif OBSERVATION in attribute or MEASURE in attribute:
            att_level = "O"
        else:
            # For None (SDMX-2.1) or Dataflow (SDMX-3.0), attribute is
            # related to Dataset/Dataflow
            att_level = "D"

        return att_level

    def __format_vtl_references(
        self, json_elem: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Formats the references in the VTL element."""

        def extract_references(
            scheme: str,
            new_key: str,
            object_list: Dict[str, Any],
            as_list: bool = True,
        ) -> None:
            references = []
            if scheme in json_elem:
                scheme_entries = (
                    json_elem[scheme]
                    if isinstance(json_elem[scheme], list)
                    else [json_elem[scheme]]
                )
                for entry in scheme_entries:
                    if isinstance(entry, str):
                        entry_ref = parse_urn(entry)
                        ref_id = entry_ref.id
                        reference = entry_ref
                    else:
                        ref = entry[REF]
                        ref_id = ref[ID]
                        reference = Reference(
                            sdmx_type=ref[CLASS],
                            agency=ref[AGENCY_ID],
                            id=ref_id,
                            version=ref[VERSION],
                        )

                    matching_object = next(
                        (
                            obj
                            for obj in object_list.values()
                            if getattr(obj, ID, None) == ref_id
                        ),
                        None,
                    )

                    if matching_object:
                        references.append(matching_object)
                    else:
                        references.append(reference)

                if not as_list:
                    json_elem[new_key] = references[0]
                else:
                    json_elem[new_key] = tuple(references)
                json_elem.pop(scheme)

        extract_references(RULE_SCHEME, "ruleset_schemes", self.rulesets)
        extract_references(
            UDO_SCHEME, "user_defined_operator_schemes", self.udos
        )
        extract_references(
            VTL_MAPPING_SCHEME,
            "vtl_mapping_scheme",
            self.vtl_mappings,
            as_list=False,
        )
        extract_references(
            NAME_PER_SCHEME,
            "name_personalisation_scheme",
            self.name_personalisations,
            as_list=False,
        )
        extract_references(
            CUSTOM_TYPE_SCHEME,
            "custom_type_scheme",
            self.custom_types,
            as_list=False,
        )
        return json_elem

    def __format_dataflow(
        self,
        json_rep: Union[str, Dict[str, Any]],
        json_obj: Dict[str, Any],
    ) -> None:
        json_obj[DFW_ALIAS_LOW] = json_obj.pop(ALIAS_LOW)
        if isinstance(json_rep, str):
            ref_aux = parse_urn(json_rep)
            dataflow_ref = {
                "agency": ref_aux.agency,
                "id": ref_aux.id,
                "version": ref_aux.version,
            }
        else:
            dataflow_ref = {
                "agency": json_rep[REF][AGENCY_ID],
                "id": json_rep[REF][ID],
                "version": json_rep[REF][VERSION],
            }
        json_obj[DFW_LOW] = DataflowRef(**dataflow_ref)
        if isinstance(json_rep, dict) and REF in json_rep:
            json_rep.pop(REF)
        json_obj.pop(DFW)
        if self.dataflows:
            for dataflow in self.dataflows.values():
                if dataflow.id == dataflow_ref[ID]:
                    json_obj[DFW_LOW] = dataflow

    def __format_component_array_def(
        self, comp: Dict[str, Any], role: Role
    ) -> None:
        """Sets the array_def of a DSD attribute or measure, if any.

        SDMX-ML 3.x sets the number of values of attributes and measures
        with minOccurs and maxOccurs on their LocalRepresentation.
        """
        if role != Role.DIMENSION and isinstance(comp.get(LOCAL_REP), dict):
            array_def = self.__array_def(comp[LOCAL_REP])
            if array_def is not None:
                comp["array_def"] = array_def

    def __format_component(
        self, comp: Dict[str, Any], role: Role, element_info: Dict[str, Any]
    ) -> Component:
        comp[ROLE.lower()] = role
        comp[REQUIRED] = True

        self.__format_component_array_def(comp, role)
        self.__format_local_rep(comp) if LOCAL_REP in comp else None

        if LINK in comp:
            del comp[LINK]
        if isinstance(comp[CON_ID], dict) and REF in comp[CON_ID]:
            concept_id = self.__format_con_id(comp[CON_ID][REF])
        else:
            concept_id = self.__format_con_id(comp[CON_ID])
        comp[CON_LOW] = concept_id.pop(CON)
        del comp[CON_ID]

        # Attribute Handling
        if ATT_REL in comp:
            comp[ATT_LVL] = self.__get_attachment_level(
                comp[ATT_REL], element_info
            )
            del comp[ATT_REL]

        if ME_REL in comp:
            measures = add_list(comp[ME_REL][MSR])
            if len(measures) == 1 and measures[0] == "OBS_VALUE":
                comp[ATT_LVL] = "O"
            else:
                comp[ATT_LVL] = ",".join(measures)
            del comp[ME_REL]

        if AS_STATUS in comp or USAGE in comp:
            status_key = AS_STATUS if AS_STATUS in comp else USAGE
            if (
                comp[status_key] != MANDATORY
                and comp[status_key] != MANDATORY_LOW
            ):
                comp[REQUIRED] = False
            del comp[status_key]

        unwanted_keys = ["position", ANNOTATIONS, CON_ROLE]
        for key in unwanted_keys:
            if key in comp:
                del comp[key]

        return Component(**comp)

    def __format_component_lists(
        self, element: Dict[str, Any], element_info: Dict[str, Any]
    ) -> List[Component]:
        comp_list = []

        if TIME_DIM in element:
            element[DIM] = add_list(element[DIM])
            element[DIM].append(element[TIME_DIM])
            del element[TIME_DIM]

        role_name = list(set(element.keys()).intersection(COMP_TYPES))[0]
        role = ROLE_MAPPING[role_name]
        element[role_name] = add_list(element[role_name])

        for comp in element[role_name]:
            formatted_comp = self.__format_component(
                comp,
                role,
                element_info,
            )
            comp_list.append(formatted_comp)

        return comp_list

    def __format_components(self, element: Dict[str, Any]) -> Dict[str, Any]:
        if DSD_COMPS in element:
            element[COMPS] = []
            comps = element[DSD_COMPS]

            for comp_list in [DIM_LIST, ME_LIST, ATT_LIST]:
                if comp_list in comps:
                    fmt_comps = self.__format_component_lists(
                        comps[comp_list], element
                    )
                    element[COMPS].extend(fmt_comps)

            element[COMPS] = Components(element[COMPS])
            del element[DSD_COMPS]

        return element

    def __format_prov_agreement(
        self, element: Dict[str, Any]
    ) -> Dict[str, Any]:
        dfw = None
        if STR_USAGE in element:
            ref_dfw: Union[Reference, ItemReference]
            if REF in element[STR_USAGE]:
                str_usage = element[STR_USAGE][REF]
                ref_dfw = Reference(
                    sdmx_type=str_usage[CLASS],
                    agency=str_usage[AGENCY_ID],
                    id=str_usage[ID],
                    version=str_usage[VERSION],
                )
            else:
                ref_dfw = parse_urn(element[STR_USAGE][URN])
            dfw = (
                f"{ref_dfw.sdmx_type}={ref_dfw.agency}:"
                f"{ref_dfw.id}({ref_dfw.version})"
            )
            del element[STR_USAGE]

        if DFW in element:
            ref_dfw = parse_urn(element[DFW])
            dfw = (
                f"{ref_dfw.sdmx_type}={ref_dfw.agency}:"
                f"{ref_dfw.id}({ref_dfw.version})"
            )
            del element[DFW]

        ref_data_prov: Union[Reference, ItemReference]
        if isinstance(element[DATA_PROV], dict) and REF in element[DATA_PROV]:
            data_prov = element[DATA_PROV][REF]
            ref_data_prov = ItemReference(
                sdmx_type=data_prov[CLASS],
                agency=data_prov[AGENCY_ID],
                id=data_prov[PAR_ID],
                version=data_prov[PAR_VER],
                item_id=data_prov[ID],
            )
        elif URN in element[DATA_PROV]:
            ref_data_prov = parse_urn(element[DATA_PROV][URN])
        else:
            ref_data_prov = parse_urn(element[DATA_PROV])
        del element[DATA_PROV]
        provider = (
            f"{ref_data_prov.sdmx_type}={ref_data_prov.agency}:"
            f"{ref_data_prov.id}({ref_data_prov.version})"
            f".{ref_data_prov.item_id}"  # type: ignore[union-attr]
        )

        element["dataflow"] = dfw
        element["provider"] = provider

        return element

    def __format_metadataflow(
        self, element: Dict[str, Any], reference_str: Optional[str]
    ) -> None:
        """Resolves the structure and targets of a Metadataflow.

        Mirrors the Dataflow handling: the ``<str:Structure>`` reference is
        resolved into the field ``structure`` (the resolved MetadataStructure
        object if available, otherwise its full URN), and the repeatable
        ``<str:Target>`` elements are collected into ``targets``.

        ``reference_str`` is the short URN (used as the lookup key, since
        ``self.metadatastructures`` is keyed by ``short_urn``). When the MSD
        is not present in the message the field falls back to the canonical
        full URN, matching the form stored by the SDMX-JSON reader.
        """
        if STRUCTURE in element:
            del element[STRUCTURE]
        resolved: Optional[Union[MetadataStructure, str]] = None
        if reference_str is not None:
            # The structure is always an MSD: the package is fixed to
            # ``metadatastructure`` and ``reference_str`` already carries the
            # ``MetadataStructure=...`` short URN.
            full_urn = (
                f"urn:sdmx:org.sdmx.infomodel."
                f"metadatastructure.{reference_str}"
            )
            resolved = self.metadatastructures.get(reference_str, full_urn)
        element[STRUCTURE.lower()] = resolved
        targets = (
            [_extract_text(t) for t in add_list(element[TARGET])]
            if TARGET in element
            else []
        )
        if TARGET in element:
            del element[TARGET]
        element["targets"] = tuple(targets)

    def __format_metadata_prov_agreement(
        self, element: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Formats a MetadataProvisionAgreement into model keys.

        Mirrors ``__format_prov_agreement`` but the children are a
        ``<str:Metadataflow>`` and a ``<str:MetadataProvider>`` (an
        organisation item, hence an item-style reference). The MPA construct
        only exists in SDMX-ML 3.x, where references are URN text. Both
        references are stored as canonical full URNs, matching the form
        stored by the SDMX-JSON reader.
        """
        # The MPA only exists in SDMX-ML 3.x, where both children are full
        # URN text, so the values are stored as-is (the metadataflow is in
        # the ``metadatastructure`` package, the provider in ``base``).
        element[METADATAFLOW.lower()] = element.pop(METADATAFLOW)
        element["metadata_provider"] = element.pop(METADATA_PROVIDER)
        return element

    def __format_metadata_attribute(
        self, att_elem: Dict[str, Any]
    ) -> MetadataComponent:
        """Recursively formats a MetadataAttribute into a MetadataComponent.

        Reuses the DSD ConceptIdentity / LocalRepresentation grammar via the
        shared ``__format_con_id`` / ``__format_local_rep`` /
        ``__format_representation`` helpers. ``array_def`` is derived from
        ``minOccurs`` / ``maxOccurs`` and ``local_enum_ref`` from the
        ``Enumeration`` URN, mirroring ``JsonMetadataAttribute.to_model``.
        """
        component: Dict[str, Any] = {}
        component[ID] = att_elem[ID]
        component["is_presentational"] = (
            att_elem.get(IS_PRESENTATIONAL, "false") == "true"
        )

        # SDMX-ML 3.x always references the concept identity by URN text.
        concept_id = self.__format_con_id(att_elem[CON_ID])
        component[CON_LOW] = concept_id.pop(CON)

        if LOCAL_REP in att_elem:
            self.__format_local_rep(att_elem)
            for key in (
                LOCAL_CODES_LOW,
                LOCAL_DTYPE,
                LOCAL_FACETS_LOW,
                LOCAL_ENUM_REF,
            ):
                if key in att_elem:
                    component[key] = att_elem[key]

        array_def = self.__array_def(att_elem)
        if array_def is not None:
            component["array_def"] = array_def

        children = (
            [
                self.__format_metadata_attribute(child)
                for child in add_list(att_elem[METADATA_ATT])
            ]
            if METADATA_ATT in att_elem
            else []
        )
        if children:
            component[COMPS] = tuple(children)

        return MetadataComponent(**component)

    @staticmethod
    def __local_enum_ref(local_rep: Dict[str, Any]) -> Optional[str]:
        """Extracts the enumeration URN from a LocalRepresentation.

        SDMX-ML 3.x references the enumeration (codelist or valuelist) by
        URN text, while SDMX-ML 2.1 uses a ``<Ref>`` element; some
        services supply a ``URN`` field inside it. A full URN is returned
        in every case, matching what the SDMX-JSON 2.0 reader stores.
        """
        if ENUM not in local_rep:
            return None
        enum = local_rep[ENUM]
        if isinstance(enum, str):
            return enum
        ref = enum.get(REF, enum)
        if URN in ref:
            return str(ref[URN])
        # Codelists and valuelists both live in the codelist package.
        return (
            "urn:sdmx:org.sdmx.infomodel.codelist."
            f"{ref[CLASS]}={ref[AGENCY_ID]}:{ref[ID]}({ref[VERSION]})"
        )

    @staticmethod
    def __array_def(att_elem: Dict[str, Any]) -> Optional[ArrayBoundaries]:
        """Builds ArrayBoundaries from minOccurs / maxOccurs.

        The element is an MSD MetadataAttribute, or the LocalRepresentation
        of a DSD attribute or measure (SDMX-ML 3.x).

        Mirrors ``JsonMetadataAttribute.to_model``: an array definition is
        only created when the attribute is genuinely multi-valued
        (``maxOccurs`` is ``unbounded`` or greater than 1). Only array
        cardinality (``maxOccurs > 1``) is carried by the model via
        ``array_def``.

        Known limitation: the model's ``array_def`` / ``ArrayBoundaries``
        only represents real arrays, so single-occurrence ``minOccurs``
        (i.e. ``0`` vs ``1``, with ``maxOccurs <= 1``) is not represented in
        the model and is therefore not preserved across a read -> write
        cycle: an optional attribute (``minOccurs="0"``) is read as ``None``
        here and the writer omits ``minOccurs``, defaulting it back to ``1``.
        This is consistent with the JSON reader, which has the same
        model-level limitation. See ``test_msd_minoccurs_zero_not_preserved
        _known_limitation`` for the pinned behavior.
        """
        min_occurs = int(att_elem.get(MIN_OCCURS, 1))
        max_raw = att_elem.get(MAX_OCCURS, 1)
        if max_raw == "unbounded":
            return ArrayBoundaries(min_occurs)
        max_occurs = int(max_raw)
        if max_occurs > 1:
            return ArrayBoundaries(min_occurs, max_occurs)
        return None

    def __format_metadatastructure(
        self, json_msds: Dict[str, Any]
    ) -> Dict[str, MetadataStructure]:
        """Formats the metadata structure definitions into the model.

        Walks ``MetadataStructureComponents / MetadataAttributeList /
        MetadataAttribute`` building a recursive tree of MetadataComponent.
        """
        elements: Dict[str, MetadataStructure] = {}
        for element in add_list(json_msds[MSD]):
            element = self.__format_annotations(element)
            element = self.__format_name_description(element)
            element = self.__format_urls(element)
            element = self.__format_agency(element)
            element = self.__format_validity(element)
            if IS_EXTERNAL_REF in element:
                element[IS_EXTERNAL_REF_LOW] = (
                    element.pop(IS_EXTERNAL_REF) == "true"
                )
            components: List[MetadataComponent] = []
            if MSD_COMPS in element:
                # The XSD guarantees a MetadataAttributeList with at least
                # one MetadataAttribute when components are present.
                att_list = element[MSD_COMPS][METADATA_ATT_LIST]
                components = [
                    self.__format_metadata_attribute(att)
                    for att in add_list(att_list[METADATA_ATT])
                ]
            version = element.get(VERSION, "1.0")
            msd = MetadataStructure(
                id=element[ID],
                name=element.get(NAME.lower()),
                description=element.get(DESC.lower()),
                agency=element[AGENCY.lower()],
                version=version,
                valid_from=element.get(VALID_FROM_LOW),
                valid_to=element.get(VALID_TO_LOW),
                annotations=tuple(element.get(ANNOTATIONS.lower(), ())),
                is_external_reference=element.get(IS_EXTERNAL_REF_LOW, False),
                is_final=is_final(version),
                components=tuple(components),
            )
            elements[msd.short_urn] = msd
        return elements

    def __parse_data_provider(
        self, attachment: Dict[str, Any]
    ) -> Optional[str]:
        if DATA_PROV not in attachment:
            return None
        dp_elem = attachment[DATA_PROV]
        if isinstance(dp_elem, str):
            # SDMX 3.0 format (direct URN)
            return dp_elem
        # SDMX 2.1 format (Ref element)
        ref = dp_elem[REF]
        ref_data_prov = ItemReference(
            sdmx_type=ref[CLASS],
            agency=ref[AGENCY_ID],
            id=ref[PAR_ID],
            version=ref[PAR_VER],
            item_id=ref[ID],
        )
        return (
            f"{ref_data_prov.sdmx_type}={ref_data_prov.agency}:"
            f"{ref_data_prov.id}({ref_data_prov.version})"
            f".{ref_data_prov.item_id}"
        )

    def __parse_references(
        self, attachment: Dict[str, Any], key: str, sdmx_type: str
    ) -> List[str]:
        """Extracts and converts references to URNs."""
        if key not in attachment:
            return []
        ref_list = add_list(attachment[key])

        urns = []
        for ref_elem in ref_list:
            if isinstance(ref_elem, str):
                # SDMX 3.0 format (direct URN)
                urns.append(ref_elem)
            else:
                # SDMX 2.1 format
                ref = ref_elem[REF]
                urn = (
                    f"urn:sdmx:org.sdmx.infomodel.{sdmx_type}="
                    f"{ref[AGENCY_ID]}:{ref[ID]}({ref[VERSION]})"
                )
                urns.append(urn)
        return urns

    def __format_constraint_attachment(
        self, attachment: Dict[str, Any]
    ) -> ConstraintAttachment:
        data_provider = self.__parse_data_provider(attachment)
        dataflows = self.__parse_references(
            attachment, DFW, "datastructure.Dataflow"
        )
        data_structures = self.__parse_references(
            attachment, DSD, "datastructure.DataStructure"
        )
        provision_agreements = self.__parse_references(
            attachment, PROV_AGREEMENT, "registry.ProvisionAgreement"
        )

        return ConstraintAttachment(
            data_provider=data_provider,
            data_structures=(
                tuple(data_structures) if data_structures else None
            ),
            dataflows=tuple(dataflows) if dataflows else None,
            provision_agreements=(
                tuple(provision_agreements) if provision_agreements else None
            ),
        )

    def __format_cube_region(self, region_elem: Dict[str, Any]) -> CubeRegion:
        if region_elem is None:
            return CubeRegion(key_values=(), is_included=True)
        is_included = True
        if INCLUDE in region_elem:
            is_included = region_elem[INCLUDE].lower() == "true"

        key_values: List[CubeKeyValue] = []
        if KEY_VALUE in region_elem:
            key_values.extend(
                self.__format_cube_key_value(kv)
                for kv in add_list(region_elem[KEY_VALUE])
            )

        return CubeRegion(
            key_values=tuple(key_values), is_included=is_included
        )

    def __format_cube_key_value(self, kv: Dict[str, Any]) -> CubeKeyValue:
        values = []
        time_range = None
        if VALUE in kv:
            for v in add_list(kv[VALUE]):
                value_text = v if isinstance(v, str) else v.get("#text", v)
                values.append(CubeValue(value=value_text))
        if TIME_RANGE in kv:
            time_range = self.__format_time_range(kv[TIME_RANGE])

        valid_from = kv.get(VALID_FROM)
        valid_to = kv.get(VALID_TO)
        return CubeKeyValue(
            id=kv[ID],
            values=tuple(values),
            time_range=time_range,
            valid_from=_parse_datetime(valid_from) if valid_from else None,
            valid_to=_parse_datetime(valid_to) if valid_to else None,
        )

    def __format_time_range(self, tr: Dict[str, Any]) -> CubeTimeRange:
        def boundary(
            elem: Any,
        ) -> Optional[TimePeriodBoundary]:
            if elem is None:
                return None
            if isinstance(elem, str):
                return TimePeriodBoundary(period=elem)
            incl = elem.get(IS_INCLUSIVE, "true").lower() == "true"
            return TimePeriodBoundary(
                period=elem.get("#text"), is_inclusive=incl
            )

        return CubeTimeRange(
            before_period=boundary(tr.get(BEFORE_PERIOD)),
            after_period=boundary(tr.get(AFTER_PERIOD)),
            start_period=boundary(tr.get(START_PERIOD)),
            end_period=boundary(tr.get(END_PERIOD)),
        )

    def __format_key_set(self, keyset_elem: Dict[str, Any]) -> KeySet:
        is_included = keyset_elem[INCLUDED].lower() == "true"

        keys = []
        key_list = add_list(keyset_elem[KEY])
        for k in key_list:
            if k is None:
                keys.append(DataKey(keys_values=()))
                continue
            keys_values = []
            if KEY_VALUE in k:
                kv_list = add_list(k[KEY_VALUE])
                for kv in kv_list:
                    v = kv[VALUE]
                    value_text = v if isinstance(v, str) else v.get("#text", v)

                    keys_values.append(
                        DataKeyValue(id=kv[ID], value=value_text)
                    )

            keys.append(DataKey(keys_values=tuple(keys_values)))

        return KeySet(keys=tuple(keys), is_included=is_included)

    def __format_constraint(self, element: Dict[str, Any]) -> Dict[str, Any]:
        # Allowed/Actual marker: SDMX 3.0 uses 'role' (required); SDMX
        # 2.1 uses 'type' (optional, default "Actual" per the schema).
        # SDMX 3.1 has no marker: a DataConstraint is always the
        # allowed values, availability is a separate element.
        marker = element.pop("role", None)
        if TYPE in element:
            marker = element.pop(TYPE)
        if marker is None:
            marker = "Allowed" if self.is_sdmx_30 else "Actual"
        element["is_availability"] = marker == "Actual"

        # ConstraintAttachment
        constraint_attachment = None
        if CONS_ATT in element:
            constraint_attachment = self.__format_constraint_attachment(
                element[CONS_ATT]
            )
            del element[CONS_ATT]

        # CubeRegions
        cube_regions: List[CubeRegion] = []
        if CUBE_REGION in element:
            region_list = add_list(element[CUBE_REGION])
            cube_regions.extend(
                self.__format_cube_region(region) for region in region_list
            )
            del element[CUBE_REGION]

        # KeySets
        key_sets: List[KeySet] = []
        if DATA_KEY_SET in element:
            keyset_list = add_list(element[DATA_KEY_SET])
            key_sets.extend(
                self.__format_key_set(keyset) for keyset in keyset_list
            )
            del element[DATA_KEY_SET]

        element["constraint_attachment"] = constraint_attachment
        element["cube_regions"] = tuple(cube_regions)
        element["key_sets"] = tuple(key_sets)

        return element

    @staticmethod
    def __lift_metric_annotations(
        annotations: Sequence[Annotation],
    ) -> Tuple[Optional[int], Optional[int], Sequence[Annotation]]:
        """Splits FMR-style ``sdmx_metrics`` annotations from the rest.

        Mirrors ``__parse_annotation_metrics`` in the SDMX-JSON
        dataflow reader: an annotation with ``type="sdmx_metrics"``,
        ``id`` in ``{"series_count", "obs_count"}`` and the count as a
        string in ``title`` is lifted into the matching return value
        instead of being kept as a plain annotation (it is dropped
        from the returned sequence so it is not written back out as a
        duplicate).

        A ``title`` that is not a plain non-negative integer is left
        as a regular annotation instead of being lifted.
        """
        series_count: Optional[int] = None
        obs_count: Optional[int] = None
        kept = []
        for a in annotations:
            if (
                a.type == "sdmx_metrics"
                and a.id in ("series_count", "obs_count")
                and a.title is not None
                and a.title.isdecimal()
            ):
                if a.id == "series_count":
                    series_count = int(a.title)
                else:
                    obs_count = int(a.title)
            else:
                kept.append(a)
        return series_count, obs_count, tuple(kept)

    def __build_constraint(
        self, structure: Dict[str, Any]
    ) -> Union[DataConstraint, AvailabilityConstraint]:
        """Builds a data or availability constraint from a parsed element.

        Legacy "Actual" constraints (SDMX-ML 2.1/3.0) are mapped to the
        SDMX 3.1 AvailabilityConstraint: their maintainable identity is
        dropped and they must fit the 3.1 shape (exactly one cube
        region, no key sets, one attached artefact). The FMR-style
        ``sdmx_metrics`` annotations carrying the series/observation
        counts (see ``__lift_metric_annotations``) are lifted into
        ``series_count``/``obs_count`` rather than kept as annotations.

        Raises:
            Invalid: If an Actual constraint cannot be represented as
                an SDMX 3.1 availability constraint.
        """
        if not structure.pop("is_availability"):
            return DataConstraint(**structure)
        if structure.get("key_sets"):
            raise Invalid(
                "Invalid availability constraint",
                "An Actual constraint with key sets cannot be "
                "represented as an SDMX 3.1 availability constraint.",
            )
        cube_regions = structure.get("cube_regions") or []
        if len(cube_regions) != 1:
            raise Invalid(
                "Invalid availability constraint",
                "An Actual constraint must have exactly one cube region "
                "to be represented as an SDMX 3.1 availability "
                "constraint.",
            )
        if structure.get("constraint_attachment") is None:
            raise Invalid(
                "Invalid availability constraint",
                "An Actual constraint must be attached to exactly one "
                "data structure, dataflow or provision agreement.",
            )
        series_count, obs_count, annotations = self.__lift_metric_annotations(
            structure.get("annotations", ())
        )
        return AvailabilityConstraint(
            annotations=annotations,
            constraint_attachment=structure["constraint_attachment"],
            cube_region=cube_regions[0],
            series_count=series_count,
            obs_count=obs_count,
        )

    def __format_availability_constraints(
        self, json_element: Dict[str, Any]
    ) -> Dict[str, AvailabilityConstraint]:
        """Formats an SDMX-ML 3.1 AvailabilityConstraints container.

        Raises:
            Invalid: If an availability constraint has no constraint
                attachment or cube region, or if two availability
                constraints are attached to the same artefact (they
                would share a short URN, so one would silently
                overwrite the other).
        """
        constraints: Dict[str, AvailabilityConstraint] = {}
        for element in add_list(json_element[AVAILABILITY_CONS]):
            if CONS_ATT not in element or CUBE_REGION not in element:
                raise Invalid(
                    "Invalid availability constraint",
                    "An availability constraint requires a constraint "
                    "attachment and a cube region.",
                )
            element = self.__format_annotations(element)
            attachment = self.__format_constraint_attachment(element[CONS_ATT])
            cube_region = self.__format_cube_region(element[CUBE_REGION])
            series_count = element.get("seriesCount")
            obs_count = element.get("obsCount")
            constraint = AvailabilityConstraint(
                annotations=tuple(element.get("annotations", ())),
                constraint_attachment=attachment,
                cube_region=cube_region,
                series_count=(
                    int(series_count) if series_count is not None else None
                ),
                obs_count=int(obs_count) if obs_count is not None else None,
            )
            if constraint.short_urn in constraints:
                raise Invalid(
                    "Invalid availability constraint",
                    "Two availability constraints for the same "
                    f"artefact: {constraint.reference}.",
                )
            constraints[constraint.short_urn] = constraint
        return constraints

    def __format_vtl(self, json_vtl: Dict[str, Any]) -> Dict[str, Any]:
        # VTL Scheme Handling
        _format_lower_key("vtlVersion", json_vtl)
        # Transformation Scheme Handling
        if "isPersistent" in json_vtl:
            json_vtl["is_persistent"] = (
                json_vtl.pop("isPersistent").lower() == "true"
            )
        _format_lower_key("Expression", json_vtl)
        _format_lower_key("Result", json_vtl)

        # Ruleset Handling
        _format_lower_key("rulesetScope", json_vtl)
        _format_lower_key("rulesetType", json_vtl)
        _format_lower_key("RulesetDefinition", json_vtl)
        # User Defined Operator Handling
        _format_lower_key("OperatorDefinition", json_vtl)
        # Dataflow Mapping
        # (an element with no attributes nor children is parsed as None)
        if "ToVtlMapping" in json_vtl:
            to_vtl = json_vtl.pop("ToVtlMapping") or {}
            if "ToVtlSubSpace" in to_vtl:
                to_vtl["to_vtl_sub_space"] = tuple(
                    add_list(to_vtl["ToVtlSubSpace"]["Key"])
                )
                del to_vtl["ToVtlSubSpace"]
            json_vtl["to_vtl_mapping_method"] = ToVtlMapping(**to_vtl)
        if "FromVtlMapping" in json_vtl:
            from_vtl = json_vtl.pop("FromVtlMapping") or {}
            if "FromVtlSuperSpace" in from_vtl:
                from_vtl["from_vtl_sub_space"] = tuple(
                    add_list(from_vtl["FromVtlSuperSpace"]["Key"])
                )
                del from_vtl["FromVtlSuperSpace"]
            json_vtl["from_vtl_mapping_method"] = FromVtlMapping(**from_vtl)
        # Codelist Mapping
        if CL in json_vtl:
            if isinstance(json_vtl[CL], str):
                cl_ref_aux = parse_urn(json_vtl[CL])
                ref = Reference(
                    sdmx_type=CL,
                    agency=cl_ref_aux.agency,
                    id=cl_ref_aux.id,
                    version=cl_ref_aux.version,
                )
            else:
                cl_ref = json_vtl[CL][REF]
                ref = Reference(
                    sdmx_type=CL,
                    agency=cl_ref[AGENCY_ID],
                    id=cl_ref[ID],
                    version=cl_ref[VERSION],
                )
            json_vtl[CL_LOW] = self.codelists.get(str(ref), ref)
            del json_vtl[CL]
            json_vtl["codelist_alias"] = json_vtl.pop("alias")
        # Concept mapping
        if CON in json_vtl:
            if isinstance(json_vtl[CON], str):
                con_ref_aux = parse_urn(json_vtl[CON])
                item_ref = ItemReference(
                    sdmx_type=CON,
                    agency=con_ref_aux.agency,
                    id=con_ref_aux.id,
                    version=con_ref_aux.version,
                    item_id=con_ref_aux.item_id,  # type: ignore[union-attr]
                )
            else:
                con_ref = json_vtl[CON][REF]
                item_ref = ItemReference(
                    sdmx_type=CON,
                    agency=con_ref[AGENCY_ID],
                    id=con_ref[PAR_ID],
                    version=con_ref[PAR_VER],
                    item_id=con_ref[ID],
                )
            json_vtl[CON_LOW] = self.concepts.get(str(item_ref), item_ref)
            del json_vtl[CON]
            json_vtl["concept_alias"] = json_vtl.pop("alias")
        # Custom type
        _format_lower_key("VtlScalarType", json_vtl)
        _format_lower_key("DataType", json_vtl)
        _format_lower_key("NullValue", json_vtl)
        _format_lower_key("OutputFormat", json_vtl)
        _format_lower_key("VtlLiteralFormat", json_vtl)

        # Name Personalisation
        _format_lower_key("PersonalisedName", json_vtl)
        _format_lower_key("vtlArtefact", json_vtl)
        _format_lower_key("VtlDefaultName", json_vtl)

        return json_vtl

    def __resolve_reference(self, urn: str) -> Any:
        """Returns the artefact with a URN, if read, or else a reference."""
        ref = parse_urn(urn)
        read: Dict[str, Dict[str, Any]] = {
            CL: self.codelists,
            DFW: self.dataflows,
            DSD: self.datastructures,
            PROV_AGREEMENT: self.provision_agreements,
            TRANS_SCHEME: self.transformations,
        }
        return read.get(ref.sdmx_type, {}).get(str(ref), ref)

    def __format_vtl_mapping(
        self, element: Dict[str, Any], mapping: str
    ) -> VtlMapping:
        """Formats a VtlDatasetMapping or VtlCodelistMapping (SDMX-ML 3.2)."""
        element = self.__format_annotations(element)
        element = self.__format_name_description(element)
        element.pop(LINK, None)
        element["vtl_alias"] = element.pop("vtlAlias")
        if mapping == VTL_CL_MAPP:
            element[CL_LOW] = self.__resolve_reference(element.pop(CL))
            return VtlCodelistMapping(**element)
        element["is_input"] = element.pop("isInput").lower() == "true"
        urn = next(
            element.pop(artefact)
            for artefact in (DSD, DFW, PROV_AGREEMENT)
            if artefact in element
        )
        element["sdmx_artefact"] = self.__resolve_reference(urn)
        return VtlDatasetMapping(**element)

    def __format_vtl_mappings(
        self, scheme: Dict[str, Any]
    ) -> List[VtlMapping]:
        """Formats the SDMX-ML 3.2 mappings of a VTL mapping scheme.

        The deprecated VtlMapping elements are formatted as any other item,
        and come after these ones in the scheme.
        """
        return [
            self.__format_vtl_mapping(element, mapping)
            for mapping in (VTL_DS_MAPP, VTL_CL_MAPP)
            for element in add_list(scheme.pop(mapping, []))
        ]

    @staticmethod
    def __format_query_parameters(
        extraction: Dict[str, Any],
    ) -> Tuple[QueryParameter, ...]:
        """Formats the query parameters of a data extraction."""
        return tuple(
            QueryParameter(
                name=parameter["name"],
                value=parameter.get("value"),
                is_fixed=parameter["isFixed"].lower() == "true",
            )
            for parameter in add_list(extraction.get("QueryParameter", []))
        )

    def __format_vtl_execution(
        self, element: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Formats the references and data extractions of a VtlExecution."""
        # A stub has neither a transformation scheme nor data extractions
        if TRANS_SCHEME in element:
            element["transformation_scheme"] = self.__resolve_reference(
                element.pop(TRANS_SCHEME)
            )
        extractions: List[Union[QueryExtraction, UrlExtraction]] = []
        for query in add_list(element.pop(QUERY_EXTRACTION, [])):
            context = query.get("Context")
            extractions.append(
                QueryExtraction(
                    dataset_mapping=parse_item_urn(query["DatasetMapping"]),
                    entry_point=query["EntryPoint"],
                    sdmx_api_version=query.get("sdmxApiVersion"),
                    context=(
                        self.__resolve_reference(context) if context else None
                    ),
                    parameters=self.__format_query_parameters(query),
                )
            )
        extractions.extend(
            UrlExtraction(
                dataset_mapping=parse_item_urn(url["DatasetMapping"]),
                url_template=url["UrlTemplate"],
                parameters=self.__format_query_parameters(url),
            )
            for url in add_list(element.pop(URL_EXTRACTION, []))
        )
        element["extractions"] = tuple(extractions)
        return element

    def __format_item(
        self, item_json_info: Dict[str, Any], item_name_class: str
    ) -> Item:
        item_json_info = self.__format_annotations(item_json_info)
        item_json_info = self.__format_name_description(item_json_info)
        if CONTACT in item_json_info and item_name_class in ORG_ITEM_CLASSES:
            item_json_info[CONTACT] = add_list(item_json_info[CONTACT])
            contacts = [
                self.__format_contact(e) for e in item_json_info[CONTACT]
            ]
            item_json_info[CONTACT.lower() + "s"] = tuple(contacts)
            del item_json_info[CONTACT]

        if CORE_REP in item_json_info and item_name_class == CON:
            self.__format_representation(
                item_json_info[CORE_REP], item_json_info
            )
            del item_json_info[CORE_REP]

        if "Parent" in item_json_info:
            del item_json_info["Parent"]
        if DFW in item_json_info:
            self.__format_dataflow(item_json_info[DFW], item_json_info)

        item_json_info = self.__format_vtl(item_json_info)

        if CL_LOW in item_json_info and item_name_class == VTLMAPPING:
            item_name_class = VTL_CL_MAPP
        elif CON_LOW in item_json_info and item_name_class == VTLMAPPING:
            item_name_class = VTL_CON_MAPP

        return ITEMS_CLASSES[item_name_class](**item_json_info)

    @staticmethod
    def __format_groups(element: Dict[str, Any]) -> Dict[str, Any]:
        if DSD_COMPS in element:
            dsd_comps = element[DSD_COMPS]
            if GROUP in dsd_comps:
                groups = (
                    dsd_comps[GROUP]
                    if isinstance(dsd_comps[GROUP], list)
                    else [dsd_comps[GROUP]]
                )
                for group in groups:
                    group_dimensions = group.pop(GROUP_DIM, [])
                    if isinstance(group_dimensions, dict):
                        group_dimensions = [group_dimensions]

                    group["dimensions"] = tuple(
                        [
                            (
                                d[DIM_REF]
                                if isinstance(d[DIM_REF], str)
                                else d[DIM_REF][REF][ID]
                            )
                            for d in group_dimensions
                        ]
                    )

                element[GROUPS_LOW] = tuple([Group(**g) for g in groups])
                del element[DSD_COMPS][GROUP]
        return element

    def __build_component_map(
        self, child_dict: Dict[str, Any]
    ) -> Union[ComponentMap, MultiComponentMap, ImplicitComponentMap]:
        if "values" not in child_dict:
            return ImplicitComponentMap(
                source=child_dict["source"],
                target=child_dict["target"],
            )

        src_list = add_list(child_dict.get("source"))
        tgt_list = add_list(child_dict.get("target"))

        if len(src_list) != 1 or len(tgt_list) != 1:
            return MultiComponentMap(
                source=tuple(src_list),
                target=tuple(tgt_list),
                values=child_dict["values"],
            )

        return ComponentMap(
            source=src_list[0],
            target=tgt_list[0],
            values=child_dict["values"],
        )

    def __build_representation_map(
        self, structure: Dict[str, Any]
    ) -> Union[RepresentationMap, MultiRepresentationMap]:
        src_list = add_list(structure.get("source"))
        tgt_list = add_list(structure.get("target"))

        if len(src_list) != 1 or len(tgt_list) != 1:
            structure["source"] = tuple(src_list)
            structure["target"] = tuple(tgt_list)
            return MultiRepresentationMap(**structure)

        structure["source"] = src_list[0]
        structure["target"] = tgt_list[0]
        return RepresentationMap(**structure)

    def __build_representation_mapping(
        self, child_dict: Dict[str, Any]
    ) -> Union[ValueMap, MultiValueMap]:
        src = child_dict.get("source")
        tgt = child_dict.get("target")

        src_list = add_list(src) if src is not None else []
        tgt_list = add_list(tgt) if tgt is not None else []

        if len(src_list) != 1 or len(tgt_list) != 1:
            return MultiValueMap(
                source=tuple(src_list),
                target=tuple(tgt_list),
                valid_from=child_dict.get("valid_from"),
                valid_to=child_dict.get("valid_to"),
            )

        return ValueMap(
            source=src_list[0],
            target=tgt_list[0],
            valid_from=child_dict.get("valid_from"),
            valid_to=child_dict.get("valid_to"),
        )

    def __format_maps(self, element: Dict[str, Any]) -> Dict[str, Any]:
        if "sourcePattern" in element:
            element["pattern_type"] = (
                # DatePatternMap.pattern_type defaults value is fixed
                "variable" if "FrequencyDimension" in element else "fixed"
            )

        renames = {
            "Source": "source",
            "Target": "target",
            "Value": "value",
            "SourceCodelist": "source",
            "SourceDataType": "source",
            "TargetCodelist": "target",
            "TargetDataType": "target",
            "SourceValue": "source",
            "TargetValue": "target",
            "RepresentationMap": "values",
            "sourcePattern": "pattern",
            "resolvePeriod": "resolve_period",
            "TargetFrequencyID": "frequency",
            "FrequencyDimension": "frequency",
            "validFrom": "valid_from",
            "validTo": "valid_to",
        }
        converters: Dict[str, Callable[[Any], Any]] = {
            "SourceDataType": DataType,
            "TargetDataType": DataType,
            "validFrom": _parse_datetime,
            "validTo": _parse_datetime,
        }

        for xml_key, py_key in renames.items():
            if xml_key in element:
                value = element.pop(xml_key)
                element[py_key] = _convert(
                    converters.get(xml_key, _identity), value
                )

        child_class_mapping: Dict[str, Type[Any]] = {
            "ComponentMap": ComponentMap,
            "FixedValueMap": FixedValueMap,
            "DatePatternMap": DatePatternMap,
            "RepresentationMapping": ValueMap,
        }

        MapChild = Union[
            ComponentMap,
            MultiComponentMap,
            ImplicitComponentMap,
            FixedValueMap,
            DatePatternMap,
            ValueMap,
            MultiValueMap,
        ]
        consolidated_children: List[MapChild] = []

        for xml_tag, target_class in child_class_mapping.items():
            if xml_tag not in element:
                continue

            for child_dict in add_list(element.pop(xml_tag)):
                self.__format_maps(child_dict)

                if xml_tag == "ComponentMap":
                    consolidated_children.append(
                        self.__build_component_map(child_dict)
                    )
                elif xml_tag == "RepresentationMapping":
                    consolidated_children.append(
                        self.__build_representation_mapping(child_dict)
                    )
                else:
                    consolidated_children.append(target_class(**child_dict))

        if consolidated_children:
            element["maps"] = tuple(consolidated_children)

        return element

    @staticmethod
    def __prefix_agency_ids(agencies: List[Item], owner: str) -> List[Item]:
        """Reconstructs owner-prefixed sub-agency ids (mirrors SDMX-JSON).

        SDMX-ML stores the local sub-agency id, whereas pysdmx (like the
        SDMX-JSON ``__add_owner``) keeps it as ``owner.local`` unless the
        scheme owner is ``SDMX``. Rebuilding the prefixed id lets an agency
        scheme read from SDMX-ML match the same scheme read from SDMX-JSON.
        Top-level ("SDMX"-owned) agencies keep their local id.

        Args:
            agencies: The agency items parsed from SDMX-ML.
            owner: The agency id of the enclosing AgencyScheme.

        Returns:
            The agency items with owner-prefixed ids where applicable.
        """
        if owner == "SDMX":
            return agencies
        return [replace(a, id=f"{owner}.{a.id}") for a in agencies]

    def __format_scheme(
        self, json_elem: Dict[str, Any], scheme: str, item: str
    ) -> Dict[str, ItemScheme]:
        elements: Dict[str, ItemScheme] = {}

        json_elem[scheme] = add_list(json_elem[scheme])
        for element in json_elem[scheme]:
            element["items"] = []

            element = self.__format_annotations(element)
            element = self.__format_name_description(element)
            element = self.__format_urls(element)
            if IS_EXTERNAL_REF in element:
                element[IS_EXTERNAL_REF_LOW] = (
                    element.pop(IS_EXTERNAL_REF) == "true"
                )
            if IS_FINAL in element:
                element[IS_FINAL_LOW] = element.pop(IS_FINAL) == "true"
            elif self.is_sdmx_30 and VERSION in element:
                element[IS_FINAL_LOW] = is_final(element[VERSION])
            if IS_PARTIAL in element:
                element[IS_PARTIAL_LOW] = element.pop(IS_PARTIAL) == "true"
            items = []
            if item in element:
                element[item] = add_list(element[item])
                items.extend(
                    [
                        self.__format_item(item_elem, item)
                        for item_elem in element[item]
                    ]
                )
                del element[item]
            if scheme == AGENCY_SCHEME:
                items = self.__prefix_agency_ids(items, element[AGENCY_ID])
            items = [*self.__format_vtl_mappings(element), *items]
            element["items"] = tuple(items)
            element = self.__format_agency(element)
            element = self.__format_validity(element)
            element = self.__format_vtl(element)
            element = self.__format_vtl_references(element)
            if "xmlns" in element:
                del element["xmlns"]
            # Dynamic creation with specific class
            if scheme == VALUE_LIST:
                element["sdmx_type"] = VALUE_LIST_LOW
            result: ItemScheme = STRUCTURES_MAPPING[scheme](**element)
            elements[result.short_urn] = result

        return elements

    def __format_category(self, element: Dict[str, Any]) -> Category:
        """Recursively formats a Category element into the model.

        The dataflows and other references attached to the category are
        left empty here; they are filled in by the categorisation
        enrichment post-pass in ``format_structures``.
        """
        element = self.__format_annotations(element)
        element = self.__format_name_description(element)
        children = (
            [
                self.__format_category(child)
                for child in add_list(element[CATEGORY])
            ]
            if CATEGORY in element
            else []
        )
        return Category(
            id=element[ID],
            name=element.get(NAME.lower()),
            description=element.get(DESC.lower()),
            categories=tuple(children),
            annotations=tuple(element.get(ANNOTATIONS.lower(), ())),
        )

    def __format_category_scheme(
        self, json_elem: Dict[str, Any]
    ) -> Dict[str, CategoryScheme]:
        """Formats CategorySchemes into the model."""
        elements: Dict[str, CategoryScheme] = {}
        for element in add_list(json_elem[CATEGORY_SCHEME]):
            element = self.__format_annotations(element)
            element = self.__format_name_description(element)
            element = self.__format_urls(element)
            if IS_EXTERNAL_REF in element:
                element[IS_EXTERNAL_REF_LOW] = (
                    element.pop(IS_EXTERNAL_REF) == "true"
                )
            if IS_FINAL in element:
                element[IS_FINAL_LOW] = element.pop(IS_FINAL) == "true"
            elif self.is_sdmx_30 and VERSION in element:
                element[IS_FINAL_LOW] = is_final(element[VERSION])
            if IS_PARTIAL in element:
                element[IS_PARTIAL_LOW] = element.pop(IS_PARTIAL) == "true"
            items = (
                tuple(
                    [
                        self.__format_category(cat)
                        for cat in add_list(element[CATEGORY])
                    ]
                )
                if CATEGORY in element
                else ()
            )
            element.pop(CATEGORY, None)
            element["items"] = items
            element = self.__format_agency(element)
            element = self.__format_validity(element)
            if "xmlns" in element:
                del element["xmlns"]
            result = CategoryScheme(**element)
            elements[result.short_urn] = result
        return elements

    @staticmethod
    def __categorisation_ref(ref_elem: Any, maintainable: bool) -> str:
        """Resolves a categorisation Source/Target reference.

        Handles the 3.0/3.1 direct-URN string, the ``<URN>`` element
        form and the 2.1 ``<Ref>`` form. The output is the full URN
        string stored in ``Categorisation.source``/``.target``, matching
        the canonical form produced by the SDMX-JSON reader so that
        categorisations round-trip across formats.

        Args:
            ref_elem: The Source or Target element.
            maintainable: Whether the reference is to a maintainable
                artefact (Source) or to an item (Target).

        Returns:
            The full URN string representation of the reference.
        """
        if isinstance(ref_elem, dict) and REF in ref_elem:
            data = ref_elem[REF]
            # The package and class are attributes on the Ref itself, so
            # the full URN is built directly from the reference's data.
            base = (
                "urn:sdmx:org.sdmx.infomodel."
                f"{data[PACKAGE]}.{data[CLASS]}={data[AGENCY_ID]}:"
            )
            if maintainable:
                return f"{base}{data[ID]}({data.get(VERSION, '1.0')})"
            return (
                f"{base}{data[PAR_ID]}({data.get(PAR_VER, '1.0')}).{data[ID]}"
            )
        # The <URN> element and 3.0/3.1 plain-string forms already carry
        # the full URN, so it is returned as-is.
        if isinstance(ref_elem, dict) and URN in ref_elem:
            return str(ref_elem[URN])
        return str(ref_elem)

    def __format_categorisation(
        self, json_elem: Dict[str, Any]
    ) -> Dict[str, Categorisation]:
        """Formats Categorisations into the model."""
        elements: Dict[str, Categorisation] = {}
        for element in add_list(json_elem[CATEGORISATION]):
            element = self.__format_annotations(element)
            element = self.__format_name_description(element)
            element = self.__format_urls(element)
            if IS_EXTERNAL_REF in element:
                element[IS_EXTERNAL_REF_LOW] = (
                    element.pop(IS_EXTERNAL_REF) == "true"
                )
            if IS_FINAL in element:
                element[IS_FINAL_LOW] = element.pop(IS_FINAL) == "true"
            elif self.is_sdmx_30 and VERSION in element:
                element[IS_FINAL_LOW] = is_final(element[VERSION])
            element["source"] = self.__categorisation_ref(
                element.pop(SOURCE), maintainable=True
            )
            element["target"] = self.__categorisation_ref(
                element.pop(TARGET), maintainable=False
            )
            element = self.__format_agency(element)
            element = self.__format_validity(element)
            if "xmlns" in element:
                del element["xmlns"]
            result = Categorisation(**element)
            elements[result.short_urn] = result
        return elements

    def __format_level(self, level_elem: Dict[str, Any]) -> LevelType:
        """Recursively formats a Level element into a LevelType."""
        level_elem = self.__format_annotations(level_elem)
        level_elem = self.__format_name_description(level_elem)
        child = (
            self.__format_level(level_elem[LEVEL])
            if LEVEL in level_elem
            else None
        )
        return LevelType(
            id=level_elem[ID],
            name=level_elem.get(NAME.lower()),
            description=level_elem.get(DESC.lower()),
            annotations=tuple(level_elem.get(ANNOTATIONS.lower(), ())),
            level=child,
        )

    @staticmethod
    def __urn_from_code_ref(ref: Dict[str, Any]) -> str:
        """Builds a code URN from an SDMX-ML 2.1 <Code> reference."""
        return (
            "urn:sdmx:org.sdmx.infomodel.codelist.Code="
            f"{ref[AGENCY_ID]}:{ref[PAR_ID]}({ref[PAR_VER]}).{ref[ID]}"
        )

    def __format_code_ref(
        self, hc_elem: Dict[str, Any], aliases: Dict[str, str]
    ) -> str:
        """Resolves the referenced code URN (text, <Ref> or alias forms)."""
        if CODE in hc_elem:
            code_val = hc_elem[CODE]
            if isinstance(code_val, dict):
                return self.__urn_from_code_ref(code_val[REF])
            return _extract_text(code_val)
        alias = _extract_text(hc_elem[CODELIST_ALIAS_REF])
        code_id = str(hc_elem[CODE_ID][REF][ID])
        return f"{aliases[alias]}.{code_id}"

    @staticmethod
    def __format_level_ref(level_val: Any) -> str:
        """Resolves a per-code level id (text or <Ref> forms)."""
        if isinstance(level_val, dict):
            return str(level_val[REF][ID])
        return _extract_text(level_val)

    def __format_hierarchical_code(
        self,
        hc_elem: Dict[str, Any],
        aliases: Optional[Dict[str, str]] = None,
    ) -> HierarchicalCode:
        """Formats a HierarchicalCode element into the model."""
        aliases = aliases or {}
        hc_elem = self.__format_annotations(hc_elem)
        children = (
            [
                self.__format_hierarchical_code(child, aliases)
                for child in add_list(hc_elem[HIERARCHICAL_CODE])
            ]
            if HIERARCHICAL_CODE in hc_elem
            else []
        )
        rel_valid_from = (
            _parse_datetime(hc_elem[VALID_FROM])
            if VALID_FROM in hc_elem
            else None
        )
        rel_valid_to = (
            _parse_datetime(hc_elem[VALID_TO]) if VALID_TO in hc_elem else None
        )
        level = (
            self.__format_level_ref(hc_elem[LEVEL])
            if LEVEL in hc_elem
            else None
        )
        return HierarchicalCode(
            id=hc_elem[ID],
            rel_valid_from=rel_valid_from,
            rel_valid_to=rel_valid_to,
            codes=tuple(children),
            annotations=tuple(hc_elem.get(ANNOTATIONS.lower(), ())),
            urn=self.__format_code_ref(hc_elem, aliases),
            level=level,
        )

    def __format_hierarchy(
        self, json_hierarchies: Dict[str, Any]
    ) -> Dict[str, Hierarchy]:
        """Formats the hierarchies (SDMX-ML 3.0/3.1) into the model."""
        elements: Dict[str, Hierarchy] = {}
        for element in add_list(json_hierarchies[HIERARCHY]):
            element = self.__format_annotations(element)
            element = self.__format_name_description(element)
            element = self.__format_urls(element)
            element = self.__format_agency(element)
            element = self.__format_validity(element)
            if IS_EXTERNAL_REF in element:
                element[IS_EXTERNAL_REF_LOW] = (
                    element.pop(IS_EXTERNAL_REF) == "true"
                )
            has_formal_levels = (
                element.pop(HAS_FORMAL_LEVELS, "false") == "true"
            )
            level = (
                self.__format_level(element[LEVEL])
                if LEVEL in element
                else None
            )
            codes = (
                [
                    self.__format_hierarchical_code(child)
                    for child in add_list(element[HIERARCHICAL_CODE])
                ]
                if HIERARCHICAL_CODE in element
                else []
            )
            version = element.get(VERSION, "1.0")
            hierarchy = Hierarchy(
                id=element[ID],
                name=element.get(NAME.lower()),
                description=element.get(DESC.lower()),
                agency=element[AGENCY.lower()],
                version=version,
                valid_from=element.get(VALID_FROM_LOW),
                valid_to=element.get(VALID_TO_LOW),
                annotations=tuple(element.get(ANNOTATIONS.lower(), ())),
                is_external_reference=element.get(IS_EXTERNAL_REF_LOW, False),
                is_final=is_final(version),
                has_formal_levels=has_formal_levels,
                level=level,
                codes=tuple(codes),
            )
            elements[hierarchy.short_urn] = hierarchy
        return elements

    @staticmethod
    def __format_codelist_aliases(hcl: Dict[str, Any]) -> Dict[str, str]:
        """Maps each IncludedCodelist alias to a code-URN prefix."""
        aliases: Dict[str, str] = {}
        for incl in add_list(hcl.get(INCLUDED_CODELIST, [])):
            ref = incl[REF]
            aliases[incl[ALIAS]] = (
                "urn:sdmx:org.sdmx.infomodel.codelist.Code="
                f"{ref[AGENCY_ID]}:{ref[ID]}({ref.get(VERSION, '1.0')})"
            )
        return aliases

    def __format_inner_hierarchy(
        self,
        inner: Dict[str, Any],
        meta: Dict[str, Any],
        aliases: Dict[str, str],
    ) -> Hierarchy:
        """Formats an SDMX-ML 2.1 inner <Hierarchy> into the model.

        The wrapping codelist (the maintainable) carries the agency,
        version, validity, annotations and description, so those are taken
        from ``meta``; the inner element supplies the id, name and codes.
        """
        inner = self.__format_name_description(inner)
        has_formal_levels = inner.pop(LEVELED, "false") == "true"
        level = self.__format_level(inner[LEVEL]) if LEVEL in inner else None
        codes = (
            [
                self.__format_hierarchical_code(child, aliases)
                for child in add_list(inner[HIERARCHICAL_CODE])
            ]
            if HIERARCHICAL_CODE in inner
            else []
        )
        version = meta["version"]
        return Hierarchy(
            id=inner[ID],
            name=inner.get(NAME.lower()),
            description=meta["description"],
            agency=meta["agency"],
            version=version,
            valid_from=meta["valid_from"],
            valid_to=meta["valid_to"],
            annotations=meta["annotations"],
            is_external_reference=meta["is_external_reference"],
            is_final=is_final(version),
            has_formal_levels=has_formal_levels,
            level=level,
            codes=tuple(codes),
        )

    def __format_hierarchical_codelist(
        self, json_hcls: Dict[str, Any]
    ) -> Dict[str, Hierarchy]:
        """Formats SDMX-ML 2.1 HierarchicalCodelists into the model.

        Each inner ``<Hierarchy>`` becomes a separate pysdmx ``Hierarchy``,
        inheriting the maintainable metadata (agency, version, validity,
        description, annotations) of the wrapping codelist.
        """
        elements: Dict[str, Hierarchy] = {}
        for hcl in add_list(json_hcls[HIERARCHICAL_CODELIST]):
            aliases = self.__format_codelist_aliases(hcl)
            hcl = self.__format_annotations(hcl)
            hcl = self.__format_name_description(hcl)
            hcl = self.__format_agency(hcl)
            hcl = self.__format_validity(hcl)
            if IS_EXTERNAL_REF in hcl:
                hcl[IS_EXTERNAL_REF_LOW] = hcl.pop(IS_EXTERNAL_REF) == "true"
            meta = {
                "agency": hcl[AGENCY.lower()],
                "version": hcl.get(VERSION, "1.0"),
                "description": hcl.get(DESC.lower()),
                "valid_from": hcl.get(VALID_FROM_LOW),
                "valid_to": hcl.get(VALID_TO_LOW),
                "is_external_reference": hcl.get(IS_EXTERNAL_REF_LOW, False),
                "annotations": tuple(hcl.get(ANNOTATIONS.lower(), ())),
            }
            for inner in add_list(hcl.get(HIERARCHY, [])):
                hierarchy = self.__format_inner_hierarchy(inner, meta, aliases)
                elements[hierarchy.short_urn] = hierarchy
        return elements

    def __format_hierarchy_association(
        self, json_has: Dict[str, Any]
    ) -> Dict[str, HierarchyAssociation]:
        """Formats SDMX-ML 3.0/3.1 HierarchyAssociations into the model."""
        elements: Dict[str, HierarchyAssociation] = {}
        for element in add_list(json_has[HIERARCHY_ASSOCIATION]):
            element = self.__format_annotations(element)
            element = self.__format_name_description(element)
            element = self.__format_urls(element)
            element = self.__format_agency(element)
            element = self.__format_validity(element)
            if IS_EXTERNAL_REF in element:
                element[IS_EXTERNAL_REF_LOW] = (
                    element.pop(IS_EXTERNAL_REF) == "true"
                )
            context = (
                _extract_text(element[CONTEXT_OBJECT])
                if CONTEXT_OBJECT in element
                else ""
            )
            version = element.get(VERSION, "1.0")
            ha = HierarchyAssociation(
                id=element[ID],
                name=element.get(NAME.lower()),
                description=element.get(DESC.lower()),
                agency=element[AGENCY.lower()],
                version=version,
                valid_from=element.get(VALID_FROM_LOW),
                valid_to=element.get(VALID_TO_LOW),
                annotations=tuple(element.get(ANNOTATIONS.lower(), ())),
                is_external_reference=element.get(IS_EXTERNAL_REF_LOW, False),
                is_final=is_final(version),
                hierarchy=_extract_text(element[LINKED_HIERARCHY]),
                component_ref=_extract_text(element[LINKED_OBJECT]),
                context_ref=context,
            )
            elements[ha.short_urn] = ha
        return elements

    def __format_schema(  # noqa: C901
        self, json_element: Dict[str, Any], schema: str, item: str
    ) -> Dict[str, Any]:
        """Formats the structures in json format.

        Args:
            json_element: The structures in json format
            schema: The scheme of the structures
            item: The item of the structures

        Returns:
            A dictionary with the structures formatted
        """
        schemas: Dict[str, Any] = {}

        json_element[item] = add_list(json_element[item])
        for element in json_element[item]:
            if URN.lower() in element and element[URN.lower()] is not None:
                short_urn = parse_urn(element[URN.lower()]).__str__()
            else:
                short_urn = Reference(
                    sdmx_type=item,
                    agency=element[AGENCY_ID],
                    id=element[ID],
                    version=element[VERSION],
                ).__str__()
            if METADATA in element:
                del element[METADATA]
            element = self.__format_annotations(element)
            element = self.__format_name_description(element)
            element = self.__format_urls(element)
            element = self.__format_agency(element)
            element = self.__format_validity(element)
            element = self.__format_groups(element)
            element = self.__format_components(element)
            # Metadataflow / MPA must not go through the mapping renames
            # (which would rename their <str:Target> element to "target").
            if item not in (METADATAFLOW, MPA):
                element = self.__format_maps(element)
            if item == PROV_AGREEMENT:
                element = self.__format_prov_agreement(element)
            if item in [CON_CONS, DATA_CONS]:
                element = self.__format_constraint(element)
            if item == VTL_EXECUTION:
                element = self.__format_vtl_execution(element)

            if "xmlns" in element:
                del element["xmlns"]
            if IS_EXTERNAL_REF in element:
                element[IS_EXTERNAL_REF_LOW] = element.pop(IS_EXTERNAL_REF)
                element[IS_EXTERNAL_REF_LOW] = (
                    str(element[IS_EXTERNAL_REF_LOW]).lower() == "true"
                )
            if IS_FINAL in element:
                element[IS_FINAL_LOW] = element.pop(IS_FINAL)
                element[IS_FINAL_LOW] = (
                    str(element[IS_FINAL_LOW]).lower() == "true"
                )
            elif self.is_sdmx_30 and VERSION in element:
                element[IS_FINAL_LOW] = is_final(element[VERSION])

            if item in (DFW, METADATAFLOW):
                if STRUCTURE in element and isinstance(
                    element[STRUCTURE], str
                ):
                    ref_obj = parse_urn(element[STRUCTURE])
                    reference_str = (
                        f"{ref_obj.sdmx_type}={ref_obj.agency}:"
                        f"{ref_obj.id}({ref_obj.version})"
                    )
                elif STRUCTURE in element:
                    ref_data = element[STRUCTURE][REF]
                    reference_str = (
                        f"{ref_data[CLASS]}={ref_data[AGENCY_ID]}"
                        f":{ref_data[ID]}({ref_data[VERSION]})"
                    )
                else:
                    reference_str = None
                if item == METADATAFLOW:
                    self.__format_metadataflow(element, reference_str)
                else:
                    element[STRUCTURE] = reference_str
            if item == MPA:
                element = self.__format_metadata_prov_agreement(element)

            structure = {key.lower(): value for key, value in element.items()}
            if schema == DSDS:
                if COMPS in structure:
                    structure[COMPS] = Components(structure[COMPS])
                else:
                    structure[COMPS] = Components([])
            if schema == REPRESENTATION_MAP:
                schemas[short_urn] = self.__build_representation_map(structure)
            elif item in (CON_CONS, DATA_CONS):
                schemas[short_urn] = self.__build_constraint(structure)
            else:
                schemas[short_urn] = STRUCTURES_MAPPING[schema](**structure)

        return schemas

    def format_structures(
        self, json_meta: Optional[Dict[str, Any]]
    ) -> Sequence[Union[ItemScheme, DataStructureDefinition, Dataflow]]:
        """Formats the structures in JSON format.

        Args:
            json_meta: The structures in JSON format. May be None, either
                because xmltodict maps an empty <mes:Structures/> element
                to None or because the message omits the element
                altogether. Both are schema-valid ways for a service to
                report an empty catalogue.

        Returns:
            A list with the formatted structures.
        """
        if json_meta is None:
            json_meta = {}

        def process_structure(
            key: str,
            formatter: Callable[[Dict[str, Any]], Dict[Any, Any]],
            attr: Optional[str] = None,
        ) -> Dict[Any, Any]:
            """Helper function to process and store formatted structures."""
            if json_meta.get(key) is not None:
                formatted = formatter(json_meta[key])
                setattr(self, attr, formatted) if attr else None
                return formatted
            return {}

        structures = {
            # SDMX-ML 2.1: a single wrapper holding every organisation
            # scheme type, so it is not stored into the AgencyScheme-typed
            # attribute to avoid mixing types.
            ORGS: process_structure(ORGS, self.__format_orgs),
            AGENCIES: process_structure(
                AGENCIES, self.__format_orgs, "agencies"
            ),
            DATA_PROVIDER_SCHEMES: process_structure(
                DATA_PROVIDER_SCHEMES,
                lambda data: self.__format_scheme(
                    data, DATA_PROVIDER_SCHEME, DATA_PROV
                ),
                "data_provider_schemes",
            ),
            METADATA_PROVIDER_SCHEMES: process_structure(
                METADATA_PROVIDER_SCHEMES,
                lambda data: self.__format_scheme(
                    data, METADATA_PROVIDER_SCHEME, METADATA_PROVIDER
                ),
                "metadata_provider_schemes",
            ),
            DATA_CONSUMER_SCHEMES: process_structure(
                DATA_CONSUMER_SCHEMES,
                lambda data: self.__format_scheme(
                    data, DATA_CONSUMER_SCHEME, DATA_CONSUMER
                ),
                "data_consumer_schemes",
            ),
            CLS: process_structure(
                CLS,
                lambda data: self.__format_scheme(data, CL, CODE),
                "codelists",
            ),
            VALUE_LISTS: process_structure(
                VALUE_LISTS,
                lambda data: self.__format_scheme(
                    data, VALUE_LIST, VALUE_ITEM
                ),
                "valuelists",
            ),
            HIERARCHIES: process_structure(
                HIERARCHIES,
                self.__format_hierarchy,
            ),
            HIERARCHICAL_CODELISTS: process_structure(
                HIERARCHICAL_CODELISTS,
                self.__format_hierarchical_codelist,
            ),
            HIERARCHY_ASSOCIATIONS: process_structure(
                HIERARCHY_ASSOCIATIONS,
                self.__format_hierarchy_association,
            ),
            CON_SCHEMES: process_structure(
                CON_SCHEMES,
                lambda data: self.__format_scheme(data, CS, CON),
                "concepts",
            ),
            CONCEPTS: process_structure(
                CONCEPTS,
                lambda data: self.__format_scheme(data, CS, CON),
                "concepts",
            ),
            DSDS: process_structure(
                DSDS,
                lambda data: self.__format_schema(data, DSDS, DSD),
                "datastructures",
            ),
            DFWS: process_structure(
                DFWS,
                lambda data: self.__format_schema(data, DFWS, DFW),
                "dataflows",
            ),
            PROV_AGREEMENTS: process_structure(
                PROV_AGREEMENTS,
                lambda data: self.__format_schema(
                    data, PROV_AGREEMENTS, PROV_AGREEMENT
                ),
                "provision_agreements",
            ),
            MSDS: process_structure(
                MSDS,
                self.__format_metadatastructure,
                "metadatastructures",
            ),
            METADATAFLOWS: process_structure(
                METADATAFLOWS,
                lambda data: self.__format_schema(
                    data, METADATAFLOWS, METADATAFLOW
                ),
                "metadataflows",
            ),
            CATEGORY_SCHEMES: process_structure(
                CATEGORY_SCHEMES,
                self.__format_category_scheme,
                "category_schemes",
            ),
            CATEGORISATIONS: process_structure(
                CATEGORISATIONS,
                self.__format_categorisation,
                "categorisations",
            ),
            MPAS: process_structure(
                MPAS,
                lambda data: self.__format_schema(data, MPAS, MPA),
                "metadata_provision_agreements",
            ),
            VTLMAPPINGS: process_structure(
                VTLMAPPINGS,
                lambda data: self.__format_scheme(
                    data,
                    VTL_MAPPING_SCHEME,
                    VTLMAPPING,
                ),
                "vtl_mappings",
            ),
            VTLMAPPING_SCHEMES: process_structure(
                VTLMAPPING_SCHEMES,
                lambda data: self.__format_scheme(
                    data,
                    VTL_MAPPING_SCHEME,
                    VTLMAPPING,
                ),
                "vtl_mappings",
            ),
            RULESETS: process_structure(
                RULESETS,
                lambda data: self.__format_scheme(data, RULE_SCHEME, RULE),
                "rulesets",
            ),
            RULE_SCHEMES: process_structure(
                RULE_SCHEMES,
                lambda data: self.__format_scheme(data, RULE_SCHEME, RULE),
                "rulesets",
            ),
            UDOS: process_structure(
                UDOS,
                lambda data: self.__format_scheme(data, UDO_SCHEME, UDO),
                "udos",
            ),
            UDO_SCHEMES: process_structure(
                UDO_SCHEMES,
                lambda data: self.__format_scheme(data, UDO_SCHEME, UDO),
                "udos",
            ),
            NAME_PERS: process_structure(
                NAME_PERS,
                lambda data: self.__format_scheme(
                    data, NAME_PER_SCHEME, NAME_PER
                ),
                "name_personalisations",
            ),
            NAME_PER_SCHEMES: process_structure(
                NAME_PER_SCHEMES,
                lambda data: self.__format_scheme(
                    data, NAME_PER_SCHEME, NAME_PER
                ),
                "name_personalisations",
            ),
            CUSTOM_TYPES: process_structure(
                CUSTOM_TYPES,
                lambda data: self.__format_scheme(
                    data, CUSTOM_TYPE_SCHEME, CUSTOM_TYPE
                ),
                "custom_types",
            ),
            CUSTOM_TYPE_SCHEMES: process_structure(
                CUSTOM_TYPE_SCHEMES,
                lambda data: self.__format_scheme(
                    data, CUSTOM_TYPE_SCHEME, CUSTOM_TYPE
                ),
                "custom_types",
            ),
            TRANSFORMATIONS: process_structure(
                TRANSFORMATIONS,
                lambda data: self.__format_scheme(
                    data,
                    TRANS_SCHEME,
                    TRANSFORMATION,
                ),
                "transformations",
            ),
            STRUCTURE_MAPS: process_structure(
                STRUCTURE_MAPS,
                lambda data: self.__format_schema(
                    data, STRUCTURE_MAP, STRUCTURE_MAP
                ),
                "structure_maps",
            ),
            COMPONENT_MAPS: process_structure(
                COMPONENT_MAPS,
                lambda data: self.__format_schema(
                    data, COMPONENT_MAP, COMPONENT_MAP
                ),
                "component_maps",
            ),
            FIXED_VALUE_MAPS: process_structure(
                FIXED_VALUE_MAPS,
                lambda data: self.__format_schema(
                    data, FIXED_VALUE_MAP, FIXED_VALUE_MAP
                ),
                "fixed_value_maps",
            ),
            REPRESENTATION_MAPS: process_structure(
                REPRESENTATION_MAPS,
                lambda data: self.__format_schema(
                    data, REPRESENTATION_MAP, REPRESENTATION_MAP
                ),
                "representation_maps",
            ),
            CONSTRAINTS: process_structure(
                CONSTRAINTS,
                lambda data: self.__format_schema(data, CONSTRAINTS, CON_CONS),
                "constraints",
            ),
            DATA_CONSTRAINTS: process_structure(
                DATA_CONSTRAINTS,
                lambda data: self.__format_schema(
                    data, DATA_CONSTRAINTS, DATA_CONS
                ),
                "constraints",
            ),
            AVAILABILITY_CONSTRAINTS: process_structure(
                AVAILABILITY_CONSTRAINTS,
                self.__format_availability_constraints,
            ),
            TRANS_SCHEMES: process_structure(
                TRANS_SCHEMES,
                lambda data: self.__format_scheme(
                    data,
                    TRANS_SCHEME,
                    TRANSFORMATION,
                ),
                "transformations",
            ),
            VTL_EXECUTIONS: process_structure(
                VTL_EXECUTIONS,
                lambda data: self.__format_schema(
                    data, VTL_EXECUTIONS, VTL_EXECUTION
                ),
            ),
        }
        self.__enrich_category_schemes(structures.get(CATEGORY_SCHEMES, {}))
        # Enrich provider schemes with the dataflows derived from the
        # parsed provision agreements (SDMX-JSON parity). Data provider
        # schemes derive from ProvisionAgreements while metadata provider
        # schemes derive from MetadataProvisionAgreements; both scheme
        # types may also live together inside the 2.1 OrganisationSchemes
        # wrapper, so the type-filtered enrichment is run over that bucket
        # as well.
        data_pas = [
            (pa.dataflow, pa.provider)
            for pa in structures[PROV_AGREEMENTS].values()
        ]
        metadata_pas = [
            (mpa.metadataflow, mpa.metadata_provider)
            for mpa in structures[MPAS].values()
        ]
        enrichments = (
            (DataProviderScheme, data_pas),
            (MetadataProviderScheme, metadata_pas),
        )
        for key in (
            ORGS,
            DATA_PROVIDER_SCHEMES,
            METADATA_PROVIDER_SCHEMES,
        ):
            for scheme_type, agreements in enrichments:
                if structures[key]:
                    structures[key] = self.__enrich_provider_schemes(
                        structures[key], scheme_type, agreements
                    )
        return [
            compound
            for value in structures.values()
            if value
            for compound in value.values()
        ]

    def __rebuild_category(
        self,
        category: Category,
        parent_path: str,
        flows: Dict[str, List[DataflowRef]],
        others: Dict[str, List[Union[ItemReference, Reference]]],
    ) -> Category:
        """Rebuilds a category attaching the categorised references.

        The category tree is immutable, so a new tree is built by path.
        """
        path = f"{parent_path}.{category.id}" if parent_path else category.id
        return Category(
            id=category.id,
            name=category.name,
            description=category.description,
            annotations=category.annotations,
            categories=tuple(
                [
                    self.__rebuild_category(child, path, flows, others)
                    for child in category.categories
                ]
            ),
            dataflows=tuple(flows.get(path, ())),
            other_references=tuple(others.get(path, ())),
        )

    def __enrich_category_schemes(
        self, category_schemes: Dict[str, CategoryScheme]
    ) -> None:
        """Attaches categorised dataflows/references to category schemes.

        This mirrors the SDMX-JSON behaviour: each categorisation whose
        target is a category in one of the schemes contributes either a
        dataflow (when the source is a dataflow) or a reference to the
        targeted category. As the model is immutable, the affected
        category trees are rebuilt in place.
        """
        if not category_schemes or not self.categorisations:
            return
        flows: Dict[str, Dict[str, List[DataflowRef]]] = {}
        others: Dict[
            str, Dict[str, List[Union[ItemReference, Reference]]]
        ] = {}
        for cat in self.categorisations.values():
            target = parse_urn(cat.target)
            scheme_urn = (
                f"CategoryScheme={target.agency}:{target.id}({target.version})"
            )
            if scheme_urn not in category_schemes:
                continue
            path = cat.target[cat.target.find(")") + 2 :]
            source = parse_urn(cat.source)
            if source.sdmx_type == "Dataflow":
                flow = self.__resolve_dataflow(source)
                flows.setdefault(scheme_urn, {}).setdefault(path, []).append(
                    flow
                )
            else:
                others.setdefault(scheme_urn, {}).setdefault(path, []).append(
                    source
                )
        for urn, scheme in list(category_schemes.items()):
            scheme_flows = flows.get(urn, {})
            scheme_others = others.get(urn, {})
            if not scheme_flows and not scheme_others:
                continue
            category_schemes[urn] = replace(
                scheme,
                items=tuple(
                    [
                        self.__rebuild_category(
                            cat, "", scheme_flows, scheme_others
                        )
                        for cat in scheme.items
                    ]
                ),
            )

    def __resolve_dataflow(
        self, source: Union[Reference, ItemReference]
    ) -> DataflowRef:
        """Resolves a dataflow reference to a DataflowRef.

        This mirrors the SDMX-JSON behaviour, which always emits a
        ``DataflowRef``. If the referenced dataflow is present in the
        message, the resolved flow's name is carried over; otherwise a
        lightweight ``DataflowRef`` (without a name) is built.
        """
        urn = f"Dataflow={source.agency}:{source.id}({source.version})"
        if urn in self.dataflows:
            flow = self.dataflows[urn]
            agency = (
                flow.agency.id
                if isinstance(flow.agency, Agency)
                else flow.agency
            )
            return DataflowRef(
                agency=agency,
                id=flow.id,
                version=flow.version,
                name=flow.name,
            )
        return DataflowRef(
            agency=source.agency,
            id=source.id,
            version=source.version,
        )
