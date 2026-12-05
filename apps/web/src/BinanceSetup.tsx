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
  const account = accounts[0] ?? null;
  const [editing, setEditing] = useState(!account);
  const [apiKey, setApiKey] = useState("");
  const [apiSecret, setApiSecret] = useState("");
  const [label, setLabel] = useState("main");
  const [testnet, setTestnet] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<BinanceTestResult | null>(null);

  useEffect(() => {
    if (!open) return;
    setEditing(!account);
    setError(null);
    setTestResult(null);
    setApiKey("");
    setApiSecret("");
  }, [open, account]);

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

  const disconnect = async () => {
    if (!account) return;
    if (!window.confirm("Отключить Binance-ключ? Торговля и данные аккаунта будут недоступны.")) {
      return;
    }
    setBusy(true);
    try {
      await disconnectBinanceAccount(account.id);
      onSaved();
      setEditing(true);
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
            <h2>{account && !editing ? "Binance подключён" : "Подключение Binance"}</h2>
          </div>
          <button className="binance-close" onClick={onClose} aria-label="Закрыть">
            ×
          </button>
        </div>

        {account && !editing ? (
          <div className="binance-connected">
            <div className="binance-status-row">
              <span className={`badge ${account.testnet ? "warn" : "live"}`}>
                {account.testnet ? "TESTNET" : "LIVE"}
              </span>
              <strong>{account.label}</strong>
              <span className="muted">{account.masked_api_key}</span>
            </div>
            <p className="muted">
              Ключ хранится в зашифрованном виде. Секрет никогда не возвращается в интерфейс.
            </p>
            <div className="binance-actions">
              <button className="primary-button" onClick={() => setEditing(true)}>
                Заменить ключ
              </button>
              <button className="danger-ghost" onClick={() => void disconnect()} disabled={busy}>
                Отключить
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
              Вывод средств должен быть отключён. Добавьте IP сервера в whitelist Binance.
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
                <span>Label</span>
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
                  latency {testResult.latency_ms} ms · canTrade{" "}
                  {testResult.can_trade ? "true" : "false"} · canWithdraw{" "}
                  {testResult.can_withdraw === null ? "unknown" : String(testResult.can_withdraw)}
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
              {!account && (
                <button className="ghost-button" onClick={onClose}>
                  Пропустить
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
