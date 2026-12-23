"""Collection of SDMX-JSON schemas for concepts."""

from typing import Dict, Optional, Sequence, Union

import msgspec

from pysdmx import errors
from pysdmx.io.json.sdmxjson2.messages.code import JsonCodelist
from pysdmx.io.json.sdmxjson2.messages.core import (
    CodelistIndex,
    ItemSchemeType,
    JsonAnnotation,
    JsonLink,
    JsonRepresentation,
    NameableType,
    _self_link,
    _self_link_href,
    index_codelists,
)
from pysdmx.model import (
    Agency,
    Concept,
    ConceptScheme,
    DataType,
    ItemReference,
)
from pysdmx.util import ensure_tz_aware, is_final, parse_item_urn


class IsoConceptReference(msgspec.Struct, frozen=True, omit_defaults=True):
    """Payload for a reference to an ISO 11179 concept."""

    conceptAgency: str
    conceptSchemeID: str
    conceptID: str


class JsonConcept(NameableType, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for concepts."""

    coreRepresentation: Optional[JsonRepresentation] = None
    parent: Optional[str] = None
    isoConceptReference: Optional[IsoConceptReference] = None
    links: Sequence[JsonLink] = ()

    def to_model(
        self, codelists: CodelistIndex, urn: Optional[str] = None
    ) -> Concept:
        """Converts a JsonConcept to a standard concept.

        Args:
            codelists: The codelists the concept may be coded with.
            urn: The URN of the concept, used when it has no self link.
        """
        repr_ = self.coreRepresentation
        if repr_:
            if repr_.enumerationFormat and repr_.enumerationFormat.dataType:
                dt = DataType(repr_.enumerationFormat.dataType)
            elif repr_.format and repr_.format.dataType:
                dt = DataType(repr_.format.dataType)
            else:
                dt = DataType.STRING
            facets = repr_.to_facets()
            codes = repr_.to_enumeration(codelists, [])
            cl_ref = repr_.enumeration
        else:
            dt = DataType.STRING
            facets = None
            codes = None
            cl_ref = None
        urn_lnk = [lnk for lnk in self.links if lnk.rel == "self"]
        c_urn = (urn_lnk[0].urn if len(urn_lnk) > 0 else None) or urn
        return Concept(
            id=self.id,
            dtype=dt,
            facets=facets,
            name=self.name,
            description=self.description,
            codes=codes,
            enum_ref=cl_ref,
            urn=c_urn,
        )

    @classmethod
    def from_model(self, concept: Concept) -> "JsonConcept":
        """Converts a pysdmx concept to an SDMX-JSON one."""
        if not concept.name:
            raise errors.Invalid(
                "Invalid input",
                "SDMX-JSON concepts must have a name",
                {"codelist": concept.id},
            )
        if concept.codes:
            enum_ref = (
                "urn:sdmx:org.sdmx.infomodel.codelist."
                f"{concept.codes.short_urn}"
            )
        elif concept.enum_ref:
            enum_ref = concept.enum_ref
        else:
            enum_ref = None

        return JsonConcept(
            id=concept.id,
            name=concept.name,
            description=concept.description,
            annotations=tuple(
                [JsonAnnotation.from_model(a) for a in concept.annotations]
            ),
            coreRepresentation=JsonRepresentation.from_model(
                concept.dtype, enum_ref, concept.facets, None
            ),
        )


class JsonConceptScheme(ItemSchemeType, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for a concept scheme."""

    concepts: Sequence[JsonConcept] = ()

    def to_model(self, codelists: CodelistIndex) -> ConceptScheme:
        """Converts a JsonConceptScheme to a standard concept scheme."""
        urn = self._concepts_urn()
        concepts = [c.to_model(codelists, urn + c.id) for c in self.concepts]
        return ConceptScheme(
            id=self.id,
            name=self.name,
            agency=self.agency,
            description=self.description,
            version=self.version,
            is_final=is_final(self.version),
            items=tuple(concepts),
            annotations=tuple([a.to_model() for a in self.annotations]),
            is_external_reference=self.isExternalReference,
            structure_url=_self_link_href(self.links),
            is_partial=self.isPartial,
            valid_from=ensure_tz_aware(self.validFrom),
            valid_to=ensure_tz_aware(self.validTo),
        )

    def _concepts_urn(self) -> str:
        """Returns the URN of the concepts of the scheme, without their id."""
        return (
            "urn:sdmx:org.sdmx.infomodel.conceptscheme.Concept="
            f"{self.agency}:{self.id}({self.version})."
        )

    @classmethod
    def from_model(self, cs: ConceptScheme) -> "JsonConceptScheme":
        """Converts a pysdmx concept scheme to an SDMX-JSON one."""
        if not cs.name:
            raise errors.Invalid(
                "Invalid input",
                "SDMX-JSON concept schemes must have a name",
                {"concept_scheme": cs.id},
            )
        return JsonConceptScheme(
            agency=(
                cs.agency.id if isinstance(cs.agency, Agency) else cs.agency
            ),
            id=cs.id,
            name=cs.name,
            version=cs.version,
            isExternalReference=cs.is_external_reference,
            links=_self_link(cs.structure_url),
            validFrom=ensure_tz_aware(cs.valid_from),
            validTo=ensure_tz_aware(cs.valid_to),
            description=cs.description,
            annotations=tuple(
                [JsonAnnotation.from_model(a) for a in cs.annotations]
            ),
            isPartial=cs.is_partial,
            concepts=tuple([JsonConcept.from_model(c) for c in cs.concepts]),
        )


class ConceptResolver:
    """Resolves the references to the concepts of a message.

    Concepts are found by the agency, id and version of their scheme and
    by their own id, and each of them is converted once, however many
    components refer to it.

    Args:
        schemes: The concept schemes of the message. Should two of them
            have the same agency, id and version, the first one is used.
        codelists: The codelists and value lists the concepts may be
            coded with.
        converted: The same concept schemes, in the same order, if they
            have already been converted with the same codelists and
            value lists. Their concepts are then not converted again.
    """

    def __init__(
        self,
        schemes: Sequence[JsonConceptScheme],
        codelists: CodelistIndex,
        converted: Sequence[ConceptScheme] = (),
    ) -> None:
        """Instantiates the resolver."""
        # Reversed, so that the first of two schemes (or two concepts)
        # with the same key is the one that is kept.
        self.__concepts = {
            (s.agency, s.id, s.version): {
                c.id: c for c in reversed(s.concepts)
            }
            for s in reversed(schemes)
        }
        self.__codelists = codelists
        self.__resolved: Dict[str, Union[Concept, ItemReference]] = {}
        # The concepts converted with their scheme are the ones returned
        # for the references to them (the first one, should two concepts
        # have the same URN).
        for scheme, model in zip(schemes, converted):
            urn = scheme._concepts_urn()
            for c in model.concepts:
                self.__resolved.setdefault(urn + c.id, c)

    def resolve(self, urn: str) -> Union[Concept, ItemReference]:
        """Returns the concept a URN refers to.

        Args:
            urn: The URN of the concept.

        Returns:
            The concept or, if the message does not hold it, the
            reference to it.
        """
        if urn not in self.__resolved:
            ref = parse_item_urn(urn)
            scheme = self.__concepts.get((ref.agency, ref.id, ref.version), {})
            concept = scheme.get(ref.item_id)
            self.__resolved[urn] = (
                concept.to_model(self.__codelists, urn) if concept else ref
            )
        return self.__resolved[urn]


class JsonConceptSchemes(msgspec.Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for the list of concept schemes."""

    conceptSchemes: Sequence[JsonConceptScheme]
    codelists: Sequence[JsonCodelist] = ()


class JsonConceptSchemeMessage(
    msgspec.Struct, frozen=True, omit_defaults=True
):
    """SDMX-JSON payload for /conceptscheme queries."""

    data: JsonConceptSchemes

    def to_model(self) -> ConceptScheme:
        """Returns the requested concept scheme."""
        codelists = index_codelists(
            [cl.to_model() for cl in self.data.codelists]
        )
        return self.data.conceptSchemes[0].to_model(codelists)
