import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from pysdmx.errors import Invalid, NotImplemented
from pysdmx.io import read_sdmx
from pysdmx.io.edi import read_stream
from pysdmx.model.dataset import ActionType

SAMPLES = Path(__file__).parent / "samples"


def _message(body: str, bgm: str = "74", sts: str = "7") -> str:
    return (
        f"UNH+M1+GESMES:2:1:E6'BGM+{bgm}'NAD+Z02+T'NAD+MR+R'NAD+MS+S'"
        f"IDE+10+Test'DSI+T'STS+3+{sts}'DTM+242:202612101200:203'IDE+5+KF'"
        f"GIS+AR3'GIS+1:::-'{body}UNT+1+M1'"
    )


def _interchange(*messages: str) -> str:
    # Without UNA, so the default service characters apply
    return (
        "UNB+UNOC:3+S+R+261210:1200+IREF1++SDMX-EDI'"
        + "".join(messages)
        + "UNZ+1+IREF1'"
    )


def test_read_chapter_13_1():
    message = read_sdmx(SAMPLES / "ch13_data.edi")

    header = message.header
    assert header.id == "IREF000001"
    assert header.test is True
    assert header.sender.id == "BE2"
    assert header.receiver[0].id == "4F0"
    assert header.prepared == datetime(1997, 6, 13, 8, 0, tzinfo=timezone.utc)
    assert [ds.short_urn for ds in message.data] == [
        "DataStructure=ECB:PRICES_TEST_DATA(~)",
        "DataStructure=ECB:INT_RATES_KF(~)",
    ]
    assert {ds.action for ds in message.data} == {ActionType.Replace}

    prices = message.data[0].data
    assert len(prices) == 45
    columns = ["SERIES_KEY", "TIME_PERIOD", "OBS_VALUE", "OBS_STATUS"]
    assert prices.iloc[0][columns].tolist() == [
        "M.BE.PROD.GN.NS",
        "1995-09",
        "99.10",
        "A",
    ]
    quarterly = prices[prices["SERIES_KEY"] == "Q.BE.PROD.GN.NS"]
    assert quarterly["TIME_PERIOD"].tolist() == ["1995-Q4", "1996-Q1"]
    assert "OBS_CONF" not in prices.columns

    rates = message.data[1].data
    daily = rates[rates["SERIES_KEY"] == "D.BE.IR.MM.THRM"]
    daily = daily.set_index("TIME_PERIOD")
    assert len(daily) == 211
    assert daily.index[0] == "1995-09-01"
    assert daily.index[-1] == "1996-03-29"
    # A Saturday, sent as a missing value with its status
    weekend = daily.loc["1995-09-02", ["OBS_VALUE", "OBS_STATUS"]]
    assert weekend.tolist() == ["NaN", "H"]
    last = daily.loc["1996-03-29", ["OBS_VALUE", "OBS_STATUS", "OBS_CONF"]]
    assert last.tolist() == ["3.33", "F", "C"]


def test_time_formats():
    message = read_sdmx(
        _interchange(
            _message(
                # 710 is a dimension value here, not a time format
                "ARR++A:710:1995:602:1:A'"
                "ARR++S:X:19952:604:1:A'"
                "ARR++Q:X:19953:608:1:A'"
                "ARR++M:X:199511:610:1:A'"
                "ARR++W:X:199252:616:1:A'"
                "ARR++D:X:19951121:102:1:A'"
                "ARR++N:X:199511210850:203:1:A'"
                "ARR++A:R:19951996:702:1:A+2:A'"
                "ARR++S:R:1995219961:704:1:A+2:A'"
                "ARR++Q:R:1995419961:708:1:A+2:A'"
                # A negative value, an empty slot and a missing value
                "ARR++M:R:199511199602:710:-1.5:A++-:H+2:A'"
                "ARR++D:R:1996022719960301:711:1:A+2:A+3:A+4:A'"
                "ARR++W:R:199252199302:716:1:A+2:A+3:A+4:A'"
            )
        )
    )

    data = message.data[0].data
    periods = data.groupby("SERIES_KEY", sort=False)["TIME_PERIOD"]
    assert periods.apply(list).to_dict() == {
        "A.710": ["1995"],
        "S.X": ["1995-S2"],
        "Q.X": ["1995-Q3"],
        "M.X": ["1995-11"],
        "W.X": ["1992-W52"],
        "D.X": ["1995-11-21"],
        "N.X": ["1995-11-21T08:50:00"],
        "A.R": ["1995", "1996"],
        "S.R": ["1995-S2", "1996-S1"],
        "Q.R": ["1995-Q4", "1996-Q1"],
        "M.R": ["1995-11", "1996-01", "1996-02"],
        "D.R": ["1996-02-27", "1996-02-28", "1996-02-29", "1996-03-01"],
        "W.R": ["1992-W52", "1992-W53", "1993-W01", "1993-W02"],
    }
    monthly = data[data["SERIES_KEY"] == "M.R"]
    assert monthly["OBS_VALUE"].tolist() == ["-1.5", "NaN", "2"]
    assert monthly["OBS_STATUS"].tolist() == ["A", "H", "A"]


def test_nsi_daily_layout():
    message = read_sdmx(SAMPLES / "nbb_feb.edi")

    (ds,) = message.data
    assert message.header.test is True
    assert ds.short_urn == "DataStructure=BE2:DSD_EXR(~)"
    # 29 to 31 February are empty slots, as are the weekend days
    assert ds.data["TIME_PERIOD"].tolist() == [
        "2026-02-26",
        "2026-02-27",
        "2026-03-02",
        "2026-03-03",
    ]
    assert ds.data["OBS_VALUE"].tolist() == [
        "0.914",
        "0.9104",
        "0.9117",
        "0.9107",
    ]


def test_read_bis():
    message = read_sdmx(SAMPLES / "bis_br.edi")

    (ds,) = message.data
    assert ds.short_urn == "DataStructure=BIS:BIS_CBPOL(~)"
    observations = ["SERIES_KEY", "TIME_PERIOD", "OBS_VALUE", "OBS_STATUS"]
    assert ds.data[[*observations, "OBS_CONF"]].values.tolist() == [
        ["M.BR", "2026-10", "13.75", "A", "F"],
        ["M.BR", "2026-11", "13.75", "A", "F"],
    ]

    # The text in chunks that end with a release character, so that
    # each one is apart from the character it releases, as UNA is split
    text = (SAMPLES / "bis_br.edi").read_text(encoding="latin-1")
    _, (read,) = read_stream(re.split(r"(?<=\?)", text))
    pd.testing.assert_frame_equal(read.data, ds.data)


def test_delete_message():
    message = read_sdmx(
        _interchange(
            _message(
                "ARR++M:BE:X:199201:610'"
                "ARR++M:BE:X:199203199204:710'"
                "ARR++M:BE:Y'"
                "ARR++:BE:Z'",
                sts="6",
            ),
            _message("ARR+0'", sts="6"),
        )
    )

    deletions, data_set = message.data
    assert deletions.action == ActionType.Delete
    assert deletions.data.columns.tolist() == ["SERIES_KEY", "TIME_PERIOD"]
    assert deletions.data.fillna("").values.tolist() == [
        ["M.BE.X", "1992-01"],
        ["M.BE.X", "1992-03"],
        ["M.BE.X", "1992-04"],
        ["M.BE.Y", ""],
        [".BE.Z", ""],
    ]
    assert data_set.action == ActionType.Delete
    assert data_set.data.empty


@pytest.mark.parametrize(
    ("arr", "match"),
    [
        ("ARR++M:BE:X:199201199203:710:1:A+2:A'", "3 periods"),
        (
            "ARR++D:BE:X:2026022620260301:711:1:A+2:A+3:A+4:A+5:A+6:A+7:A'",
            "2026-02-29",
        ),
        ("ARR++M:BE:X:199213:610:1:A'", "199213"),
    ],
    ids=["short range", "value on a day a month lacks", "invalid period"],
)
def test_invalid_ranges(arr, match):
    with pytest.raises(Invalid, match=match):
        read_sdmx(_interchange(_message(arr)))


def test_structure_messages_are_not_supported():
    with pytest.raises(NotImplemented, match="BGM\\+73"):
        read_sdmx(_interchange(_message("", bgm="73")))
