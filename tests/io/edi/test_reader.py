import re
from datetime import datetime, timezone
from pathlib import Path

import httpx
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
    monthly = prices[prices["SERIES_KEY"] == "M.BE.PROD.GN.NS"]
    # A line break splits 99.20 in the message
    assert monthly["OBS_VALUE"].tolist() == [
        "99.10",
        "98.10",
        "98.40",
        "99.50",
        "100.00",
        "99.20",
        "99.80",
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


def test_read_chapter_13_2():
    (ds,) = read_sdmx(SAMPLES / "ch13_attributes.edi").data

    # No attribute is for a series or period with data, so each one adds
    # a row after the 17 observations
    assert len(ds.data) == 21
    attributes = ["TITLE", "UNIT", "UNIT_MULT", "COLLECTION", "OBS_COM"]
    assert ds.data.iloc[:17][attributes].isna().values.all()
    added = ds.data.iloc[17:][["SERIES_KEY", "TIME_PERIOD", *attributes]]
    comment = "Test virtual observation comment"
    assert added.fillna("-").values.tolist() == [
        # A sibling group, without the frequency
        [".BE.N.1.379.3", "-", "Test virtual title", "BEF", "6", "-", "-"],
        ["M.BE.S.2.379.3", "-", "-", "-", "-", "2", "-"],
        ["M.BE.N.2.379.2", "-", "-", "-", "-", "C", "-"],
        ["M.BE.N.4.379.3", "1997-05", "-", "-", "-", "-", comment],
    ]


def test_time_formats():
    message = read_sdmx(
        _interchange(
            _message(
                # 710 is a dimension value here, not a time format
                "ARR++A:710:1995:602:1:A'"
                # Nor 847130:616 (a product code, not a week)
                "ARR++A:847130:616:X:2020:602:1:A'"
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
                # A range whose first slot is empty
                "ARR++M:E:199201199203:710+2:A+3:A'"
            )
        )
    )

    data = message.data[0].data
    periods = data.groupby("SERIES_KEY", sort=False)["TIME_PERIOD"]
    assert periods.apply(list).to_dict() == {
        "A.710": ["1995"],
        "A.847130.616.X": ["2020"],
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
        "M.E": ["1992-02", "1992-03"],
    }
    monthly = data[data["SERIES_KEY"] == "M.R"]
    assert monthly["OBS_VALUE"].tolist() == ["-1.5", "NaN", "2"]
    assert monthly["OBS_STATUS"].tolist() == ["A", "H", "A"]


def test_nsi_daily_layout():
    (ds,) = read_sdmx(SAMPLES / "nbb_feb.edi").data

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


def test_read_bis(respx_mock):
    message = read_sdmx(SAMPLES / "bis_br.edi")

    (ds,) = message.data
    assert ds.short_urn == "DataStructure=BIS:BIS_CBPOL(~)"
    assert ds.attributes == {"UNIT_MEASURE": "368", "UNIT_MULT": "0"}
    observations = ["SERIES_KEY", "TIME_PERIOD", "OBS_VALUE", "OBS_STATUS"]
    assert ds.data[[*observations, "OBS_CONF"]].values.tolist() == [
        ["M.BR", "2026-10", "13.75", "A", "F"],
        ["M.BR", "2026-11", "13.75", "A", "F"],
    ]
    series = ds.data.drop(columns=[*observations, "OBS_CONF"])
    first, second = series.to_dict("records")
    # The attributes of the series are on each of its rows
    assert first == second
    assert first["DECIMALS"] == "4"
    assert first["SOURCE_REF"] == "Central Bank of Brazil"
    assert first["TITLE"] == (
        " Central bank policy rates - Brazil - Monthly - End of period"
    )
    # Its components are joined, and the released ":" are kept
    assert first["COMPILATION"] == (
        "From 5 Mar 1999 onwards Central Bank target, money market (SELIC) "
        "overnight rate; from 1 Jul 1996 to 4 Mar 1999: Central Bank "
        "official rediscount rate; from 4 Jun 1986 to 30 Jun 1996: official "
        "market intervention rate, representative rate."
    )
    # Two FTX segments, joined, and ISO 8859-1 characters that are not
    # UTF-8
    assert first["SUPP_INFO_BREAKS"] == (
        "This rate can be considered the official policy rate as from 5 Mar "
        "1999. From Jul 1996 to 4 Mar 1999, the TBC rate (basic interest "
        "rate) was used; from Mar 1999 onwards, the TARGET for the SELIC rate "
        "was used, which defines a threshold for the open market operations. "
        "The SELIC rate is a daily interest rate for overnight interbank "
        "loans collateralised by government bonds (overnight federal funds) "
        "registered and traded at the SELIC (Sistema Especial de Liquidação "
        "e Custódia - Special System for Settlement and Custody)."
    )

    # The text in chunks that end with a release character, so that
    # each one is apart from the character it releases, as UNA is split
    text = (SAMPLES / "bis_br.edi").read_text(encoding="latin-1")
    _, (read,) = read_stream(re.split(r"(?<=\?)", text))
    pd.testing.assert_frame_equal(read.data, ds.data)

    # As from BIS, which says that its SDMX-EDI is UTF-8
    url = "https://bis.example/api/v1/data/WS_CBPOL/M.BR?format=sdmx-edi"
    respx_mock.get(url).mock(
        return_value=httpx.Response(
            200,
            content=(SAMPLES / "bis_br.edi").read_bytes(),
            headers={"Content-Type": "text/plain;charset=UTF-8"},
        )
    )
    (from_url,) = read_sdmx(url).data
    pd.testing.assert_frame_equal(from_url.data, ds.data)


def test_read_unicef_groups():
    (ds,) = read_sdmx(SAMPLES / "unicef.edi").data

    # The groups leave the values of two or three dimensions empty, and
    # each of them is sent several times, the country groups with the
    # same empty values
    assert len(ds.data) == 14
    assert set(ds.data["DATA_SOURCE"]) == {"UN_IGME"}
    assert set(ds.data["UNIT_MEASURE"]) == {"D_PER_1000_B"}
    bounds = ds.data.set_index(["SERIES_KEY", "TIME_PERIOD"])["LOWER_BOUND"]
    assert bounds["AFG.CME_MRY0T4._T._T", "2023"] == "42.017225586058"


def test_delete_message():
    message = read_sdmx(
        _interchange(
            _message(
                "ARR++M:BE:X:199201:610'"
                "ARR++M:BE:X:199203199204:710'"
                "ARR++M:BE:Y'"
                "ARR++:BE:Z'"
                "FNS+Attributes:10'REL+Z01+4'ARR+3+M:BE:Y'IDE+Z11+TITLE'",
                sts="6",
            ),
            _message(
                "ARR+0'FNS+Attributes:10'REL+Z01+1'ARR+0'IDE+Z11+NOTE'",
                sts="6",
            ),
        )
    )

    deletions, data_set = message.data
    assert deletions.action == ActionType.Delete
    columns = ["SERIES_KEY", "TIME_PERIOD", "TITLE"]
    assert deletions.data.columns.tolist() == columns
    assert deletions.data.fillna("-").values.tolist() == [
        ["M.BE.X", "1992-01", "-"],
        ["M.BE.X", "1992-03", "-"],
        ["M.BE.X", "1992-04", "-"],
        # The series and its title
        ["M.BE.Y", "-", ""],
        [".BE.Z", "-", "-"],
    ]
    assert data_set.action == ActionType.Delete
    assert data_set.data.empty
    assert data_set.attributes == {"NOTE": ""}


@pytest.mark.parametrize(
    ("arr", "match"),
    [
        ("ARR++M:BE:X:199201199203:710:1:A+2:A'", "3 periods"),
        (
            "ARR++D:BE:X:2026022620260301:711:1:A+2:A+3:A+4:A+5:A+6:A+7:A'",
            "2026-02-29",
        ),
        ("ARR++M:BE:X:199213:610:1:A'", "199213"),
        ("ARR++M:BE:X:19951:610:1:A'", "M:BE:X:19951:610:1:A"),
    ],
    ids=[
        "short range",
        "value on a day a month lacks",
        "invalid period",
        "period of another length",
    ],
)
def test_invalid_ranges(arr, match):
    with pytest.raises(Invalid, match=match):
        read_sdmx(_interchange(_message(arr)))


@pytest.mark.parametrize(
    ("text", "match"),
    [
        (_interchange(_message("ARR++M:BE:X:199201:610:1:A'"))[:-5], "UNZ"),
        ("UNBALANCED_trade.csv", "Cannot parse input as SDMX"),
    ],
    ids=["cut short", "not SDMX-EDI"],
)
def test_text_that_is_not_a_whole_interchange(text, match):
    with pytest.raises(Invalid, match=match):
        read_sdmx(text)


def test_structure_messages_are_not_supported():
    with pytest.raises(NotImplemented, match="BGM\\+73"):
        read_sdmx(_interchange(_message("", bgm="73")))
