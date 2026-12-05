#!/usr/bin/env bash
set -euo pipefail

cd /opt/structurebreak

if [ -f .env ]; then
  echo ".env already exists; refusing to overwrite"
  exit 1
fi

cp .env.example .env

PG_PASS="$(openssl rand -hex 24)"
JWT_SECRET="$(openssl rand -hex 48)"
FERNET_KEY="$(openssl rand -base64 32 | tr '+/' '-_')"

sed -i "s|^APP_ENV=.*|APP_ENV=production|" .env
sed -i "s|^APP_BASE_URL=.*|APP_BASE_URL=https://aillix.tech|" .env
sed -i "s|^PUBLIC_BASE_URL=.*|PUBLIC_BASE_URL=https://aillix.tech|" .env
sed -i "s|^CORS_ORIGINS=.*|CORS_ORIGINS=https://aillix.tech|" .env
sed -i "s|^SESSION_COOKIE_SECURE=.*|SESSION_COOKIE_SECURE=true|" .env
sed -i "s|^ALLOW_PUBLIC_REGISTRATION=.*|ALLOW_PUBLIC_REGISTRATION=true|" .env
sed -i "s|^DOMAIN=.*|DOMAIN=aillix.tech|" .env
sed -i "s|^ACME_EMAIL=.*|ACME_EMAIL=admin@aillix.tech|" .env
sed -i "s|^BOT_API_BASE_URL=.*|BOT_API_BASE_URL=http://api:8000|" .env

sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=${PG_PASS}|" .env
sed -i "s|^DATABASE_URL=.*|DATABASE_URL=postgresql+asyncpg://structurebreak:${PG_PASS}@db:5432/structurebreak|" .env
sed -i "s|^JWT_SECRET=.*|JWT_SECRET=${JWT_SECRET}|" .env
sed -i "s|^SECRETS_ENCRYPTION_KEY=.*|SECRETS_ENCRYPTION_KEY=${FERNET_KEY}|" .env

chmod 600 .env
echo ".env generated (600); secrets are not printed"
