import { FormEvent, useState } from "react";
import { login, register } from "./api";
import type { AuthUser } from "./types";

interface LoginPageProps {
  onLogin: (user: AuthUser) => void;
}

export default function LoginPage({ onLogin }: LoginPageProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [tenantName, setTenantName] = useState("StructureBreak");
  const [totp, setTotp] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "register") {
        const response = await register(email, password, tenantName);
        onLogin(response.user);
      } else {
        const response = await login(email, password, totp);
        onLogin(response.user);
      }
    } catch (exc) {
      const message = exc instanceof Error ? exc.message : "Не удалось войти";
      setError(
        message === "totp_required"
          ? "Введите код 2FA из приложения-аутентификатора."
          : message === "invalid email or password"
            ? "Неверный email или пароль."
            : message,
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-shell">
      <aside className="auth-brand">
        <div className="auth-brand-top">
          <div className="brand-mark large">SB</div>
          <div>
            <div className="brand-name">STRUCTURE BREAK</div>
            <div className="brand-sub">BOS · CHoCH · VOLUME PROFILE</div>
          </div>
        </div>

        <div className="auth-brand-copy">
          <span className="eyebrow">SECURE TRADING TERMINAL</span>
          <h1>Структура рынка.<br />Дисциплина риска.<br />Контроль человека.</h1>
          <p>
            Детерминированное ядро считает структуру, зоны проторговки и профиль объёма.
            ИИ-агент объясняет конфликты таймфреймов. Критические действия подтверждает человек.
          </p>
          <ul>
            <li>BTCUSDT · PAXGUSDT · USDⓈ-M futures</li>
            <li>Профиль объёма: POC · VAH · VAL</li>
            <li>HITL · Telegram · VK</li>
          </ul>
        </div>

        <div className="auth-brand-footer">
          <span>Tokyo edge · Binance latency</span>
          <span>v1.0 · 2026</span>
        </div>
      </aside>

      <main className="auth-panel">
        <div className="auth-card">
          <span className="eyebrow">{mode === "login" ? "SECURE ACCESS" : "FIRST RUN"}</span>
          <h2>{mode === "login" ? "Вход в терминал" : "Создание аккаунта"}</h2>
          <p className="auth-subtitle">
            {mode === "login"
              ? "Доступ только для авторизованных пользователей."
              : "Первый аккаунт становится владельцем платформы. Всего до трёх пользователей."}
          </p>

          <form onSubmit={submit} className="auth-form">
            <label className="auth-field">
              <span>Email</span>
              <input
                type="email"
                autoComplete="username"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="owner@example.com"
                required
              />
            </label>

            <label className="auth-field">
              <span>Пароль</span>
              <input
                type="password"
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder="Минимум 8 символов"
                minLength={8}
                required
              />
            </label>

            {mode === "register" && (
              <label className="auth-field">
                <span>Название аккаунта</span>
                <input
                  value={tenantName}
                  onChange={(event) => setTenantName(event.target.value)}
                  placeholder="StructureBreak"
                  required
                />
              </label>
            )}

            {mode === "login" && (
              <label className="auth-field">
                <span>2FA код <small>если включён</small></span>
                <input
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  value={totp}
                  onChange={(event) => setTotp(event.target.value)}
                  placeholder="000000"
                  maxLength={6}
                />
              </label>
            )}

            {error && <div className="auth-error">{error}</div>}

            <button className="auth-submit" type="submit" disabled={busy}>
              {busy ? "Проверяю…" : mode === "login" ? "Войти" : "Создать аккаунт"}
            </button>
          </form>

          <button
            type="button"
            className="auth-switch"
            onClick={() => {
              setMode(mode === "login" ? "register" : "login");
              setError(null);
            }}
          >
            {mode === "login" ? "Первый запуск? Создать аккаунт" : "Уже есть аккаунт? Войти"}
          </button>

          <div className="auth-note">
            Сессия хранится в HttpOnly cookie. Пароли — bcrypt. Критические действия — с 2FA.
          </div>
        </div>
      </main>
    </div>
  );
}
