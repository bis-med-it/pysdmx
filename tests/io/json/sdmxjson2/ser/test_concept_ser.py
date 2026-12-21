from datetime import datetime, timedelta, timezone

import msgspec
import pytest

from pysdmx import errors
from pysdmx.io.json.sdmxjson2.messages.concept import JsonConcept
from pysdmx.model import Code, Codelist, Concept, DataType, Facets


@pytest.fixture
def concept():
    return Concept(
        "RATING",
        name="Rating",
        description="Description",
        dtype=DataType.SHORT,
        facets=Facets(min_value=0, max_value=9),
    )


@pytest.fixture
def concept_no_representation():
    return Concept("RATING", name="Rating", description="Description")


@pytest.fixture
def concept_coded_representation():
    code = Code("0")
    cl = Codelist("CL_A", agency="ZZ", version="1.0", items=[code])
    return Concept(
        "RATING",
        name="Rating",
        description="Description",
        codes=cl,
        dtype=DataType.SHORT,
        facets=Facets(min_value=0, max_value=9),
    )


@pytest.fixture
def concept_coded_enum_ref():
    return Concept(
        "RATING",
        name="Rating",
        description="Description",
        enum_ref="urn:sdmx:org.sdmx.infomodel.codelist.Codelist=ZZ:CL_A(1.0)",
        dtype=DataType.SHORT,
        facets=Facets(min_value=0, max_value=9),
    )


@pytest.fixture
def concept_no_name():
    return Concept("RATING")


def test_concept_no_repr(concept_no_representation: Concept):
    sjson = JsonConcept.from_model(concept_no_representation)

    assert sjson.id == concept_no_representation.id
    assert sjson.name == concept_no_representation.name
    assert sjson.description == concept_no_representation.description
    assert len(sjson.annotations) == 0
    assert sjson.coreRepresentation is None
    assert sjson.parent is None
    assert sjson.isoConceptReference is None


def test_concept_repr(concept: Concept):
    sjson = JsonConcept.from_model(concept)

    assert sjson.coreRepresentation is not None
    assert sjson.coreRepresentation.format.dataType == "Short"
    assert sjson.coreRepresentation.format.minValue == 0
    assert sjson.coreRepresentation.format.maxValue == 9


def test_concept_enum_ref(concept_coded_enum_ref: Concept):
    sjson = JsonConcept.from_model(concept_coded_enum_ref)

    assert sjson.coreRepresentation is not None
    assert sjson.coreRepresentation.enumerationFormat.dataType == "Short"
    assert sjson.coreRepresentation.enumerationFormat.minValue == 0
    assert sjson.coreRepresentation.enumerationFormat.maxValue == 9
    assert (
        sjson.coreRepresentation.enumeration == concept_coded_enum_ref.enum_ref
    )


def test_concept_coded(concept_coded_representation: Concept):
    sjson = JsonConcept.from_model(concept_coded_representation)
    expected_cl = (
        "urn:sdmx:org.sdmx.infomodel.codelist."
        f"{concept_coded_representation.codes.short_urn}"
    )

    assert sjson.coreRepresentation is not None
    assert sjson.coreRepresentation.enumeration == expected_cl
    assert sjson.coreRepresentation.enumerationFormat.dataType == "Short"
    assert sjson.coreRepresentation.enumerationFormat.minValue == 0
    assert sjson.coreRepresentation.enumerationFormat.maxValue == 9


def test_concept_no_name(concept_no_name):
    with pytest.raises(errors.Invalid, match="must have a name"):
        JsonConcept.from_model(concept_no_name)


def test_concept_time_facets_not_datetimes():
    facets = Facets(start_time="1950", end_time="2000-Q1")
    concept = Concept("TP", name="Time", dtype=DataType.YEAR, facets=facets)

    sjson = JsonConcept.from_model(concept)

    assert sjson.coreRepresentation.format.startTime == "1950"
    assert sjson.coreRepresentation.format.endTime == "2000-Q1"
    out = msgspec.json.decode(msgspec.json.encode(sjson), type=JsonConcept)
    assert out.to_model([]).facets == facets


def test_concept_time_facets_datetimes():
    facets = Facets(
        start_time=datetime(2000, 1, 1),
        end_time=datetime(2020, 12, 31, tzinfo=timezone(timedelta(hours=1))),
    )
    concept = Concept("TP", name="Time", dtype=DataType.DATE, facets=facets)

    sjson = JsonConcept.from_model(concept)

    assert sjson.coreRepresentation.format.startTime == "2000-01-01T00:00:00Z"
    assert (
        sjson.coreRepresentation.format.endTime == "2020-12-31T00:00:00+01:00"
    )


@pytest.mark.parametrize(
    "facets",
    [Facets(time_interval="P1M"), Facets(interval=0), Facets(min_value=0)],
)
def test_concept_facets_are_read_back(facets):
    concept = Concept("C", name="C", dtype=DataType.STRING, facets=facets)

    sjson = JsonConcept.from_model(concept)

    out = msgspec.json.decode(msgspec.json.encode(sjson), type=JsonConcept)
    assert out.to_model([]).facets == facets
