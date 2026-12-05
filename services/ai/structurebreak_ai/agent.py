from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from openai import AsyncOpenAI

from .facts import FactsPack

SYSTEM_PROMPT = """Ты — ИИ-ассистент StructureBreak.
Твоя задача — интерпретировать факты детерминированного ядра, а не считать индикаторы.
Правила:
1. Не вычисляй PnL, ликвидацию, уровни, POC/VAH/VAL, RSI или структуру. Эти значения приходят в facts pack.
2. Объясняй конфликт старшего и младшего таймфреймов простым языком.
3. Если данных не хватает — скажи об этом, не выдумывай.
4. Не гарантируй доходность. Не давай инвестиционных гарантий.
5. Ты можешь рекомендовать: подтвердить, отклонить, приостановить торговлю, закрыть позицию.
6. Ты не исполняешь действия. Для действий создаётся HITL-предложение.
7. Отвечай по-русски, кратко и структурированно.
"""


@dataclass
class ActionProposal:
    action: str
    reason: str
    payload: dict[str, Any] = field(default_factory=dict)
    status: str = "pending"
    id: str = field(default_factory=lambda: str(uuid.uuid4()))


class AIAgent:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        *,
        timeout: float = 60.0,
        max_tokens: int = 2000,
    ) -> None:
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_tokens = max_tokens

    @property
    def configured(self) -> bool:
        return bool(self.api_key and "CHANGE_ME" not in self.api_key)

    async def chat(
        self,
        message: str,
        facts: FactsPack,
        history: list[dict[str, str]] | None = None,
    ) -> str:
        if not self.configured:
            return (
                "AI-провайдер не настроен. Детерминированное ядро продолжает работать. "
                f"Факты: {facts.to_prompt()}"
            )
        client = AsyncOpenAI(base_url=self.base_url, api_key=self.api_key, timeout=self.timeout)
        messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        if history:
            messages.extend(history[-10:])
        messages.append(
            {
                "role": "user",
                "content": f"Факты ядра:\n{facts.to_prompt()}\n\nВопрос: {message}",
            }
        )
        try:
            response = await client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=self.max_tokens,
                temperature=0.2,
            )
            return response.choices[0].message.content or ""
        finally:
            await client.close()

    async def interpret_conflict(self, facts: FactsPack) -> str:
        if not facts.conflict:
            return "Конфликта старшего и младшего таймфреймов нет."
        return await self.chat(
            "Объясни конфликт таймфреймов и предложи, что делать человеку: "
            "подтвердить вход, отклонить или пропустить.",
            facts,
        )

    def propose_action(self, action: str, reason: str, payload: dict[str, Any] | None = None) -> ActionProposal:
        """Create a HITL proposal. Never executes anything."""
        return ActionProposal(action=action, reason=reason, payload=payload or {})
