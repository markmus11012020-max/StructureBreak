import httpx
import respx
from structurebreak_api import market_routes


@respx.mock
async def test_ticker_proxy() -> None:
    respx.get("https://fapi.binance.com/fapi/v1/ticker/24hr").mock(
        return_value=httpx.Response(
            200,
            json={
                "symbol": "BTCUSDT",
                "lastPrice": "90000.5",
                "priceChangePercent": "1.25",
                "highPrice": "91000",
                "lowPrice": "88000",
                "volume": "12345",
                "quoteVolume": "1110000000",
            },
        )
    )
    market_routes._cache.clear()
    result = await market_routes.ticker("BTCUSDT")
    assert result.last_price == 90000.5
    assert result.change_pct == 1.25


@respx.mock
async def test_klines_proxy() -> None:
    respx.get("https://fapi.binance.com/fapi/v1/klines").mock(
        return_value=httpx.Response(
            200,
            json=[
                [1704067200000, "100", "110", "90", "105", "1000"],
                [1704070800000, "105", "115", "100", "112", "900"],
            ],
        )
    )
    market_routes._cache.clear()
    candles = await market_routes.klines("BTCUSDT", "1h", 10)
    assert len(candles) == 2
    assert candles[0].close == 105
    assert candles[1].high == 115
