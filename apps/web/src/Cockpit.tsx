import { useCallback, useEffect, useMemo, useState } from "react";
import Chart from "./Chart";
import {
  createApproval,
  decideApproval,
  fetchApprovals,
  fetchCandles,
  fetchDataCoverage,
  fetchHealth,
  fetchHistoryCandles,
  fetchHistoryZones,
  fetchLiveKlines,
  fetchLiveTicker,
  fetchLiveZones,
  fetchEngineEvaluation,
  fetchMarketContext,
  fetchPositions,
  fetchRisk,
  fetchSymbols,
  fetchZones,
  disableTotp,
  enableTotp,
  killSwitch,
  runBacktest,
  sendChat,
  setupTotp,
} from "./api";
import type {
  Approval,
  AuthUser,
  BacktestResult,
  Candle,
  ChatMessage,
  DataCoverage,
  EngineEvaluation,
  Health,
  MarketContext,
  Position,
  Risk,
  SymbolInfo,
  Ticker,
  TOTPSetup,
  Zone,
} from "./types";

interface CockpitProps {
  user: AuthUser;
  onLogout: () => void;
  binanceConnected: boolean;
  onOpenBinance: () => void;
}

const priceFmt = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
const moneyFmt = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 2,
});

function uid(): string {
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function pct(value: number, digits = 2): string {
  return `${value >= 0 ? "+" : ""}${value.toFixed(digits)}%`;
}

function priceFor(symbol: string, value: number): string {
  if (symbol === "PAXGUSDT") return `$${priceFmt.format(value)}`;
  return `$${priceFmt.format(value)}`;
}

function MiniProfile({ zone }: { zone: Zone }) {
  const profile = zone.profile;
  const bins = useMemo(() => [...profile.bins].reverse(), [profile.bins]);
  const maxVolume = Math.max(...bins.map((bin) => bin.volume), 1);
  const step = (profile.high - profile.low) / Math.max(bins.length, 1);
  const pocIndex = bins.findIndex(
    (bin) => Math.abs((bin.price_low + bin.price_high) / 2 - profile.poc) <= step,
  );
  const pocTop = ((Math.max(pocIndex, 0) + 0.5) / Math.max(bins.length, 1)) * 100;
  return (
    <div className="mini-profile" aria-label="Volume profile">
      {bins.map((bin, index) => {
        const mid = (bin.price_low + bin.price_high) / 2;
        const isPoc = Math.abs(mid - profile.poc) <= step;
        const isValueEdge =
          Math.abs(mid - profile.vah) <= step || Math.abs(mid - profile.val) <= step;
        return (
          <div className="profile-row" key={`${bin.price_low}-${index}`}>
            <div
              className={`profile-bar ${isPoc ? "poc" : ""} ${isValueEdge ? "edge" : ""}`}
              style={{ width: `${Math.max((bin.volume / maxVolume) * 100, 1)}%` }}
              title={`${priceFmt.format(mid)} · ${Math.round(bin.volume)}`}
            />
          </div>
        );
      })}
      <div
        className="profile-poc-line"
        style={{ top: `${pocTop}%` }}
        title={`POC ${priceFmt.format(profile.poc)}`}
      />
    </div>
  );
}

function ZoneCard({ zone }: { zone: Zone }) {
  return (
    <article className="zone-card">
      <div className="zone-head">
        <div>
          <span className="eyebrow">CONSOLIDATION ZONE</span>
          <strong>
            {priceFmt.format(zone.low)} — {priceFmt.format(zone.high)}
          </strong>
        </div>
        <span className="zone-touches">{zone.touches} touches</span>
      </div>
      <div className="zone-body">
        <MiniProfile zone={zone} />
        <div className="zone-metrics">
          <div>
            <span>POC</span>
            <strong>{priceFmt.format(zone.profile.poc)}</strong>
          </div>
          <div>
            <span>VAH</span>
            <strong>{priceFmt.format(zone.profile.vah)}</strong>
          </div>
          <div>
            <span>VAL</span>
            <strong>{priceFmt.format(zone.profile.val)}</strong>
          </div>
          <div>
            <span>Volume</span>
            <strong>{Math.round(zone.volume).toLocaleString("en-US")}</strong>
          </div>
        </div>
      </div>
    </article>
  );
}

function ContextRow({ label, state, tone }: { label: string; state: string; tone: string }) {
  return (
    <div className="context-row">
      <span>{label}</span>
      <span className={`context-state ${tone}`}>{state}</span>
    </div>
  );
}

export default function Cockpit({
  user,
  onLogout,
  binanceConnected,
  onOpenBinance,
}: CockpitProps) {
  const [symbol, setSymbol] = useState("BTCUSDT");
  const [timeframe, setTimeframe] = useState("1h");
  const [source, setSource] = useState<"live" | "history" | "demo">("live");
  const [coverage, setCoverage] = useState<DataCoverage[]>([]);
  const [sourceError, setSourceError] = useState<string | null>(null);
  const [liveTicker, setLiveTicker] = useState<Ticker | null>(null);
  const [marketContext, setMarketContext] = useState<MarketContext | null>(null);
  const [evaluation, setEvaluation] = useState<EngineEvaluation | null>(null);
  const [candles, setCandles] = useState<Candle[]>([]);
  const [zones, setZones] = useState<Zone[]>([]);
  const [position, setPosition] = useState<Position | null>(null);
  const [risk, setRisk] = useState<Risk | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [symbols, setSymbols] = useState<SymbolInfo[]>([]);
  const [watch, setWatch] = useState<Record<string, { price: number; change: number }>>({});
  const [loading, setLoading] = useState(true);
  const [latency, setLatency] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<"chart" | "backtest" | "data" | "journal" | "settings">("chart");
  const [totpEnabled, setTotpEnabled] = useState(user.totp_enabled);
  const [totpSetup, setTotpSetup] = useState<TOTPSetup | null>(null);
  const [totpCode, setTotpCode] = useState("");
  const [totpBusy, setTotpBusy] = useState(false);
  const [totpError, setTotpError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: uid(),
      role: "assistant",
      content:
        "Я на связи. Вижу рыночный контекст BTCUSDT: живые свечи Binance, зоны проторговки и профиль объёма. Спросите про конфликт таймфреймов, ликвидность или риск.",
      meta: "deterministic facts · binance live",
    },
    {
      id: uid(),
      role: "assistant",
      content:
        "Контекст таймфреймов обновляется по живым свечам Binance. Перед входом проверяю конфликт HTF/LTF, профиль объёма и ликвидность.",
      meta: "context engine · live",
    },
  ]);
  const [chatInput, setChatInput] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const [backtest, setBacktest] = useState<BacktestResult | null>(null);
  const [backtestBusy, setBacktestBusy] = useState(false);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [approvalBusy, setApprovalBusy] = useState(false);

  const load = useCallback(async (sym: string) => {
    const started = performance.now();
    setLoading(true);
    setError(null);
    setSourceError(null);
    try {
      let nextCandles: Candle[] = [];
      let nextZones: Zone[] = [];
      if (source === "live") {
        try {
          [nextCandles, nextZones] = await Promise.all([
            fetchLiveKlines(sym, timeframe),
            fetchLiveZones(sym, timeframe),
          ]);
          setLiveTicker(await fetchLiveTicker(sym));
          setSourceError(null);
        } catch (liveError) {
          setLiveTicker(null);
          setCandles([]);
          setZones([]);
          setSourceError(
            liveError instanceof Error ? liveError.message : "Binance LIVE unavailable",
          );
        }
      } else if (source === "history") {
        setLiveTicker(null);
        try {
          [nextCandles, nextZones] = await Promise.all([
            fetchHistoryCandles(sym, timeframe),
            fetchHistoryZones(sym, timeframe),
          ]);
        } catch (historyError) {
          setSourceError(
            historyError instanceof Error ? historyError.message : "history unavailable",
          );
          [nextCandles, nextZones] = await Promise.all([
            fetchCandles(sym),
            fetchZones(sym, timeframe),
          ]);
        }
      } else {
        setLiveTicker(null);
        [nextCandles, nextZones] = await Promise.all([
          fetchCandles(sym),
          fetchZones(sym, timeframe),
        ]);
      }
      const [nextPositions, nextRisk] = await Promise.all([
        fetchPositions(sym),
        fetchRisk(),
      ]);
      setCandles(nextCandles);
      setZones(nextZones);
      setPosition(nextPositions[0] ?? null);
      setRisk(nextRisk);
      setLatency(Math.round(performance.now() - started));
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "API unavailable");
    } finally {
      setLoading(false);
    }
  }, [source, timeframe]);

  useEffect(() => {
    void load(symbol);
  }, [load, symbol]);

  const refreshWatch = useCallback(async () => {
    const entries = await Promise.all(
      ["BTCUSDT", "PAXGUSDT"].map(async (sym) => {
        try {
          const ticker = await fetchLiveTicker(sym);
          return [sym, { price: ticker.last_price, change: ticker.change_pct }] as const;
        } catch {
          return [sym, { price: 0, change: 0 }] as const;
        }
      }),
    );
    setWatch(Object.fromEntries(entries));
  }, []);

  useEffect(() => {
    void fetchHealth().then(setHealth).catch(() => setHealth(null));
    void fetchSymbols().then(setSymbols).catch(() => setSymbols([]));
    void fetchDataCoverage().then(setCoverage).catch(() => setCoverage([]));
    void refreshWatch();
    const timer = window.setInterval(() => void refreshWatch(), 15000);
    return () => window.clearInterval(timer);
  }, [refreshWatch]);

  useEffect(() => {
    if (source !== "live") {
      setMarketContext(null);
      return;
    }
    let active = true;
    const refreshContext = async () => {
      try {
        const context = await fetchMarketContext(symbol);
        if (active) setMarketContext(context);
      } catch {
        if (active) setMarketContext(null);
      }
    };
    void refreshContext();
    const timer = window.setInterval(() => void refreshContext(), 60000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [source, symbol]);

  useEffect(() => {
    if (source !== "live") {
      setEvaluation(null);
      return;
    }
    let active = true;
    const refreshEvaluation = async () => {
      try {
        const next = await fetchEngineEvaluation(symbol, timeframe);
        if (active) setEvaluation(next);
      } catch {
        if (active) setEvaluation(null);
      }
    };
    void refreshEvaluation();
    const timer = window.setInterval(() => void refreshEvaluation(), 30000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [source, symbol, timeframe]);

  useEffect(() => {
    if (source !== "live") return;
    let active = true;
    const tickerTimer = window.setInterval(async () => {
      try {
        const ticker = await fetchLiveTicker(symbol);
        if (active) setLiveTicker(ticker);
      } catch {
        // Keep the last known live ticker; the UI shows the stale indicator.
      }
    }, 5000);
    const chartTimer = window.setInterval(async () => {
      try {
        const [nextCandles, nextZones] = await Promise.all([
          fetchLiveKlines(symbol, timeframe),
          fetchLiveZones(symbol, timeframe),
        ]);
        if (active) {
          setCandles(nextCandles);
          setZones(nextZones);
        }
      } catch {
        // Do not substitute synthetic data for a live feed.
      }
    }, 15000);
    return () => {
      active = false;
      window.clearInterval(tickerTimer);
      window.clearInterval(chartTimer);
    };
  }, [source, symbol, timeframe]);

  const refreshApprovals = async () => {
    try {
      setApprovals(await fetchApprovals());
    } catch {
      setApprovals([]);
    }
  };

  useEffect(() => {
    void refreshApprovals();
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 5000);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const candleLastPrice = candles.length ? candles[candles.length - 1].close : 0;
  const firstPrice = candles.length ? candles[0].close : 0;
  const candleChangePct = firstPrice
    ? ((candleLastPrice - firstPrice) / firstPrice) * 100
    : 0;
  const lastPrice =
    source === "live" && liveTicker ? liveTicker.last_price : candleLastPrice;
  const changePct =
    source === "live" && liveTicker ? liveTicker.change_pct : candleChangePct;
  const backtestCoverage = coverage.find(
    (item) => item.symbol === symbol && item.timeframe === timeframe,
  );
  const backtestStart = backtestCoverage
    ? new Date(backtestCoverage.start).toISOString().slice(0, 10)
    : "2024-01-01";
  const backtestEnd = backtestCoverage
    ? new Date(backtestCoverage.end).toISOString().slice(0, 10)
    : "2024-03-31";

  const send = async (text?: string) => {
    const message = (text ?? chatInput).trim();
    if (!message || chatBusy) return;
    setMessages((current) => [...current, { id: uid(), role: "user", content: message }]);
    setChatInput("");
    setChatBusy(true);
    try {
      const response = await sendChat(message, symbol, {
        zones: zones.length,
        last_price: lastPrice,
      });
      setMessages((current) => [
        ...current,
        {
          id: uid(),
          role: "assistant",
          content: response.content,
          meta: `${response.model} · ${response.latency_ms} ms · ${
            response.provider_configured ? "live" : "offline"
          }`,
        },
      ]);
    } catch (exc) {
      setMessages((current) => [
        ...current,
        {
          id: uid(),
          role: "assistant",
          content: `Не удалось получить ответ AI: ${
            exc instanceof Error ? exc.message : "unknown error"
          }`,
          meta: "transport error",
        },
      ]);
    } finally {
      setChatBusy(false);
    }
  };

  const createDemoApproval = async () => {
    setApprovalBusy(true);
    try {
      await createApproval({
        action: "approve_entry",
        reason: "H4 BULL / M15 BEAR — конфликт таймфреймов, требуется подтверждение",
        payload: { symbol, side: "long", strategy: "BOS/CHoCH", confidence: 0.66 },
        requested_by: "ai",
        ttl_seconds: 300,
      });
      await refreshApprovals();
      setToast("HITL-запрос создан");
    } catch (exc) {
      setToast(exc instanceof Error ? exc.message : "approval failed");
    } finally {
      setApprovalBusy(false);
    }
  };

  const onDecideApproval = async (id: string, decision: "approve" | "reject") => {
    setApprovalBusy(true);
    try {
      await decideApproval(id, decision);
      await refreshApprovals();
      setToast(decision === "approve" ? "Подтверждено" : "Отклонено");
    } catch (exc) {
      setToast(exc instanceof Error ? exc.message : "approval failed");
    } finally {
      setApprovalBusy(false);
    }
  };

  const onKillSwitch = async () => {
    if (!window.confirm("Остановить новые входы? Открытые позиции останутся под управлением.")) {
      return;
    }
    try {
      const result = await killSwitch("pause_new_entries");
      setToast(result.message);
    } catch (exc) {
      setToast(exc instanceof Error ? exc.message : "kill switch failed");
    }
  };

  const startTotpSetup = async () => {
    setTotpBusy(true);
    setTotpError(null);
    try {
      setTotpSetup(await setupTotp());
      setTotpCode("");
    } catch (exc) {
      setTotpError(exc instanceof Error ? exc.message : "Не удалось создать 2FA");
    } finally {
      setTotpBusy(false);
    }
  };

  const confirmTotp = async () => {
    setTotpBusy(true);
    setTotpError(null);
    try {
      await enableTotp(totpCode);
      setTotpEnabled(true);
      setTotpSetup(null);
      setTotpCode("");
      setToast("2FA включён");
    } catch (exc) {
      setTotpError(exc instanceof Error ? exc.message : "Неверный код");
    } finally {
      setTotpBusy(false);
    }
  };

  const stopTotp = async () => {
    setTotpBusy(true);
    setTotpError(null);
    try {
      await disableTotp(totpCode);
      setTotpEnabled(false);
      setTotpCode("");
      setToast("2FA отключён");
    } catch (exc) {
      setTotpError(exc instanceof Error ? exc.message : "Неверный код");
    } finally {
      setTotpBusy(false);
    }
  };

  const onRunBacktest = async () => {
    setBacktestBusy(true);
    try {
      const result = await runBacktest({
        symbol,
        timeframe,
        start: backtestStart,
        end: backtestEnd,
        initial_equity: risk?.equity ?? 10_000,
        risk_pct: risk?.risk_per_trade_pct ?? 2,
        leverage: risk?.leverage_default ?? 10,
      });
      setBacktest(result);
      setToast(
        result.status === "completed"
          ? `Backtest готов: ${result.metrics?.trades_count ?? 0} сделок`
          : result.message,
      );
    } catch (exc) {
      setToast(exc instanceof Error ? exc.message : "backtest request failed");
    } finally {
      setBacktestBusy(false);
    }
  };

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">SB</div>
          <div>
            <div className="brand-name">STRUCTURE BREAK</div>
            <div className="brand-sub">BOS · CHoCH · VOLUME PROFILE</div>
          </div>
          <span className="badge demo">DEMO</span>
        </div>

        <div className="top-metrics">
          <div className="top-metric">
            <span>Equity</span>
            <strong>{risk ? moneyFmt.format(risk.equity) : "—"}</strong>
          </div>
          <div className="top-metric">
            <span>Daily PnL</span>
            <strong className={(risk?.daily_pnl_pct ?? 0) >= 0 ? "positive" : "negative"}>
              {risk ? pct(risk.daily_pnl_pct) : "—"}
            </strong>
          </div>
          <div className="top-metric">
            <span>Risk / trade</span>
            <strong>{risk ? `${risk.risk_per_trade_pct.toFixed(1)}%` : "—"}</strong>
          </div>
          <div className="top-metric">
            <span>Leverage</span>
            <strong>{risk ? `${risk.leverage_default}x` : "—"}</strong>
          </div>
        </div>

        <div className="top-actions">
          <div className="user-chip" title={user.email}>
            <span>{user.email}</span>
            <button onClick={onLogout}>Выйти</button>
          </div>
          <button
            className={`binance-chip ${binanceConnected ? "connected" : "disconnected"}`}
            onClick={onOpenBinance}
            title="Подключение Binance API"
          >
            <span className="dot" />
            BINANCE {binanceConnected ? "ON" : "OFF"}
          </button>
          <div className={`connection ${error ? "offline" : "online"}`}>
            <span className="dot" />
            {error ? "API OFFLINE" : health?.database ? "LIVE DATA" : "DEMO DATA"}
          </div>
          <button className="kill-button" onClick={onKillSwitch}>
            STOP TRADING
          </button>
        </div>
      </header>

      <div className="workspace">
        <aside className="sidebar">
          <div className="sidebar-section">
            <span className="eyebrow">WATCHLIST</span>
            {(symbols.length ? symbols : [{ symbol: "BTCUSDT", name: "Bitcoin", kind: "" }, { symbol: "PAXGUSDT", name: "PAX Gold", kind: "" }]).map(
              (item) => (
                <button
                  key={item.symbol}
                  className={`watch-row ${symbol === item.symbol ? "active" : ""}`}
                  onClick={() => setSymbol(item.symbol)}
                >
                  <span>
                    <strong>{item.symbol}</strong>
                    <small>{item.name}</small>
                  </span>
                  <span className="watch-price">
                    <strong>
                      {watch[item.symbol]?.price
                        ? priceFor(item.symbol, watch[item.symbol].price)
                        : "—"}
                    </strong>
                    <small
                      className={(watch[item.symbol]?.change ?? 0) >= 0 ? "positive" : "negative"}
                    >
                      {watch[item.symbol] ? pct(watch[item.symbol].change) : "—"}
                    </small>
                  </span>
                </button>
              ),
            )}
          </div>

          <div className="sidebar-section">
            <span className="eyebrow">TIMEFRAME</span>
            <div className="tf-row">
              {["15m", "1h", "4h", "1d"].map((tf) => (
                <button
                  key={tf}
                  className={timeframe === tf ? "active" : ""}
                  onClick={() => setTimeframe(tf)}
                >
                  {tf}
                </button>
              ))}
            </div>
          </div>

          <div className="sidebar-section">
            <span className="eyebrow">DATA SOURCE</span>
            <div className="tf-row">
              <button className={source === "live" ? "active" : ""} onClick={() => setSource("live")}>
                LIVE
              </button>
              <button className={source === "history" ? "active" : ""} onClick={() => setSource("history")}>
                HISTORY
              </button>
              <button className={source === "demo" ? "active" : ""} onClick={() => setSource("demo")}>
                DEMO
              </button>
            </div>
            <div className="source-note">
              {source === "live"
                ? "Binance USDⓈ-M Futures · live"
                : source === "history"
                  ? "Binance Vision · local Parquet"
                  : "Synthetic demo · no market connection"}
            </div>
          </div>

          <div className="sidebar-section">
            <span className="eyebrow">CONTEXT MATRIX · LIVE</span>
            <div className="context-list">
              {["1w", "1d", "4h", "1h", "15m"].map((tf) => {
                const state = marketContext?.states.find((item) => item.timeframe === tf);
                const trend = state?.trend ?? "undefined";
                const label = trend === "bull" ? "BULL" : trend === "bear" ? "BEAR" : trend === "range" ? "RANGE" : "—";
                const tone = trend === "bull" ? "bull" : trend === "bear" ? "bear" : "muted";
                return (
                  <ContextRow
                    key={tf}
                    label={tf === "1w" ? "W1" : tf === "1d" ? "D1" : tf.toUpperCase()}
                    state={label}
                    tone={tone}
                  />
                );
              })}
            </div>
            {marketContext?.conflict ? (
              <div className="conflict-card">
                <span className="conflict-dot" />
                <div>
                  <strong>HTF / LTF conflict</strong>
                  <small>
                    {marketContext.conflict.htf_timeframe.toUpperCase()} {marketContext.conflict.htf_trend.toUpperCase()} /{" "}
                    {marketContext.conflict.ltf_timeframe.toUpperCase()} {marketContext.conflict.ltf_trend.toUpperCase()} · HITL
                  </small>
                </div>
              </div>
            ) : marketContext ? (
              <div className="context-ok">
                <span className="conflict-dot ok" />
                <div>
                  <strong>HTF / LTF aligned</strong>
                  <small>Конфликта нет · AUTO допустим при подтверждении</small>
                </div>
              </div>
            ) : null}
          </div>

          <div className="sidebar-section">
            <span className="eyebrow">LAYERS</span>
            <label className="layer-row">
              <input type="checkbox" defaultChecked /> Structure / BOS / CHoCH
            </label>
            <label className="layer-row">
              <input type="checkbox" defaultChecked /> Consolidation zones
            </label>
            <label className="layer-row">
              <input type="checkbox" defaultChecked /> Volume profile
            </label>
            <label className="layer-row">
              <input type="checkbox" /> Liquidity levels
            </label>
          </div>

          <div className="sidebar-footer">
            <span>W1 / D1 / H4 / H1</span>
            <span>M15 / M5</span>
          </div>
        </aside>

        <main className="main">
          <section className="chart-card">
            <div className="card-head">
              <div>
                <span className="eyebrow">{symbol} · {timeframe.toUpperCase()} · USDⓈ-M PERPETUAL</span>
                <div className="price-line">
                  <strong>{lastPrice ? priceFor(symbol, lastPrice) : "—"}</strong>
                  <span className={changePct >= 0 ? "positive" : "negative"}>{pct(changePct)}</span>
                  <span className="muted">
                    {source === "live"
                      ? "Binance Futures LIVE"
                      : source === "history"
                        ? "Binance Vision history"
                        : "demo synthetic data"}
                  </span>
                </div>
              </div>
              <div className="chart-tools">
                <span className="tool-pill">1m execution</span>
                <span className="tool-pill">no MA</span>
                <span className="tool-pill">VP 70%</span>
              </div>
            </div>
            <Chart candles={candles} zones={zones} />
            {error && (
              <div className="error-banner">
                API недоступен: {error}. Запустите `uvicorn structurebreak_api.main:app --reload`.
                <button onClick={() => void load(symbol)}>Retry</button>
              </div>
            )}
            {sourceError && (
              <div className="error-banner">
                {source === "live"
                  ? `Binance LIVE недоступен: ${sourceError}. DEMO не подставляется — переключитесь на DEMO для теста.`
                  : `История недоступна: ${sourceError}. Показываю demo. Скачайте данные командой python -m structurebreak_data.cli download.`}
              </div>
            )}
            <div className="chart-footer">
              <span>O {candles.length ? priceFmt.format(candles[candles.length - 1].open) : "—"}</span>
              <span>H {candles.length ? priceFmt.format(candles[candles.length - 1].high) : "—"}</span>
              <span>L {candles.length ? priceFmt.format(candles[candles.length - 1].low) : "—"}</span>
              <span>C {candles.length ? priceFmt.format(lastPrice) : "—"}</span>
              <span className="muted">Vol {candles.length ? Math.round(candles[candles.length - 1].volume) : "—"}</span>
              <span className="muted">POC/VAH/VAL — линии на графике</span>
            </div>
          </section>

          <section className="tabs">
            {(["chart", "backtest", "data", "journal", "settings"] as const).map((item) => (
              <button key={item} className={tab === item ? "active" : ""} onClick={() => setTab(item)}>
                {{ chart: "Zones & Profile", backtest: "Backtest lab", data: "Data manager", journal: "Journal", settings: "Settings" }[item]}
              </button>
            ))}
          </section>

          {tab === "chart" && (
            <section className="zones-grid">
              {zones.length === 0 && <div className="empty-card">Зоны проторговки не найдены.</div>}
              {zones.slice(-3).map((zone) => (
                <ZoneCard key={`${zone.start_time}-${zone.low}`} zone={zone} />
              ))}
            </section>
          )}

          {tab === "backtest" && (
            <section className="panel-card">
              <div className="card-head">
                <div>
                  <span className="eyebrow">BACKTEST LAB · BASELINE</span>
                  <h3>Структурный бэктест на локальной истории</h3>
                </div>
                <span className={`badge ${backtest?.status === "completed" ? "live" : "soft"}`}>
                  {backtest?.status ?? "ready"}
                </span>
              </div>
              <div className="form-grid">
                <label>Symbol<input value={symbol} readOnly /></label>
                <label>Timeframe<input value={timeframe} readOnly /></label>
                <label>Range<input value={`${backtestStart} → ${backtestEnd}`} readOnly /></label>
                <label>Risk / trade<input value={`${risk?.risk_per_trade_pct ?? 2}%`} readOnly /></label>
              </div>
              <div className="backtest-actions">
                <button className="primary-button" onClick={() => void onRunBacktest()} disabled={backtestBusy}>
                  {backtestBusy ? "Считаю…" : "Запустить baseline"}
                </button>
                <span className="muted">
                  BOS/CHoCH + structural stop + RR 1:2/1:3 + fees/slippage. POI/MTF — следующий слой.
                </span>
              </div>
              {backtest?.metrics && (
                <>
                  <div className="metrics-grid">
                    <div><span>Net PnL</span><strong className={backtest.metrics.net_pnl >= 0 ? "positive" : "negative"}>{moneyFmt.format(backtest.metrics.net_pnl)}</strong></div>
                    <div><span>ROI</span><strong className={backtest.metrics.roi_pct >= 0 ? "positive" : "negative"}>{pct(backtest.metrics.roi_pct)}</strong></div>
                    <div><span>Max DD</span><strong className="warning">{backtest.metrics.max_drawdown_pct.toFixed(2)}%</strong></div>
                    <div><span>Win rate</span><strong>{backtest.metrics.win_rate.toFixed(1)}%</strong></div>
                    <div><span>Profit factor</span><strong>{backtest.metrics.profit_factor.toFixed(2)}</strong></div>
                    <div><span>Avg R</span><strong>{backtest.metrics.avg_r.toFixed(2)}</strong></div>
                    <div><span>Trades</span><strong>{backtest.metrics.trades_count}</strong></div>
                    <div><span>Final equity</span><strong>{moneyFmt.format(backtest.metrics.final_equity)}</strong></div>
                    <div><span>Risk halt</span><strong className={backtest.metrics.halted ? "warning" : "positive"}>{backtest.metrics.halted ? "HALTED" : "OK"}</strong></div>
                  </div>
                  {backtest.metrics.halted && (
                    <div className="error-banner">Risk halt: {backtest.metrics.halt_reason}</div>
                  )}
                  <div className="trades-table-wrap">
                    <table className="trades-table">
                      <thead>
                        <tr>
                          <th>Side</th>
                          <th>Entry</th>
                          <th>Exit</th>
                          <th>PnL</th>
                          <th>R</th>
                          <th>Reason</th>
                        </tr>
                      </thead>
                      <tbody>
                        {backtest.trades.slice(0, 12).map((trade, index) => (
                          <tr key={`${trade.entry_time}-${index}`}>
                            <td className={trade.side === "long" ? "positive" : "negative"}>{trade.side}</td>
                            <td>{priceFmt.format(trade.entry_price)}</td>
                            <td>{priceFmt.format(trade.exit_price)}</td>
                            <td className={trade.pnl >= 0 ? "positive" : "negative"}>{moneyFmt.format(trade.pnl)}</td>
                            <td>{trade.r_multiple.toFixed(2)}</td>
                            <td className="muted">{trade.exit_reason}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="muted backtest-note">{backtest.message}</p>
                </>
              )}
              {backtest && !backtest.metrics && <p className="muted">{backtest.message}</p>}
            </section>
          )}

          {tab === "data" && (
            <section className="zones-grid">
              {coverage.length === 0 && (
                <article className="panel-card">
                  <span className="eyebrow">BINANCE VISION</span>
                  <h3>Локальных данных нет</h3>
                  <p className="muted">
                    Скачайте историю:{" "}
                    <code>python -m structurebreak_data.cli download --symbol BTCUSDT --timeframe 1h --start 2024-01 --end 2024-03</code>
                  </p>
                </article>
              )}
              {coverage.map((item) => (
                <article className="panel-card" key={`${item.symbol}-${item.timeframe}`}>
                  <span className="eyebrow">BINANCE VISION · LOCAL</span>
                  <h3>{item.symbol} · {item.timeframe}</h3>
                  <p className="muted">
                    {item.rows.toLocaleString("en-US")} rows · {item.files} monthly files
                  </p>
                  <div className="data-meta">
                    <span>{new Date(item.start).toISOString().slice(0, 10)}</span>
                    <span>→ {new Date(item.end).toISOString().slice(0, 10)}</span>
                  </div>
                </article>
              ))}
              <article className="panel-card">
                <span className="eyebrow">PIPELINE</span>
                <h3>Parquet + DuckDB</h3>
                <p className="muted">
                  Загрузчик поддерживает monthly/daily klines, checksum и контроль пропусков.
                  Следующий шаг — Taskiq-задачи и funding rates.
                </p>
                <div className="data-meta">
                  <span>source: data.binance.vision</span>
                  <span>storage: local Parquet</span>
                </div>
              </article>
            </section>
          )}

          {tab === "journal" && (
            <section className="panel-card">
              <span className="eyebrow">TRADE JOURNAL</span>
              <h3>События и решения</h3>
              {[
                ["12:04", "ZONE", "BTCUSDT: зона проторговки, POC/VAH/VAL по живым свечам"],
                ["12:05", "CONTEXT", "W1/D1/H4/H1/M15 обновлены из Binance"],
                ["12:06", "AI", "Рекомендация: подтвердить или отклонить вход"],
                ["12:07", "RISK", "Portfolio heat 2.0% · лимит 10%"],
              ].map(([time, kind, text]) => (
                <div className="journal-row" key={`${time}-${kind}`}>
                  <span className="muted">{time}</span>
                  <span className={`journal-kind ${kind.toLowerCase()}`}>{kind}</span>
                  <span>{text}</span>
                </div>
              ))}
            </section>
          )}

          {tab === "settings" && (
            <section className="panel-card">
              <span className="eyebrow">SECURITY</span>
              <h3>Двухфакторная аутентификация</h3>
              <p className="muted">
                TOTP для входа. После включения пароль + код из приложения-аутентификатора.
              </p>

              {totpEnabled ? (
                <div className="totp-box">
                  <span className="badge live">2FA ON</span>
                  <p className="muted">2FA включён. Для отключения введите текущий код.</p>
                  <div className="chat-input-row">
                    <input
                      inputMode="numeric"
                      placeholder="6-значный код"
                      value={totpCode}
                      onChange={(event) => setTotpCode(event.target.value)}
                      maxLength={6}
                    />
                    <button className="danger-ghost" onClick={() => void stopTotp()} disabled={totpBusy || totpCode.length < 6}>
                      Отключить
                    </button>
                  </div>
                </div>
              ) : totpSetup ? (
                <div className="totp-box">
                  <p className="muted">Добавьте секрет в Google Authenticator / Aegis / 1Password:</p>
                  <code className="totp-secret">{totpSetup.secret}</code>
                  <p className="muted">
                    Или откройте ссылку: <a href={totpSetup.uri}>otpauth://</a>
                  </p>
                  <div className="chat-input-row">
                    <input
                      inputMode="numeric"
                      placeholder="6-значный код"
                      value={totpCode}
                      onChange={(event) => setTotpCode(event.target.value)}
                      maxLength={6}
                    />
                    <button className="primary-button" onClick={() => void confirmTotp()} disabled={totpBusy || totpCode.length < 6}>
                      Включить 2FA
                    </button>
                  </div>
                </div>
              ) : (
                <button className="primary-button" onClick={() => void startTotpSetup()} disabled={totpBusy}>
                  Настроить 2FA
                </button>
              )}

              {totpError && <div className="auth-error">{totpError}</div>}
            </section>
          )}
        </main>

        <aside className="rightbar">
          <section className="position-card">
            <div className="card-head compact">
              <div>
                <span className="eyebrow">POSITION · DEMO</span>
                <h3>{position ? `${position.symbol} ${position.side.toUpperCase()}` : "Нет позиции"}</h3>
              </div>
              {position && <span className="badge soft">{position.leverage}x</span>}
            </div>
            {position ? (
              <>
                <div className="pnl-block">
                  <div>
                    <span>Unrealized PnL</span>
                    <strong className={position.unrealized_pnl >= 0 ? "positive" : "negative"}>
                      {moneyFmt.format(position.unrealized_pnl)}
                    </strong>
                  </div>
                  <div className={position.unrealized_pnl_pct >= 0 ? "positive" : "negative"}>
                    {pct(position.unrealized_pnl_pct)}
                  </div>
                </div>
                <div className="position-grid">
                  <div><span>Entry</span><strong>{priceFmt.format(position.entry_price)}</strong></div>
                  <div><span>Mark</span><strong>{priceFmt.format(position.mark_price)}</strong></div>
                  <div><span>Liq</span><strong className="warning">{priceFmt.format(position.liquidation_price)}</strong></div>
                  <div><span>Distance</span><strong>{pct(position.distance_to_liq_pct)}</strong></div>
                  <div><span>Qty</span><strong>{position.qty}</strong></div>
                  <div><span>Margin</span><strong>{moneyFmt.format(position.margin)}</strong></div>
                  <div><span>Funding</span><strong className="negative">{moneyFmt.format(position.funding)}</strong></div>
                  <div><span>Mode</span><strong>isolated</strong></div>
                </div>
                <div className="liq-bar">
                  <div className="liq-bar-fill" style={{ width: `${Math.max(12, 100 - position.distance_to_liq_pct * 4)}%` }} />
                  <span>liq buffer {pct(position.distance_to_liq_pct)}</span>
                </div>
                <div className="button-row">
                  <button className="ghost-button">Partial 50%</button>
                  <button className="ghost-button">Move BE</button>
                  <button className="danger-ghost">Close</button>
                </div>
              </>
            ) : (
              <p className="muted">Позиций нет. Демо-позиция появится при наличии данных.</p>
            )}
          </section>

          <section className="signal-card">
            <div className="card-head compact">
              <div>
                <span className="eyebrow">DETERMINISTIC SIGNAL · LIVE</span>
                <h3>Engine decision</h3>
              </div>
              <span
                className={`badge ${
                  evaluation?.decision === "auto"
                    ? "live"
                    : evaluation?.decision === "hitl"
                      ? "warn"
                      : "soft"
                }`}
              >
                {evaluation?.decision?.toUpperCase() ?? "—"}
              </span>
            </div>
            {evaluation ? (
              <>
                <div className="signal-line">
                  <strong className={evaluation.direction === "long" ? "positive" : evaluation.direction === "short" ? "negative" : "muted"}>
                    {evaluation.direction?.toUpperCase() ?? "NO DIRECTION"}
                  </strong>
                  <span className="muted">{evaluation.timeframe.toUpperCase()}</span>
                  <span className="muted">zones {evaluation.zones_count}</span>
                </div>
                <div className="signal-confidence">
                  <div style={{ width: `${Math.round(evaluation.confidence * 100)}%` }} />
                  <span>{Math.round(evaluation.confidence * 100)}% confidence</span>
                </div>
                {evaluation.conflict && (
                  <div className="signal-conflict">
                    Конфликт: {evaluation.conflict.htf_timeframe} {evaluation.conflict.htf_trend} /{" "}
                    {evaluation.conflict.ltf_timeframe} {evaluation.conflict.ltf_trend}
                  </div>
                )}
                <ul className="signal-reasons">
                  {evaluation.reasons.slice(0, 4).map((reason) => (
                    <li key={reason}>{reason}</li>
                  ))}
                </ul>
              </>
            ) : (
              <p className="muted">Ожидание данных Binance…</p>
            )}
          </section>

          <section className="risk-card">
            <div className="card-head compact">
              <div>
                <span className="eyebrow">RISK CONTROL</span>
                <h3>Портфель</h3>
              </div>
              <span className="badge soft">2–5%</span>
            </div>
            <div className="risk-row">
              <span>Portfolio heat</span>
              <strong>{risk ? pct(risk.portfolio_heat_pct) : "—"}</strong>
            </div>
            <div className="risk-meter"><div style={{ width: `${Math.min(100, (risk?.portfolio_heat_pct ?? 0) * 10)}%` }} /></div>
            <div className="risk-row">
              <span>Daily loss limit</span>
              <strong>{risk ? `${risk.max_daily_loss_pct}%` : "—"}</strong>
            </div>
            <div className="risk-row">
              <span>Max drawdown</span>
              <strong>{risk ? `${risk.max_drawdown_pct}%` : "—"}</strong>
            </div>
            <div className="risk-row">
              <span>Max positions</span>
              <strong>{risk ? risk.max_positions : "—"}</strong>
            </div>
            <div className="risk-note">Ликвидация проверяется до входа: буфер ≥ 0.5 ATR.</div>
          </section>

          <section className="ai-card">
            <div className="card-head compact">
              <div>
                <span className="eyebrow">AI ASSISTANT</span>
                <h3>Контекст и решения</h3>
              </div>
              <span className={`badge ${health?.llm_configured ? "live" : "soft"}`}>
                {health?.llm_configured ? "LLM LIVE" : "LLM OFF"}
              </span>
            </div>
            <div className="chat-log">
              {messages.map((message) => (
                <div className={`chat-message ${message.role}`} key={message.id}>
                  <div className="chat-role">{message.role === "user" ? "YOU" : "AGENT"}</div>
                  <div className="chat-content">{message.content}</div>
                  {message.meta && <div className="chat-meta">{message.meta}</div>}
                </div>
              ))}
              {chatBusy && <div className="chat-message assistant"><div className="chat-content">Анализирую…</div></div>}
            </div>
            <div className="quick-prompts">
              {["Что по структуре?", "Где ликвидность?", "Объясни конфликт", "Что с риском?"].map((prompt) => (
                <button key={prompt} onClick={() => void send(prompt)} disabled={chatBusy}>
                  {prompt}
                </button>
              ))}
            </div>
            <div className="chat-input-row">
              <input
                value={chatInput}
                onChange={(event) => setChatInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") void send();
                }}
                placeholder="Спросите агента…"
              />
              <button className="primary-button" onClick={() => void send()} disabled={chatBusy || !chatInput.trim()}>
                Send
              </button>
            </div>
          </section>

          <section className="approval-card">
            <div className="card-head compact">
              <div>
                <span className="eyebrow">HITL · APPROVALS</span>
                <h3>Решения человека</h3>
              </div>
              <span className={`badge ${approvals.length ? "warn" : "soft"}`}>{approvals.length}</span>
            </div>
            {approvals.length === 0 && (
              <p className="muted approval-empty">Нет ожидающих решений. Создайте демо-запрос.</p>
            )}
            {approvals.slice(0, 3).map((approval) => (
              <div className="approval-item" key={approval.id}>
                <div className="approval-head">
                  <strong>{approval.action.replaceAll("_", " ").toUpperCase()}</strong>
                  <span className="badge soft">{approval.status}</span>
                </div>
                <p>{approval.reason}</p>
                <div className="approval-meta">
                  {String(approval.payload.symbol ?? "")} · {String(approval.payload.side ?? "")} ·
                  by {approval.requested_by}
                </div>
                <div className="approval-actions">
                  <button
                    className="primary-button"
                    onClick={() => void onDecideApproval(approval.id, "approve")}
                    disabled={approvalBusy}
                  >
                    Подтвердить
                  </button>
                  <button
                    className="danger-ghost"
                    onClick={() => void onDecideApproval(approval.id, "reject")}
                    disabled={approvalBusy}
                  >
                    Отклонить
                  </button>
                </div>
              </div>
            ))}
            <button className="ghost-button approval-demo" onClick={() => void createDemoApproval()} disabled={approvalBusy}>
              Создать HITL demo
            </button>
          </section>

          <section className="event-card">
            <div className="card-head compact">
              <span className="eyebrow">EVENT FEED</span>
              <span className="badge soft">VK + TG</span>
            </div>
            <div className="event-row"><span className="event-dot critical" /><span>Конфликт H4/M15</span><small>now</small></div>
            <div className="event-row"><span className="event-dot warn" /><span>Зона проторговки обновлена</span><small>1m</small></div>
            <div className="event-row"><span className="event-dot info" /><span>Volume profile пересчитан</span><small>2m</small></div>
            <div className="event-row"><span className="event-dot info" /><span>Position: demo</span><small>5m</small></div>
          </section>
        </aside>
      </div>

      <footer className="statusbar">
        <span className={error ? "negative" : "positive"}>● API {error ? "offline" : "online"}</span>
        <span>latency: {latency} ms</span>
        <span>DB: {health?.database ? "connected" : "demo fallback"}</span>
        <span>LLM: {health?.llm_configured ? "configured" : "not configured"}</span>
        <span>data: synthetic / Binance Vision ready</span>
        <span className="statusbar-right">v0.1.0 · UTC {new Date().toISOString().slice(11, 19)}</span>
      </footer>

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
