from structurebreak_notifier.base import Notification
from structurebreak_notifier.service import NotificationService


class RecordingNotifier:
    def __init__(self, name: str, fail: bool = False) -> None:
        self.name = name
        self.fail = fail
        self.sent: list[Notification] = []

    async def send(self, notification: Notification) -> None:
        if self.fail:
            raise RuntimeError(f"{self.name} unavailable")
        self.sent.append(notification)


async def test_fan_out_does_not_block_on_one_channel() -> None:
    telegram = RecordingNotifier("telegram")
    vk = RecordingNotifier("vk", fail=True)
    service = NotificationService([telegram, vk])
    notification = service.trade_action("entry", "BTCUSDT", "long", 90_000, 0.0)
    errors = await service.send(notification)
    assert len(errors) == 1
    assert len(telegram.sent) == 1
    assert telegram.sent[0].event == "entry"


async def test_dedup_by_notification_key() -> None:
    telegram = RecordingNotifier("telegram")
    service = NotificationService([telegram])
    notification = service.trade_action("take_profit", "BTCUSDT", "long", 92_000, 2.0)
    notification.id = "fixed-id"
    await service.send(notification)
    await service.send(notification)
    assert len(telegram.sent) == 1
