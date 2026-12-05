import { useEffect, useState } from "react";
import {
  connectBinanceAccount,
  disconnectBinanceAccount,
  testBinanceAccount,
} from "./api";
import type { BinanceAccount, BinanceTestResult } from "./types";

interface BinanceSetupProps {
  open: boolean;
  accounts: BinanceAccount[];
  onClose: () => void;
  onSaved: () => void;
}

export default function BinanceSetup({ open, accounts, onClose, onSaved }: BinanceSetupProps) {
  const [editing, setEditing] = useState(accounts.length === 0);
  const [apiKey, setApiKey] = useState("");
  const [apiSecret, setApiSecret] = useState("");
  const [label, setLabel] = useState("main");
  const [testnet, setTestnet] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<BinanceTestResult | null>(null);

  useEffect(() => {
    if (!open) return;
    setEditing(accounts.length === 0);
    setError(null);
    setTestResult(null);
    setApiKey("");
    setApiSecret("");
  }, [open, accounts.length]);

  if (!open) return null;

  const runTest = async () => {
    setBusy(true);
    setError(null);
    setTestResult(null);
    try {
      setTestResult(await testBinanceAccount({ api_key: apiKey, api_secret: apiSecret, testnet }));
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Не удалось проверить ключ");
    } finally {
      setBusy(false);
    }
  };

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await connectBinanceAccount({
        api_key: apiKey,
        api_secret: apiSecret,
        testnet,
        label: label || "main",
      });
      setApiSecret("");
      setApiKey("");
      onSaved();
      onClose();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Не удалось сохранить ключ");
    } finally {
      setBusy(false);
    }
  };

  const disconnect = async (accountId: string) => {
    if (!window.confirm("Отключить этот Binance-ключ?")) {
      return;
    }
    setBusy(true);
    try {
      await disconnectBinanceAccount(accountId);
      onSaved();
      setEditing(accounts.length === 1);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Не удалось отключить ключ");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="binance-backdrop" role="dialog" aria-modal="true">
      <div className="binance-modal">
        <div className="binance-head">
          <div>
            <span className="eyebrow">BINANCE USDⓈ-M FUTURES</span>
            <h2>{accounts.length > 0 && !editing ? "Binance подключён" : "Подключение Binance"}</h2>
          </div>
          <button className="binance-close" onClick={onClose} aria-label="Закрыть">
            ×
          </button>
        </div>

        {accounts.length > 0 && !editing ? (
          <div className="binance-connected">
            <div className="binance-accounts">
              {accounts.map((item) => (
                <div className="binance-status-row" key={item.id}>
                  <span className={`badge ${item.testnet ? "warn" : "live"}`}>
                    {item.testnet ? "TESTNET" : "LIVE"}
                  </span>
                  <strong>{item.label}</strong>
                  <span className="muted">{item.masked_api_key}</span>
                  <button
                    className="danger-ghost"
                    onClick={() => void disconnect(item.id)}
                    disabled={busy}
                  >
                    Отключить
                  </button>
                </div>
              ))}
            </div>
            <p className="muted">
              Ключи хранятся в зашифрованном виде. Live и testnet — отдельные аккаунты и не
              перезаписывают друг друга.
            </p>
            <div className="binance-actions">
              <button className="primary-button" onClick={() => setEditing(true)}>
                Добавить / заменить ключ
              </button>
              <button className="ghost-button" onClick={onClose}>
                Закрыть
              </button>
            </div>
          </div>
        ) : (
          <>
            <p className="binance-subtitle">
              Вставьте API-ключ с правами <strong>только на торговлю фьючерсами</strong>.
              Вывод средств должен быть отключён. Добавьте IP сервера в список разрешённых IP Binance.
              Live и testnet — разные ключи; для testnet создайте ключ на{" "}
              <a href="https://testnet.binancefuture.com" target="_blank" rel="noreferrer">
                testnet.binancefuture.com
              </a>
              .
            </p>

            <div className="binance-form">
              <label className="auth-field">
                <span>API Key</span>
                <input
                  value={apiKey}
                  onChange={(event) => setApiKey(event.target.value)}
                  placeholder="Binance API Key"
                  autoComplete="off"
                />
              </label>
              <label className="auth-field">
                <span>API Secret</span>
                <input
                  type="password"
                  value={apiSecret}
                  onChange={(event) => setApiSecret(event.target.value)}
                  placeholder="Binance API Secret"
                  autoComplete="new-password"
                />
              </label>
              <label className="auth-field">
                <span>Название</span>
                <input
                  value={label}
                  onChange={(event) => setLabel(event.target.value)}
                  placeholder="main"
                />
              </label>
              <label className="binance-check">
                <input
                  type="checkbox"
                  checked={testnet}
                  onChange={(event) => setTestnet(event.target.checked)}
                />
                <span>
                  Testnet <small>рекомендуется для первого запуска</small>
                </span>
              </label>
            </div>

            {testResult && (
              <div className={`binance-test ${testResult.can_trade ? "ok" : "bad"}`}>
                <strong>{testResult.message}</strong>
                <span>
                  задержка {testResult.latency_ms} ms · торговля{" "}
                  {testResult.can_trade ? "да" : "нет"} · вывод{" "}
                  {testResult.can_withdraw === null ? "неизвестно" : testResult.can_withdraw ? "да" : "нет"}
                </span>
              </div>
            )}

            {error && <div className="auth-error">{error}</div>}

            <div className="binance-actions">
              <button
                className="ghost-button"
                onClick={() => void runTest()}
                disabled={busy || !apiKey || !apiSecret}
              >
                Проверить
              </button>
              <button
                className="primary-button"
                onClick={() => void save()}
                disabled={busy || !apiKey || !apiSecret}
              >
                {busy ? "Проверяю…" : "Сохранить ключ"}
              </button>
              {accounts.length === 0 ? (
                <button className="ghost-button" onClick={onClose}>
                  Пропустить
                </button>
              ) : (
                <button className="ghost-button" onClick={() => setEditing(false)}>
                  Назад
                </button>
              )}
            </div>

            <div className="binance-warning">
              Не используйте ключи с правом вывода. Не пересылайте API Secret в чат.
              При компрометации отзовите ключ в Binance и создайте новый.
            </div>
          </>
        )}
      </div>
    </div>
  );
}
