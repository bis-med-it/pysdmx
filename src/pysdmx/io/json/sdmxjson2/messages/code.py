"""Collection of SDMX-JSON schemas for codes and codelists."""

from datetime import datetime
from typing import Optional, Sequence, Tuple

from msgspec import Struct

from pysdmx import errors
from pysdmx.io.json.sdmxjson2.messages.core import (
    ItemSchemeType,
    JsonAnnotation,
    JsonLink,
    MaintainableType,
    NameableType,
    _self_link,
    _self_link_href,
)
from pysdmx.model import (
    Agency,
    Annotation,
    Code,
    Codelist,
    HierarchicalCode,
    Hierarchy,
    HierarchyAssociation,
    LevelType,
)
from pysdmx.util import (
    _VAL_TS_FMT,
    ensure_tz_aware,
    find_by_urn,
    is_final,
    parse_item_urn,
    parse_validity_ts,
)


class JsonCode(NameableType, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for codes."""

    parent: Optional[str] = None

    def __get_val(
        self, a: JsonAnnotation
    ) -> Tuple[Optional[datetime], Optional[datetime]]:
        vals = a.title.split("/")  # type: ignore[union-attr]
        if a.title.startswith("/"):  # type: ignore[union-attr]
            return (None, parse_validity_ts(vals[1]))
        else:
            valid_from = parse_validity_ts(vals[0])
            valid_to = parse_validity_ts(vals[1]) if vals[1] else None
            return (valid_from, valid_to)

    def to_model(self) -> Code:
        """Converts a JsonCode to a standard code."""
        # Pre-filter annotations once outside the tuple creation
        vf, vt = None, None

        if self.annotations:
            # Get validity period info
            vp = next(
                (
                    a
                    for a in self.annotations
                    if a.type == "FR_VALIDITY_PERIOD"
                ),
                None,
            )
            if vp:
                vf, vt = self.__get_val(vp)

            # Pre-filter non-validity period annotations
            filtered_annotations = [
                a.to_model()
                for a in self.annotations
                if a.type != "FR_VALIDITY_PERIOD"
            ]
        else:
            filtered_annotations = []

        return Code(
            id=self.id,
            name=self.name,
            description=self.description,
            valid_from=vf,
            valid_to=vt,
            annotations=tuple(filtered_annotations),
        )

    @classmethod
    def from_model(self, code: Code) -> "JsonCode":
        """Converts a pysdmx code to an SDMX-JSON one."""
        if not code.name:
            raise errors.Invalid(
                "Invalid input",
                "SDMX-JSON codes must have a name",
                {"code": code.id},
            )

        annotations = [JsonAnnotation.from_model(a) for a in code.annotations]
        if code.valid_from and code.valid_to:
            vp = (
                f"{ensure_tz_aware(code.valid_from).strftime(_VAL_TS_FMT)}/"
                f"{ensure_tz_aware(code.valid_to).strftime(_VAL_TS_FMT)}"
            )
        elif code.valid_from:
            vp = f"{ensure_tz_aware(code.valid_from).strftime(_VAL_TS_FMT)}/"
        elif code.valid_to:
            vp = f"/{ensure_tz_aware(code.valid_to).strftime(_VAL_TS_FMT)}"
        else:
            vp = ""
        if vp:
            annotations.append(
                JsonAnnotation(title=vp, type="FR_VALIDITY_PERIOD")
            )

        return JsonCode(
            id=code.id,
            name=code.name,
            description=code.description,
            annotations=tuple(annotations),
        )


class JsonCodelist(ItemSchemeType, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for a codelist."""

    codes: Sequence[JsonCode] = ()

    def to_model(self) -> Codelist:
        """Converts a JsonCodelist to a standard codelist."""
        # Process codes in batches to reduce memory pressure
        batch_size = 10000
        all_codes = []

        # Process in batches
        for i in range(0, len(self.codes), batch_size):
            batch = self.codes[i : i + batch_size]
            batch_models = [code.to_model() for code in batch]
            all_codes.extend(batch_models)

        return Codelist(
            id=self.id,
            name=self.name,
            agency=self.agency,
            description=self.description,
            version=self.version,
            items=tuple(all_codes),
            annotations=tuple([a.to_model() for a in self.annotations]),
            is_external_reference=self.isExternalReference,
            structure_url=_self_link_href(self.links),
            is_partial=self.isPartial,
            is_final=is_final(self.version),
            valid_from=ensure_tz_aware(self.validFrom),
            valid_to=ensure_tz_aware(self.validTo),
        )

    @classmethod
    def from_model(self, cl: Codelist) -> "JsonCodelist":
        """Converts a pysdmx codelist to an SDMX-JSON one."""
        if not cl.name:
            raise errors.Invalid(
                "Invalid input",
                "SDMX-JSON codelists must have a name",
                {"codelist": cl.id},
            )
        return JsonCodelist(
            id=cl.id,
            name=cl.name,
            agency=(
                cl.agency.id if isinstance(cl.agency, Agency) else cl.agency
            ),
            description=cl.description,
            version=cl.version,
            codes=tuple([JsonCode.from_model(i) for i in cl.items]),
            annotations=tuple(
                [JsonAnnotation.from_model(a) for a in cl.annotations]
            ),
            isExternalReference=cl.is_external_reference,
            links=_self_link(cl.structure_url),
            isPartial=cl.is_partial,
            validFrom=ensure_tz_aware(cl.valid_from),
            validTo=ensure_tz_aware(cl.valid_to),
        )


class JsonValuelist(ItemSchemeType, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for a valuelist."""

    valueItems: Sequence[JsonCode] = ()

    def to_model(self) -> Codelist:
        """Converts a JsonValuelist to a standard codelist."""
        return Codelist(
            id=self.id,
            name=self.name,
            agency=self.agency,
            description=self.description,
            version=self.version,
            items=tuple([i.to_model() for i in self.valueItems]),
            annotations=tuple([a.to_model() for a in self.annotations]),
            is_external_reference=self.isExternalReference,
            structure_url=_self_link_href(self.links),
            is_partial=self.isPartial,
            is_final=is_final(self.version),
            valid_from=ensure_tz_aware(self.validFrom),
            valid_to=ensure_tz_aware(self.validTo),
            sdmx_type="valuelist",
        )

    @classmethod
    def from_model(self, cl: Codelist) -> "JsonValuelist":
        """Converts a pysdmx codelist to an SDMX-JSON valuelist."""
        if not cl.name:
            raise errors.Invalid(
                "Invalid input",
                "SDMX-JSON valuelists must have a name",
                {"valuelist": cl.id},
            )
        return JsonValuelist(
            id=cl.id,
            name=cl.name,
            agency=(
                cl.agency.id if isinstance(cl.agency, Agency) else cl.agency
            ),
            description=cl.description,
            version=cl.version,
            valueItems=tuple([JsonCode.from_model(i) for i in cl.items]),
            annotations=tuple(
                [JsonAnnotation.from_model(a) for a in cl.annotations]
            ),
            isExternalReference=cl.is_external_reference,
            links=_self_link(cl.structure_url),
            isPartial=cl.is_partial,
            validFrom=ensure_tz_aware(cl.valid_from),
            validTo=ensure_tz_aware(cl.valid_to),
        )


class JsonCodelists(Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for lists of codes."""

    codelists: Sequence[JsonCodelist] = ()
    valueLists: Sequence[JsonValuelist] = ()


class JsonCodelistMessage(Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for /codelist queries."""

    data: JsonCodelists

    def to_model(self) -> Codelist:
        """Returns the requested codelist."""
        if self.data.codelists:
            return self.data.codelists[0].to_model()
        else:
            return self.data.valueLists[0].to_model()


class JsonHierarchicalCode(Struct, frozen=True, omit_defaults=True):
    """Fusion-JSON payload for hierarchical codes."""

    id: str
    code: str
    level: Optional[str] = None
    validFrom: Optional[datetime] = None
    validTo: Optional[datetime] = None
    annotations: Optional[Sequence[JsonAnnotation]] = None
    hierarchicalCodes: Sequence["JsonHierarchicalCode"] = ()

    def __find_code(self, codelists: Sequence[Codelist], urn: str) -> Code:
        r = parse_item_urn(urn)
        f = [
            c
            for c in codelists
            if (
                c.agency == r.agency
                and c.id == r.id
                and c.version == r.version
            )
        ]
        return [c for c in f[0].codes if c.id == r.item_id][0]

    def to_model(self, codelists: Sequence[Codelist]) -> HierarchicalCode:
        """Converts a JsonHierarchicalCode to a hierachical code."""
        if codelists:
            code = self.__find_code(codelists, self.code)
            name = code.name
            description = code.description
        else:
            r = parse_item_urn(self.code)
            code = Code(r.item_id)
            name = None
            description = None
        codes = [c.to_model(codelists) for c in self.hierarchicalCodes]
        vf = ensure_tz_aware(self.validFrom)
        vt = ensure_tz_aware(self.validTo)
        if self.id != code.id:
            a = Annotation(id="hcode", type="pysdmx", text=self.id)
            annotations = [a]
        else:
            annotations = []
        return HierarchicalCode(
            id=code.id,
            name=name,
            description=description,
            valid_from=code.valid_from,
            valid_to=code.valid_to,
            rel_valid_from=vf,
            rel_valid_to=vt,
            codes=tuple(codes),
            annotations=tuple(annotations),
            urn=self.code,
            level=self.level,
        )

    @classmethod
    def from_model(self, code: HierarchicalCode) -> "JsonHierarchicalCode":
        """Converts a pysdmx hierarchical code to an SDMX-JSON one."""
        if not code.urn:
            raise errors.Invalid(
                "Invalid input",
                "SDMX-JSON hierarchical codes must have the code urn.",
                {"code": code.id},
            )

        annotations = [
            JsonAnnotation.from_model(a)
            for a in code.annotations
            if a.type != "pysdmx"
        ]
        id_ano = [
            a
            for a in code.annotations
            if a.type == "pysdmx" and a.id == "hcode"
        ]
        hid = id_ano[0].value if len(id_ano) > 0 else code.id

        return JsonHierarchicalCode(
            id=hid,  # type: ignore[arg-type]
            code=code.urn,
            level=code.level,
            validFrom=ensure_tz_aware(code.rel_valid_from),
            validTo=ensure_tz_aware(code.rel_valid_to),
            annotations=tuple(annotations) if annotations else None,
            hierarchicalCodes=tuple(
                [JsonHierarchicalCode.from_model(c) for c in code.codes]
            ),
        )


class JsonLevel(NameableType, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for hierarchy levels."""

    level: Optional["JsonLevel"] = None

    def to_model(self) -> LevelType:
        """Converts a JsonLevel to a hierarchy level."""
        return LevelType(
            id=self.id,
            name=self.name,
            description=self.description,
            annotations=tuple([a.to_model() for a in self.annotations]),
            level=self.level.to_model() if self.level else None,
        )

    @classmethod
    def from_model(self, level: LevelType) -> "JsonLevel":
        """Converts a pysdmx hierarchy level to an SDMX-JSON one."""
        if not level.name:
            raise errors.Invalid(
                "Invalid input",
                "SDMX-JSON hierarchy levels must have a name",
                {"level": level.id},
            )

        return JsonLevel(
            id=level.id,
            name=level.name,
            description=level.description,
            annotations=tuple(
                [
                    JsonAnnotation.from_model(annotation)
                    for annotation in level.annotations
                ]
            ),
            level=(
                JsonLevel.from_model(level.level)
                if level.level is not None
                else None
            ),
        )


class JsonHierarchy(ItemSchemeType, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for a hierarchy."""

    hasFormalLevels: bool = False
    level: Optional[JsonLevel] = None
    hierarchicalCodes: Sequence[JsonHierarchicalCode] = ()

    def to_model(self, codelists: Sequence[Codelist]) -> Hierarchy:
        """Converts a JsonHierarchy to a standard hierarchy."""
        return Hierarchy(
            id=self.id,
            name=self.name,
            agency=self.agency,
            description=self.description,
            version=self.version,
            annotations=tuple([a.to_model() for a in self.annotations]),
            is_external_reference=self.isExternalReference,
            structure_url=_self_link_href(self.links),
            is_partial=self.isPartial,
            is_final=is_final(self.version),
            has_formal_levels=self.hasFormalLevels,
            level=self.level.to_model() if self.level else None,
            valid_from=ensure_tz_aware(self.validFrom),
            valid_to=ensure_tz_aware(self.validTo),
            codes=tuple(
                [i.to_model(codelists) for i in self.hierarchicalCodes]
            ),
        )

    @classmethod
    def from_model(self, h: Hierarchy) -> "JsonHierarchy":
        """Converts a pysdmx hierarchy to an SDMX-JSON one."""
        if not h.name:
            raise errors.Invalid(
                "Invalid input",
                "SDMX-JSON hierarchy must have a name",
                {"hierarchy": h.id},
            )
        return JsonHierarchy(
            id=h.id,
            name=h.name,
            agency=(h.agency.id if isinstance(h.agency, Agency) else h.agency),
            description=h.description,
            version=h.version,
            hierarchicalCodes=tuple(
                [JsonHierarchicalCode.from_model(i) for i in h.codes]
            ),
            annotations=tuple(
                [JsonAnnotation.from_model(a) for a in h.annotations]
            ),
            isExternalReference=h.is_external_reference,
            links=_self_link(h.structure_url),
            isPartial=h.is_partial,
            hasFormalLevels=h.has_formal_levels,
            level=JsonLevel.from_model(h.level) if h.level else None,
            validFrom=ensure_tz_aware(h.valid_from),
            validTo=ensure_tz_aware(h.valid_to),
        )


class JsonHierarchies(Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for hierarchies."""

    codelists: Sequence[JsonCodelist] = ()
    hierarchies: Sequence[JsonHierarchy] = ()

    def to_model(self) -> Sequence[Hierarchy]:
        """Returns the requested hierarchy."""
        codelists = [cl.to_model() for cl in self.codelists]
        return [h.to_model(codelists) for h in self.hierarchies]


class JsonHierarchyAssociation(
    MaintainableType, frozen=True, omit_defaults=True
):
    """SDMX-JSON payload for a hierarchy association."""

    linkedHierarchy: Optional[str] = None
    linkedObject: Optional[str] = None
    contextObject: Optional[str] = None

    def to_model(
        self,
        hierarchies: Sequence[JsonHierarchy],
        codelists: Sequence[Codelist],
    ) -> HierarchyAssociation:
        """Converts a JsonHierarchyAssocation to a standard association."""
        if hierarchies and self.linkedHierarchy:
            m = find_by_urn(hierarchies, self.linkedHierarchy).to_model(
                codelists
            )
        else:
            m = self.linkedHierarchy
        lnk = list(
            filter(
                lambda i: hasattr(i, "rel") and i.rel == "UserDefinedOperator",
                self.links,
            )
        )
        return HierarchyAssociation(
            id=self.id,
            name=self.name,
            agency=self.agency,
            hierarchy=m,
            component_ref=self.linkedObject,
            context_ref=self.contextObject,
            description=self.description,
            version=self.version,
            annotations=tuple([a.to_model() for a in self.annotations]),
            is_external_reference=self.isExternalReference,
            structure_url=_self_link_href(self.links),
            is_final=is_final(self.version),
            valid_from=ensure_tz_aware(self.validFrom),
            valid_to=ensure_tz_aware(self.validTo),
            operator=lnk[0].urn if lnk else None,
        )

    @classmethod
    def from_model(
        self, ha: HierarchyAssociation
    ) -> "JsonHierarchyAssociation":
        """Converts a pysdmx hierarchy association to an SDMX-JSON one."""
        if not ha.name:
            raise errors.Invalid(
                "Invalid input",
                "SDMX-JSON hierarchy associations must have a name",
                {"hierarchy_association": ha.id},
            )
        if ha.hierarchy is None:
            raise errors.Invalid(
                "Invalid input",
                "SDMX-JSON hierarchy associations must reference a hierarchy",
                {"hierarchy_association": ha.id},
            )
        if not ha.component_ref:
            raise errors.Invalid(
                "Invalid input",
                "SDMX-JSON hierarchy associations must reference a component",
                {"hierarchy_association": ha.id},
            )
        if isinstance(ha.hierarchy, Hierarchy):
            base = "urn:sdmx:org.sdmx.infomodel.codelist."
            href = f"{base}{ha.hierarchy.short_urn}"
        else:
            href = ha.hierarchy
        if not ha.context_ref:
            raise errors.Invalid(
                "Invalid input",
                "SDMX-JSON hierarchy associations must reference a context",
                {"hierarchy_association": ha.id},
            )
        lnk = (
            JsonLink(
                rel="UserDefinedOperator",
                type="sdmx_artefact",
                urn=ha.operator,
            )
            if ha.operator
            else None
        )
        return JsonHierarchyAssociation(
            agency=(
                ha.agency.id if isinstance(ha.agency, Agency) else ha.agency
            ),
            id=ha.id,
            name=ha.name,
            version=ha.version,
            isExternalReference=ha.is_external_reference,
            validFrom=ensure_tz_aware(ha.valid_from),
            validTo=ensure_tz_aware(ha.valid_to),
            description=ha.description,
            annotations=tuple(
                [JsonAnnotation.from_model(a) for a in ha.annotations]
            ),
            linkedHierarchy=href,
            linkedObject=ha.component_ref,
            contextObject=ha.context_ref,
            links=_self_link(ha.structure_url) + ((lnk,) if lnk else ()),
        )


class JsonHierarchyMessage(Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for /hierarchy queries."""

    data: JsonHierarchies

    def to_model(self) -> Hierarchy:
        """Returns the requested hierarchy."""
        return self.data.to_model()[0]


class JsonHierarchiesMessage(Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for /hierarchy queries."""

    data: JsonHierarchies

    def to_model(self) -> Sequence[Hierarchy]:
        """Returns the requested hierarchy."""
        return self.data.to_model()


class JsonHierarchyAssociations(Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for hierarchy associations."""

    codelists: Sequence[JsonCodelist] = ()
    hierarchies: Sequence[JsonHierarchy] = ()
    hierarchyAssociations: Sequence[JsonHierarchyAssociation] = ()

    def to_model(self) -> Sequence[HierarchyAssociation]:
        """Returns the requested hierarchy associations."""
        codelists = [cl.to_model() for cl in self.codelists]
        return [
            ha.to_model(self.hierarchies, codelists)
            for ha in self.hierarchyAssociations
        ]


class JsonHierarchyAssociationMessage(Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for hierarchy associations messages."""

    data: JsonHierarchyAssociations

    def to_model(self) -> Sequence[HierarchyAssociation]:
        """Returns the requested hierarchy associations."""
        return self.data.to_model()
