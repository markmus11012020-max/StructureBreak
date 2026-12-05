from structurebreak_data.binance_vision import (
    KLINES_COLUMNS,
    monthly_url,
    parse_funding_csv,
    parse_klines_csv,
)

CSV_WITH_HEADER = """open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore
1704067200000,42000,42100,41900,42050,10.5,1704070799999,441525,42,5.25,220762.5,0
"""


def test_parse_klines_with_header() -> None:
    frame = parse_klines_csv(CSV_WITH_HEADER)
    assert len(frame) == 1
    assert list(frame.columns) == [
        "timestamp",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "quote_volume",
        "trades",
        "taker_buy_base",
        "taker_buy_quote",
    ]
    assert frame.iloc[0]["close"] == 42050


def test_parse_klines_without_header() -> None:
    csv = "1704067200000,42000,42100,41900,42050,10.5,1704070799999,441525,42,5.25,220762.5,0\n"
    frame = parse_klines_csv(csv)
    assert len(frame) == 1
    assert len(frame.columns) == 10


def test_monthly_url() -> None:
    url = monthly_url("btcusdt", "1m", 2025, 1)
    assert "BTCUSDT-1m-2025-01.zip" in url
    assert "data/futures/um/monthly/klines/BTCUSDT/1m" in url
    assert len(KLINES_COLUMNS) == 12


def test_parse_funding_csv() -> None:
    csv = "calc_time,funding_interval_hours,last_funding_rate\n1704067200000,8,0.00037409\n"
    frame = parse_funding_csv(csv)
    assert len(frame) == 1
    assert list(frame.columns) == ["timestamp", "funding_interval_hours", "funding_rate"]
    assert frame.iloc[0]["funding_rate"] == 0.00037409
    assert frame.iloc[0]["funding_interval_hours"] == 8
