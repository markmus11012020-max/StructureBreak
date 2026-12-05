# Runbook: доступ к серверу

## Сервер

| Параметр | Значение |
|---|---|
| IP | `38.180.147.17` |
| Домен | `aillix.tech` |
| DNS | `A @ → 38.180.147.17`, `A www → 38.180.147.17` |
| NS | `ns1.reg.ru`, `ns2.reg.ru` |
| ОС | Ubuntu 22.04.5 LTS |
| Провайдер | выбранный японский VPS (Tokyo) |
| Каталог проекта | `/opt/structurebreak` |
| Публичный вход | `https://aillix.tech` |

Ubuntu 22.04 оставлен на хосте, потому что приложение работает в Docker-контейнерах
на Python 3.12. Обновление хоста до 24.04 — отдельная задача, не блокирует деплой.

## SSH-пользователи

| Пользователь | Назначение | Права |
|---|---|---|
| `deploy` | основной пользователь для деплоя | sudo без пароля |
| `root` | аварийный доступ | только по SSH-ключу |

Пароль SSH после проверки ключа отключён. Вход только по ключу.
`root` — только по ключу (`PermitRootLogin prohibit-password`), `deploy` — sudo без пароля.
В `/etc/ssh/sshd_config.d/00-structurebreak.conf` зафиксированы:
`PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PubkeyAuthentication yes`,
`PermitRootLogin prohibit-password`. Файл начинается с `00-`, чтобы его значения
имели приоритет над `50-cloud-init.conf`.

## Ключ

Локальный приватный ключ:

```text
C:\Users\Honor\.ssh\structurebreak_open
```

Публичный ключ:

```text
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIInh4AcW1BSTPNCgI9uucvnmB3kdYwRiQsvl+ayOW7yX structurebreak-deploy
```

Fingerprint:

```text
SHA256:O0vlso7zPIgSlWlO6CK3mzz13yuI31DHPnLtLVG2gh8
```

Ключ без passphrase — только для автоматизации. Приватный файл хранится
локально и не попадает в репозиторий.

Ключ добавлен в:

- `/root/.ssh/authorized_keys`
- `/home/deploy/.ssh/authorized_keys`

## Подключение

Основной пользователь:

```bash
ssh -i C:\Users\Honor\.ssh\structurebreak_open deploy@38.180.147.17
```

Аварийный root:

```bash
ssh -i C:\Users\Honor\.ssh\structurebreak_open root@38.180.147.17
```

С локальным SSH-конфигом:

```bash
ssh structurebreak
ssh structurebreak-root
```

## Как добавить новый ключ

1. Сгенерировать ключ:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/new_key -C "new deploy key"
```

2. Добавить публичный ключ на сервер:

```bash
ssh structurebreak "echo 'ssh-ed25519 ... new deploy key' >> ~/.ssh/authorized_keys"
```

3. Проверить вход новым ключом **до** удаления старого.

Не отключайте старый ключ, пока новый не проверен.

## Что нельзя делать

- Не коммитить `.env`, пароли и приватные ключи.
- Не менять `SECRETS_ENCRYPTION_KEY` после подключения Binance-ключей — иначе
  зашифрованные API-секреты не расшифруются.
- Не открывать PostgreSQL (5432) и Valkey (6379) наружу.
- Не включать password authentication в SSH.

## Будущие правки

```bash
ssh structurebreak
cd /opt/structurebreak
git pull
docker compose build
docker compose up -d
docker compose logs -f api
```

Перед обновлением:

```bash
docker compose exec db pg_dump -U structurebreak structurebreak > backup.sql
```

Проверить:

```bash
curl -sS https://aillix.tech/health
```
