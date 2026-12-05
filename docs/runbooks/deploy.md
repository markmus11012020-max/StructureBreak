# Runbook: деплой на сервер

## Предварительные условия

- DNS `aillix.tech` и `www` указывают на IP сервера.
- Порты 22, 80, 443 открыты.
- SSH-ключ `structurebreak_deploy` добавлен.
- На сервере установлены Docker, Compose, git, UFW, fail2ban.

## Фактический сервер

- IP: `38.180.147.17`
- Домен: `aillix.tech` (A/AAAA на IP, NS reg.ru)
- ОС: Ubuntu 22.04.5 LTS
- Каталог: `/opt/structurebreak`
- Бэкапы: `/opt/structurebreak-backups`, cron `03:30 UTC`
- Caddy: TLS Let's Encrypt, HTTP/2 + HTTP/3
- UFW: 22, 80, 443; PostgreSQL/Valkey наружу не опубликованы
- fail2ban: jail `sshd`

## Первый деплой

Репозиторий приватный, поэтому первичная заливка выполнена локальным tar/scp.
Для будущих изменений используйте `scripts/sync_to_server.ps1`.

```bash
ssh structurebreak

sudo mkdir -p /opt/structurebreak
sudo chown deploy:deploy /opt/structurebreak
# локально: scp tar + распаковка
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

- PostgreSQL: ежедневный `pg_dump` в `/opt/structurebreak-backups` (cron 03:30 UTC).
- Retention: 14 дней; позже добавить S3-копию.
- `.env` и `SECRETS_ENCRYPTION_KEY`: хранить в менеджере секретов.
- Проверять восстановление раз в месяц.

Ручной запуск:

```bash
ssh structurebreak "/opt/structurebreak/scripts/backup_db.sh"
ls -lah /opt/structurebreak-backups
```

## Обновление

С локальной машины:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/sync_to_server.ps1
```

Или вручную:

```bash
# локально
tar -czf $env:TEMP\structurebreak-src.tgz ...
scp -i $env:USERPROFILE\.ssh\structurebreak_open $env:TEMP\structurebreak-src.tgz deploy@38.180.147.17:/tmp/
ssh structurebreak "tar -xzf /tmp/structurebreak-src.tgz -C /opt/structurebreak && cd /opt/structurebreak && docker compose up -d --build api web"
```

Для `git pull` нужен read-only GitHub deploy key; пока используется tar/scp.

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
