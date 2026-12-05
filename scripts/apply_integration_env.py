from __future__ import annotations

import os
import secrets
import shutil
from datetime import datetime, timezone
from pathlib import Path

ENV_PATH = Path("/opt/structurebreak/.env")
SOURCE_PATH = Path("/tmp/sb_integration.env")
ALLOWED_KEYS = {
    "LLM_PRIMARY_API_KEY",
    "LLM_PRIMARY_BASE_URL",
    "LLM_PRIMARY_MODEL",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_ADMIN_ID",
}


def parse_lines(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value
    return values


def main() -> None:
    if not ENV_PATH.exists():
        raise SystemExit(f"{ENV_PATH} not found")
    if not SOURCE_PATH.exists():
        raise SystemExit(f"{SOURCE_PATH} not found")

    incoming = parse_lines(SOURCE_PATH.read_text(encoding="utf-8"))
    updates: dict[str, str] = {}
    for key, value in incoming.items():
        if key not in ALLOWED_KEYS:
            continue
        if key == "TELEGRAM_ADMIN_ID" and (not value.strip() or value.strip() == "0"):
            continue
        if key != "TELEGRAM_ADMIN_ID" and not value.strip():
            continue
        if "CHANGE_ME" in value:
            continue
        updates[key] = value

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")  # noqa: UP017
    backup = ENV_PATH.with_name(f".env.bak.{timestamp}")
    shutil.copy2(ENV_PATH, backup)
    os.chmod(backup, 0o600)

    lines = ENV_PATH.read_text(encoding="utf-8").splitlines()
    seen: set[str] = set()
    output: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in updates:
                output.append(f"{key}={updates[key]}")
                seen.add(key)
                continue
        output.append(line)

    for key, value in updates.items():
        if key not in seen:
            output.append(f"{key}={value}")

    values = parse_lines("\n".join(output))
    if not values.get("BOT_API_TOKEN"):
        output.append(f"BOT_API_TOKEN={secrets.token_hex(32)}")

    ENV_PATH.write_text("\n".join(output) + "\n", encoding="utf-8")
    os.chmod(ENV_PATH, 0o600)
    SOURCE_PATH.unlink(missing_ok=True)

    final = parse_lines(ENV_PATH.read_text(encoding="utf-8"))
    print("updated_keys=" + ",".join(sorted(updates)))
    print("backup=" + backup.name)
    print("llm_key_set=" + str(bool(final.get("LLM_PRIMARY_API_KEY"))))
    print("telegram_token_set=" + str(bool(final.get("TELEGRAM_BOT_TOKEN"))))
    print("telegram_admin_id=" + str(final.get("TELEGRAM_ADMIN_ID", "0")))
    print("bot_api_token_set=" + str(bool(final.get("BOT_API_TOKEN"))))


if __name__ == "__main__":
    main()
