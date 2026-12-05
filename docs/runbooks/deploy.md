# Runbook: деплой на сервер

## Предварительные условия

- DNS `aillix.tech` и `www` указывают на IP сервера.
- Порты 22, 80, 443 открыты.
- SSH-ключ `structurebreak_deploy` добавлен.
- На сервере установлены Docker, Compose, git, UFW, fail2ban.

## Первый деплой

```bash
ssh structurebreak

sudo mkdir -p /opt/structurebreak
sudo chown deploy:deploy /opt/structurebreak
git clone https://github.com/markmus11012020-max/StructureBreak.git /opt/structurebreak
cd /opt/structurebreak

cp .env.example .env
```

В `.env` на сервере:

- `APP_ENV=production`
- `SESSION_COOKIE_SECURE=true`
- `ALLOW_PUBLIC_REGISTRATION=true` только до создания первого аккаунта
- `DOMAIN=aillix.tech`
- `ACME_EMAIL=...`
- `POSTGRES_PASSWORD=...` (сгенерировать)
- `DATABASE_URL=postgresql+asyncpg://structurebreak:<пароль>@db:5432/structurebreak`
- `JWT_SECRET=...` (сгенерировать)
- `SECRETS_ENCRYPTION_KEY=...` (Fernet key, сгенерировать и сохранить)
- `BINANCE_API_KEY` / `BINANCE_API_SECRET` оставить пустыми
- `TELEGRAM_BOT_TOKEN` / `VK_GROUP_TOKEN` заполнить позже

Генерация секретов:

```bash
openssl rand -hex 32
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Запуск:

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f caddy
curl -I https://aillix.tech
```

## Первый аккаунт

1. Открыть `https://aillix.tech`.
2. Зарегистрировать owner.
3. Подключить Binance API-ключ (testnet) или пропустить.
4. После создания аккаунта поставить `ALLOW_PUBLIC_REGISTRATION=false` в `.env`.
5. Перезапустить API:

```bash
docker compose up -d api
```

## Бэкапы

- PostgreSQL: ежедневный `pg_dump` в S3-совместимое хранилище.
- `.env` и `SECRETS_ENCRYPTION_KEY`: хранить в менеджере секретов.
- Проверять восстановление раз в месяц.

## Обновление

```bash
cd /opt/structurebreak
git pull
docker compose build
docker compose up -d
docker compose logs -f api
```

## Откат

```bash
git log --oneline
git checkout <previous-commit>
docker compose up -d --build
```

## Диагностика

```bash
docker compose ps
docker compose logs --tail=200 api
docker compose logs --tail=100 caddy
curl -sS https://aillix.tech/health
ss -tulpn
```
