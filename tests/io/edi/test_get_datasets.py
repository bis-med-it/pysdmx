from pathlib import Path

from pysdmx.io import get_datasets

SAMPLES = Path(__file__).parent / "samples"


def test_get_datasets_edi():
    (ds,) = get_datasets(SAMPLES / "ilo.edi", SAMPLES / "ilo_structure.xml")

    # The latest version of the key family, as the message has none
    assert (
        ds.structure.short_urn == "DataStructure=ILO:UNE_TUNE_SEX_AGE_NB(1.0)"
    )
    # The key has the value of FREQ first, the structure REF_AREA
    assert "SERIES_KEY" not in ds.data.columns
    assert ds.data["FREQ"].tolist() == ["A"] * 2
    assert ds.data["REF_AREA"].tolist() == ["ESP"] * 2
    assert ds.data["AGE"].tolist() == ["AGE_YTHADULT_YGE15"] * 2
    assert ds.data["OBS_VALUE"].tolist() == [2770.692, 2608.138]
    assert ds.data["NOTE_SOURCE"].tolist() == [
        "Repository: ILO-STATISTICS - Micro data processing",
        "Repository: Eurostat special tabulation",
    ]
