import pandas as pd
import pytest

from pysdmx.errors import Invalid
from pysdmx.io.pd import PandasDataset
from pysdmx.model import Component, Components, Concept, Role, Schema


def test_short_urn_schema():
    dataset = PandasDataset(
        data=pd.DataFrame(),
        structure=Schema(
            context="datastructure",
            agency="BIS",
            id="BIS_DER",
            version="1.0",
            components=[],
        ),
    )

    short_urn = dataset.short_urn
    structure_ref, unique_id = short_urn.split("=", maxsplit=1)
    assert structure_ref == "DataStructure"
    assert unique_id == "BIS:BIS_DER(1.0)"


def _schema(*dimensions):
    return Schema(
        context="datastructure",
        agency="TEST",
        id="TEST",
        version="1.0",
        components=Components(
            [
                Component(
                    d, required=True, role=Role.DIMENSION, concept=Concept(d)
                )
                for d in dimensions
            ]
        ),
    )


def test_series_key_is_split_into_dimensions():
    data = pd.DataFrame({"SERIES_KEY": ["A.ESP.X"], "TIME_PERIOD": ["2024"]})
    dataset = PandasDataset(structure="DataStructure=TEST:TEST(~)", data=data)

    # The value of FREQ is the first of the key, as in SDMX-EDI
    dataset.structure = _schema("REF_AREA", "FREQ", "MEASURE", "TIME_PERIOD")

    assert dataset.data.columns.tolist() == [
        "REF_AREA",
        "FREQ",
        "MEASURE",
        "TIME_PERIOD",
    ]
    assert dataset.data.values.tolist() == [["ESP", "A", "X", "2024"]]

    # Without FREQ, the values are in the order of the dimensions
    without_freq = PandasDataset(
        structure=_schema("REF_AREA", "MEASURE"),
        data=pd.DataFrame({"SERIES_KEY": ["ESP.X"]}),
    )
    assert without_freq.data.values.tolist() == [["ESP", "X"]]

    # With the columns of the dimensions, SERIES_KEY is left as it is
    with_dimensions = PandasDataset(
        structure=_schema("REF_AREA", "FREQ", "MEASURE"),
        data=pd.DataFrame({"SERIES_KEY": ["A.ESP.X"], "REF_AREA": ["ESP"]}),
    )
    assert with_dimensions.data.columns.tolist() == ["SERIES_KEY", "REF_AREA"]

    with pytest.raises(Invalid, match="SERIES_KEY A.ESP"):
        PandasDataset(
            structure=_schema("REF_AREA", "FREQ", "MEASURE"),
            data=pd.DataFrame({"SERIES_KEY": ["A.ESP"]}),
        )
