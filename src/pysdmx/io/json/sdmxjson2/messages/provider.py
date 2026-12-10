"""Collection of SDMX-JSON schemas for organisations."""

from collections import defaultdict
from typing import Dict, Sequence, Set

from msgspec import Struct

from pysdmx.io.json.sdmxjson2.messages.core import (
    ItemSchemeType,
    JsonAnnotation,
    _self_link,
    _self_link_href,
    tuple_contacts,
)
from pysdmx.io.json.sdmxjson2.messages.mpa import (
    JsonMetadataProvisionAgreement,
)
from pysdmx.io.json.sdmxjson2.messages.pa import JsonProvisionAgreement
from pysdmx.model import (
    Agency,
    DataflowRef,
    DataProvider,
    DataProviderScheme,
    MetadataProvider,
    MetadataProviderScheme,
)
from pysdmx.util import ensure_tz_aware, is_final, parse_item_urn, parse_urn


class JsonDataProviderScheme(ItemSchemeType, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for a data provider scheme."""

    dataProviders: Sequence[DataProvider] = ()

    def __get_df_ref(self, ref: str) -> DataflowRef:
        a = parse_urn(ref)
        return DataflowRef(id=a.id, agency=a.agency, version=a.version)

    def to_model(
        self, pas: Sequence[JsonProvisionAgreement]
    ) -> DataProviderScheme:
        """Converts a JsonDataProviderScheme to a list of Organisations."""
        if pas:
            paprs: Dict[str, Set[DataflowRef]] = defaultdict(set)
            for pa in pas:
                if pa.dataflow:
                    df = self.__get_df_ref(pa.dataflow)
                    ref = parse_item_urn(pa.dataProvider)
                    paprs[f"{ref.agency}:{ref.item_id}"].add(df)
            provs = [
                DataProvider(
                    id=p.id,
                    name=p.name,
                    description=p.description,
                    contacts=tuple_contacts(p.contacts),
                    dataflows=tuple(paprs[f"{self.agency}:{p.id}"]),
                    annotations=tuple(
                        [a.to_model() for a in self.annotations]
                    ),
                )
                for p in self.dataProviders
            ]
        else:
            provs = [
                DataProvider(
                    id=p.id,
                    name=p.name,
                    description=p.description,
                    contacts=tuple_contacts(p.contacts),
                    annotations=tuple(
                        [a.to_model() for a in self.annotations]
                    ),
                )
                for p in self.dataProviders
            ]
        return DataProviderScheme(
            agency=self.agency,
            description=self.description,
            items=tuple(provs),
            annotations=tuple([a.to_model() for a in self.annotations]),
            is_external_reference=self.isExternalReference,
            structure_url=_self_link_href(self.links),
            is_final=is_final(self.version),
            is_partial=self.isPartial,
            valid_from=ensure_tz_aware(self.validFrom),
            valid_to=ensure_tz_aware(self.validTo),
        )

    @classmethod
    def from_model(self, dps: DataProviderScheme) -> "JsonDataProviderScheme":
        """Converts a pysdmx data provider scheme to an SDMX-JSON one."""
        return JsonDataProviderScheme(
            id="DATA_PROVIDERS",
            name="DATA_PROVIDERS",
            agency=(
                dps.agency.id if isinstance(dps.agency, Agency) else dps.agency
            ),
            description=dps.description,
            version="1.0",
            dataProviders=dps.items,
            annotations=tuple(
                [JsonAnnotation.from_model(a) for a in dps.annotations]
            ),
            isExternalReference=dps.is_external_reference,
            links=_self_link(dps.structure_url),
            isPartial=dps.is_partial,
            validFrom=ensure_tz_aware(dps.valid_from),
            validTo=ensure_tz_aware(dps.valid_to),
        )


class JsonDataProviderSchemes(Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for the list of data provider schemes."""

    dataProviderSchemes: Sequence[JsonDataProviderScheme]
    provisionAgreements: Sequence[JsonProvisionAgreement] = ()

    def to_model(self) -> Sequence[DataProviderScheme]:
        """Converts a JsonDataProviderSchemes to a list of Organisations."""
        return [
            s.to_model(self.provisionAgreements)
            for s in self.dataProviderSchemes
        ]


class JsonProviderMessage(Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for /dataproviderscheme queries."""

    data: JsonDataProviderSchemes

    def to_model(self) -> Sequence[DataProviderScheme]:
        """Returns the requested list of data provider schemes."""
        return self.data.to_model()


class JsonMetadataProviderScheme(
    ItemSchemeType, frozen=True, omit_defaults=True
):
    """SDMX-JSON payload for a metadata provider scheme."""

    metadataProviders: Sequence[MetadataProvider] = ()

    def __get_df_ref(self, ref: str) -> DataflowRef:
        a = parse_urn(ref)
        return DataflowRef(id=a.id, agency=a.agency, version=a.version)

    def to_model(
        self, pas: Sequence[JsonMetadataProvisionAgreement]
    ) -> MetadataProviderScheme:
        """Converts a JsonMetadataProviderScheme to a pysdmx one."""
        if pas:
            paprs: Dict[str, Set[DataflowRef]] = defaultdict(set)
            for pa in pas:
                if pa.metadataflow:
                    df = self.__get_df_ref(pa.metadataflow)
                    ref = parse_item_urn(pa.metadataProvider)
                    paprs[f"{ref.agency}:{ref.item_id}"].add(df)
            provs = [
                MetadataProvider(
                    id=p.id,
                    name=p.name,
                    description=p.description,
                    contacts=tuple_contacts(p.contacts),
                    dataflows=tuple(paprs[f"{self.agency}:{p.id}"]),
                    annotations=tuple(
                        [a.to_model() for a in self.annotations]
                    ),
                )
                for p in self.metadataProviders
            ]
        else:
            provs = [
                MetadataProvider(
                    id=p.id,
                    name=p.name,
                    description=p.description,
                    contacts=tuple_contacts(p.contacts),
                    annotations=tuple(
                        [a.to_model() for a in self.annotations]
                    ),
                )
                for p in self.metadataProviders
            ]
        return MetadataProviderScheme(
            agency=self.agency,
            description=self.description,
            items=tuple(provs),
            annotations=tuple([a.to_model() for a in self.annotations]),
            is_external_reference=self.isExternalReference,
            structure_url=_self_link_href(self.links),
            is_final=is_final(self.version),
            is_partial=self.isPartial,
            valid_from=ensure_tz_aware(self.validFrom),
            valid_to=ensure_tz_aware(self.validTo),
        )

    @classmethod
    def from_model(
        self, dps: MetadataProviderScheme
    ) -> "JsonMetadataProviderScheme":
        """Converts a pysdmx metadata provider scheme to an SDMX-JSON one."""
        return JsonMetadataProviderScheme(
            id="METADATA_PROVIDERS",
            name="METADATA_PROVIDERS",
            agency=(
                dps.agency.id if isinstance(dps.agency, Agency) else dps.agency
            ),
            description=dps.description,
            version="1.0",
            metadataProviders=dps.items,
            annotations=tuple(
                [JsonAnnotation.from_model(a) for a in dps.annotations]
            ),
            isExternalReference=dps.is_external_reference,
            links=_self_link(dps.structure_url),
            isPartial=dps.is_partial,
            validFrom=ensure_tz_aware(dps.valid_from),
            validTo=ensure_tz_aware(dps.valid_to),
        )


class JsonMetadataProviderSchemes(Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for the list of metadata provider schemes."""

    metadataProviderSchemes: Sequence[JsonMetadataProviderScheme]
    metadataProvisionAgreements: Sequence[JsonMetadataProvisionAgreement] = ()

    def to_model(self) -> Sequence[MetadataProviderScheme]:
        """Converts a JsonMetadataProviderSchemes to the pysdmx model."""
        return [
            s.to_model(self.metadataProvisionAgreements)
            for s in self.metadataProviderSchemes
        ]


class JsonMetadataProviderMessage(Struct, frozen=True, omit_defaults=True):
    """SDMX-JSON payload for /metadataproviderscheme queries."""

    data: JsonMetadataProviderSchemes

    def to_model(self) -> Sequence[MetadataProviderScheme]:
        """Returns the requested list of metadata provider schemes."""
        return self.data.to_model()
