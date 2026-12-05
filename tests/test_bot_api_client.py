import httpx
import respx
from structurebreak_notifier.api_client import BotAPIClient


@respx.mock
async def test_health_and_kill_switch() -> None:
    respx.get("http://bot-api/health").mock(
        return_value=httpx.Response(200, json={"status": "ok"})
    )
    respx.post("http://bot-api/api/v1/kill-switch").mock(
        return_value=httpx.Response(200, json={"status": "accepted"})
    )
    client = BotAPIClient("http://bot-api")
    assert (await client.health())["status"] == "ok"
    result = await client.kill_switch("pause_new_entries")
    assert result["status"] == "accepted"
