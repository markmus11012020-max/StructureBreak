import { useCallback, useEffect, useMemo, useState } from "react";
import Chart from "./Chart";
import {
  approvePaperApproval,
  closeLivePosition,
  closePaperPosition,
  fetchCandles,
  fetchDataCoverage,
  fetchDataJobs,
  downloadData,
  fetchExecutionState,
  fetchHealth,
  fetchHistoryCandles,
  fetchHistoryZones,
  fetchLiveKlines,
  fetchLiveTicker,
  fetchLiveZones,
  fetchEngineEvaluation,
  fetchBinanceOverview,
  fetchMarketContext,
  fetchPaperEvents,
  fetchPaperState,
  fetchSymbols,
  fetchZones,
  disableTotp,
  enableTotp,
  killSwitch,
  rejectPaperApproval,
  resetPaper,
  runBacktest,
  sendChat,
  sendTestNotification,
  setExecutionMode,
  setupTotp,
  startPaper,
  stopPaper,
  updatePaperSettings,
} from "./api";
import type {
  AuthUser,
  BacktestResult,
  BinanceOverview,
  Candle,
  ChatMessage,
  DataCoverage,
  DataJob,
  EngineEvaluation,
  ExecutionState,
  Health,
  MarketContext,
  PaperEvent,
  PaperPosition,
  PaperState,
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
          <span className="eyebrow">
            {zone.kind === "market" ? "MARKET PROFILE · 10D" : "CONSOLIDATION ZONE"}
          </span>
          <strong>
            {priceFmt.format(zone.low)} — {priceFmt.format(zone.high)}
          </strong>
        </div>
        <span className="zone-touches">
          {zone.kind === "market" ? "240 bars" : `${zone.touches} touches`}
        </span>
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
  const [dataJobs, setDataJobs] = useState<DataJob[]>([]);
  const [dataBusy, setDataBusy] = useState(false);
  const [dataSymbol, setDataSymbol] = useState("BTCUSDT");
  const [dataTimeframe, setDataTimeframe] = useState("1h");
  const [dataStart, setDataStart] = useState("2024-01");
  const [dataEnd, setDataEnd] = useState("2026-11");
  const [sourceError, setSourceError] = useState<string | null>(null);
  const [liveTicker, setLiveTicker] = useState<Ticker | null>(null);
  const [marketContext, setMarketContext] = useState<MarketContext | null>(null);
  const [evaluation, setEvaluation] = useState<EngineEvaluation | null>(null);
  const [candles, setCandles] = useState<Candle[]>([]);
  const [zones, setZones] = useState<Zone[]>([]);
  const [paper, setPaper] = useState<PaperState | null>(null);
  const [execution, setExecution] = useState<ExecutionState | null>(null);
  const [executionBusy, setExecutionBusy] = useState(false);
  const [liveConfirm, setLiveConfirm] = useState("");
  const [liveTotp, setLiveTotp] = useState("");
  const [liveNotional, setLiveNotional] = useState("100");
  const [liveOverview, setLiveOverview] = useState<BinanceOverview | null>(null);
  const [liveOverviewError, setLiveOverviewError] = useState<string | null>(null);
  const [paperEvents, setPaperEvents] = useState<PaperEvent[]>([]);
  const [paperBusy, setPaperBusy] = useState(false);
  const [paperError, setPaperError] = useState<string | null>(null);
  const [riskInput, setRiskInput] = useState("2");
  const [leverageInput, setLeverageInput] = useState("10");
  const [rrInput, setRrInput] = useState("2");
  const [initialEquityInput, setInitialEquityInput] = useState("10000");
  const [timeframeInput, setTimeframeInput] = useState("1h");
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

  const account = paper?.account ?? null;
  const positions = paper?.positions ?? [];
  const position: PaperPosition | null = positions[0] ?? null;
  const risk: Risk | null = account
    ? {
        equity: account.equity,
        risk_per_trade_pct: account.risk_pct,
        max_risk_per_trade_pct: 5,
        leverage_default: account.leverage,
        leverage_max: 15,
        max_portfolio_heat_pct: account.max_portfolio_heat_pct,
        max_daily_loss_pct: account.max_daily_loss_pct,
        max_drawdown_pct: account.max_drawdown_pct,
        max_positions: account.max_positions,
        portfolio_heat_pct: account.portfolio_heat_pct,
        daily_pnl_pct: account.daily_pnl_pct,
        drawdown_pct: account.drawdown_pct,
      }
    : null;

  const refreshPaper = useCallback(async () => {
    try {
      const next = await fetchPaperState();
      setPaper(next);
      setPaperError(null);
    } catch (exc) {
      setPaperError(exc instanceof Error ? exc.message : "paper engine unavailable");
    }
  }, []);

  const refreshPaperEvents = useCallback(async () => {
    try {
      setPaperEvents(await fetchPaperEvents(30));
    } catch {
      // event feed is optional
    }
  }, []);

  const refreshExecution = useCallback(async () => {
    try {
      setExecution(await fetchExecutionState());
    } catch {
      // execution state is optional in paper-only deployments
    }
  }, []);

  useEffect(() => {
    void refreshExecution();
    const timer = window.setInterval(() => void refreshExecution(), 5000);
    return () => window.clearInterval(timer);
  }, [refreshExecution]);

  useEffect(() => {
    void refreshPaper();
    void refreshPaperEvents();
    const paperTimer = window.setInterval(() => void refreshPaper(), 5000);
    const eventTimer = window.setInterval(() => void refreshPaperEvents(), 15000);
    return () => {
      window.clearInterval(paperTimer);
      window.clearInterval(eventTimer);
    };
  }, [refreshPaper, refreshPaperEvents]);

  useEffect(() => {
    if (!binanceConnected) {
      setLiveOverview(null);
      return;
    }
    let active = true;
    const refreshOverview = async () => {
      try {
        const next = await fetchBinanceOverview();
        if (active) {
          setLiveOverview(next);
          setLiveOverviewError(null);
        }
      } catch (exc) {
        if (active) {
          setLiveOverview(null);
          setLiveOverviewError(
            exc instanceof Error ? exc.message : "Binance account unavailable",
          );
        }
      }
    };
    void refreshOverview();
    const timer = window.setInterval(() => void refreshOverview(), 15000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [binanceConnected]);

  useEffect(() => {
    if (!paper) return;
    setRiskInput(String(paper.account.risk_pct));
    setLeverageInput(String(paper.account.leverage));
    setRrInput(String(paper.account.rr));
    setInitialEquityInput(String(paper.account.initial_equity));
    setTimeframeInput(paper.account.timeframe);
    // Only sync when the account is first loaded or settings change elsewhere.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    paper?.account.id,
    paper?.account.risk_pct,
    paper?.account.leverage,
    paper?.account.rr,
    paper?.account.initial_equity,
    paper?.account.timeframe,
  ]);

  useEffect(() => {
    if (execution) setLiveNotional(String(execution.max_notional_usdt));
  }, [execution?.max_notional_usdt]);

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
      setCandles(nextCandles);
      setZones(nextZones);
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

  const refreshCoverage = useCallback(async () => {
    try {
      setCoverage(await fetchDataCoverage());
    } catch {
      setCoverage([]);
    }
  }, []);

  const refreshDataJobs = useCallback(async () => {
    try {
      setDataJobs(await fetchDataJobs());
    } catch {
      setDataJobs([]);
    }
  }, []);

  useEffect(() => {
    void fetchHealth().then(setHealth).catch(() => setHealth(null));
    void fetchSymbols().then(setSymbols).catch(() => setSymbols([]));
    void refreshCoverage();
    void refreshDataJobs();
    void refreshWatch();
    const watchTimer = window.setInterval(() => void refreshWatch(), 15000);
    const coverageTimer = window.setInterval(() => void refreshCoverage(), 30000);
    const jobsTimer = window.setInterval(() => void refreshDataJobs(), 5000);
    return () => {
      window.clearInterval(watchTimer);
      window.clearInterval(coverageTimer);
      window.clearInterval(jobsTimer);
    };
  }, [refreshCoverage, refreshDataJobs, refreshWatch]);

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

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 5000);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const runPaperAction = async (action: () => Promise<PaperState>, message: string) => {
    setPaperBusy(true);
    setPaperError(null);
    try {
      const next = await action();
      setPaper(next);
      setToast(message);
      void refreshPaperEvents();
    } catch (exc) {
      const text = exc instanceof Error ? exc.message : "paper action failed";
      setPaperError(text);
      setToast(text);
    } finally {
      setPaperBusy(false);
    }
  };

  const onStartPaper = () => runPaperAction(startPaper, "Paper engine запущен");
  const onStopPaper = () => runPaperAction(stopPaper, "Paper engine остановлен");

  const onApprovePaper = async (id: string) => {
    setPaperBusy(true);
    try {
      const result = await approvePaperApproval(id);
      setPaper(result.state);
      setToast("Вход подтверждён");
      void refreshPaperEvents();
    } catch (exc) {
      setToast(exc instanceof Error ? exc.message : "approval failed");
    } finally {
      setPaperBusy(false);
    }
  };

  const onRejectPaper = async (id: string) => {
    setPaperBusy(true);
    try {
      const result = await rejectPaperApproval(id);
      setPaper(result.state);
      setToast("Вход отклонён");
      void refreshPaperEvents();
    } catch (exc) {
      setToast(exc instanceof Error ? exc.message : "approval failed");
    } finally {
      setPaperBusy(false);
    }
  };

  const onClosePaperPosition = async (id: string) => {
    setPaperBusy(true);
    try {
      await closePaperPosition(id);
      await refreshPaper();
      setToast("Позиция закрыта");
      void refreshPaperEvents();
    } catch (exc) {
      setToast(exc instanceof Error ? exc.message : "close failed");
    } finally {
      setPaperBusy(false);
    }
  };

  const onEnableLive = async () => {
    if (liveConfirm !== "LIVE") {
      setToast("Введите LIVE заглавными буквами");
      return;
    }
    const notional = Number(liveNotional);
    if (!Number.isFinite(notional) || notional < 10 || notional > 1000) {
      setToast("Max notional должен быть 10–1000 USDT");
      return;
    }
    setExecutionBusy(true);
    try {
      const next = await setExecutionMode({
        mode: "live",
        confirm: liveConfirm,
        totp_code: liveTotp || undefined,
        max_notional_usdt: notional,
      });
      setExecution(next);
      setLiveConfirm("");
      setLiveTotp("");
      setToast("LIVE включён: реальные ордера только после approve");
      void refreshPaperEvents();
    } catch (exc) {
      setToast(exc instanceof Error ? exc.message : "live mode failed");
    } finally {
      setExecutionBusy(false);
    }
  };

  const onDisableLive = async () => {
    setExecutionBusy(true);
    try {
      const next = await setExecutionMode({ mode: "paper", confirm: "PAPER" });
      setExecution(next);
      setToast("LIVE выключен, новые реальные ордера не отправляются");
      void refreshPaperEvents();
    } catch (exc) {
      setToast(exc instanceof Error ? exc.message : "paper mode failed");
    } finally {
      setExecutionBusy(false);
    }
  };

  const onCloseLive = async (symbol: string) => {
    if (!window.confirm(`Закрыть реальную позицию ${symbol} по рынку?`)) return;
    setExecutionBusy(true);
    try {
      await closeLivePosition(symbol);
      setToast(`${symbol}: реальная позиция закрыта`);
      await refreshExecution();
      if (binanceConnected) {
        try {
          setLiveOverview(await fetchBinanceOverview());
        } catch {
          // overview is optional
        }
      }
      void refreshPaperEvents();
    } catch (exc) {
      setToast(exc instanceof Error ? exc.message : "close failed");
    } finally {
      setExecutionBusy(false);
    }
  };

  const onSavePaperSettings = async () => {
    const riskPct = Number(riskInput);
    const leverage = Number(leverageInput);
    const rr = Number(rrInput);
    if (!Number.isFinite(riskPct) || riskPct < 0.5 || riskPct > 5) {
      setToast("Risk должен быть 0.5–5%");
      return;
    }
    if (!Number.isInteger(leverage) || leverage < 10 || leverage > 15) {
      setToast("Плечо должно быть 10–15x");
      return;
    }
    if (!Number.isFinite(rr) || rr < 1 || rr > 5) {
      setToast("RR должен быть 1–5");
      return;
    }
    if (!["15m", "1h", "4h"].includes(timeframeInput)) {
      setToast("Timeframe должен быть 15m, 1h или 4h");
      return;
    }
    await runPaperAction(
      () =>
        updatePaperSettings({
          risk_pct: riskPct,
          leverage,
          rr,
          timeframe: timeframeInput,
        }),
      "Настройки paper engine сохранены",
    );
  };

  const onResetPaper = async () => {
    const initialEquity = Number(initialEquityInput);
    if (!Number.isFinite(initialEquity) || initialEquity < 100 || initialEquity > 1_000_000) {
      setToast("Paper equity должен быть 100–1 000 000 USDT");
      return;
    }
    if (
      !window.confirm(
        `Сбросить paper-счёт на ${moneyFmt.format(initialEquity)}? Все виртуальные сделки будут удалены.`,
      )
    ) {
      return;
    }
    await runPaperAction(
      () => resetPaper(true, initialEquity),
      "Paper-счёт сброшен",
    );
  };

  const onPaperFlatten = async () => {
    if (!window.confirm("Закрыть все paper-позиции по рынку и остановить engine?")) return;
    setPaperBusy(true);
    try {
      await killSwitch("flatten_all", true);
      await refreshPaper();
      setToast("Все paper-позиции закрыты, engine остановлен");
      void refreshPaperEvents();
    } catch (exc) {
      setToast(exc instanceof Error ? exc.message : "kill switch failed");
    } finally {
      setPaperBusy(false);
    }
  };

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

  const onDownloadData = async () => {
    setDataBusy(true);
    try {
      const job = await downloadData({
        symbol: dataSymbol,
        timeframe: dataTimeframe,
        start: dataStart,
        end: dataEnd,
      });
      setDataJobs((current) => [job, ...current.filter((item) => item.id !== job.id)]);
      setToast(`Загрузка ${job.symbol} ${job.timeframe} поставлена в очередь`);
      void refreshDataJobs();
    } catch (exc) {
      setToast(exc instanceof Error ? exc.message : "download failed");
    } finally {
      setDataBusy(false);
    }
  };

  const onTestNotification = async () => {
    try {
      await sendTestNotification();
      setToast("Тест уведомления поставлен в очередь");
    } catch (exc) {
      setToast(exc instanceof Error ? exc.message : "notification test failed");
    }
  };

  const onKillSwitch = async () => {
    if (!window.confirm("Остановить новые входы? Открытые позиции останутся под управлением.")) {
      return;
    }
    try {
      const result = await killSwitch("pause_new_entries");
      await refreshPaper();
      void refreshPaperEvents();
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
          <span className={`badge ${execution?.mode === "live" ? "warn" : account?.is_running ? "live" : "soft"}`}>
            {execution?.mode === "live"
              ? "LIVE"
              : (execution?.open_live_positions ?? 0) > 0
                ? "PAPER · LIVE POS"
                : account?.halted
                  ? "HALTED"
                  : account?.is_running
                    ? "PAPER"
                    : "PAPER OFF"}
          </span>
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
            <Chart candles={candles} zones={zones} position={position} />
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
              <span className="muted">POC/VAH/VAL · ENTRY/SL/TP</span>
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
              <article className="panel-card">
                <span className="eyebrow">BINANCE VISION · DOWNLOAD</span>
                <h3>История klines</h3>
                <div className="settings-grid">
                  <label>
                    Symbol
                    <select value={dataSymbol} onChange={(event) => setDataSymbol(event.target.value)}>
                      <option value="BTCUSDT">BTCUSDT</option>
                      <option value="PAXGUSDT">PAXGUSDT</option>
                    </select>
                  </label>
                  <label>
                    Timeframe
                    <select
                      value={dataTimeframe}
                      onChange={(event) => setDataTimeframe(event.target.value)}
                    >
                      {["15m", "1h", "4h", "1d"].map((tf) => (
                        <option key={tf} value={tf}>
                          {tf}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Start (YYYY-MM)
                    <input value={dataStart} onChange={(event) => setDataStart(event.target.value)} />
                  </label>
                  <label>
                    End (YYYY-MM)
                    <input value={dataEnd} onChange={(event) => setDataEnd(event.target.value)} />
                  </label>
                </div>
                <div className="button-row">
                  <button
                    className="primary-button"
                    onClick={() => void onDownloadData()}
                    disabled={dataBusy}
                  >
                    Скачать
                  </button>
                </div>
                <p className="muted">
                  Monthly archives → Parquet. Пропущенные месяцы (до листинга) игнорируются.
                </p>
              </article>

              {dataJobs.slice(0, 4).map((job) => (
                <article className="panel-card" key={job.id}>
                  <span className="eyebrow">DATA JOB</span>
                  <h3>
                    {job.symbol} · {job.timeframe} · {job.start} → {job.end}
                  </h3>
                  <div className="risk-row">
                    <span>Status</span>
                    <strong className={job.status === "failed" ? "negative" : job.status === "completed" ? "positive" : ""}>
                      {job.status.toUpperCase()} · {job.progress.toFixed(0)}%
                    </strong>
                  </div>
                  <div className="risk-meter">
                    <div style={{ width: `${Math.min(100, Math.max(0, job.progress))}%` }} />
                  </div>
                  {job.error && <div className="error-banner">{job.error}</div>}
                </article>
              ))}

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
              <h3>Paper-сделки и события</h3>
              {(paper?.trades ?? []).slice(0, 8).map((trade) => (
                <div className="journal-row" key={trade.id}>
                  <span className="muted">
                    {new Date(trade.closed_at).toLocaleString("ru-RU", {
                      day: "2-digit",
                      month: "2-digit",
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </span>
                  <span className={`journal-kind ${trade.pnl >= 0 ? "trade" : "risk"}`}>
                    {trade.side.toUpperCase()}
                  </span>
                  <span>
                    {trade.symbol} · {trade.reason} · {moneyFmt.format(trade.pnl)} ·{" "}
                    {trade.r_multiple.toFixed(2)}R
                  </span>
                </div>
              ))}
              {paperEvents.slice(0, 10).map((event) => (
                <div className="journal-row" key={event.id}>
                  <span className="muted">
                    {new Date(event.created_at).toLocaleTimeString("ru-RU", {
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </span>
                  <span className={`journal-kind ${event.category}`}>{event.category.toUpperCase()}</span>
                  <span>{event.title}{event.summary ? ` · ${event.summary}` : ""}</span>
                </div>
              ))}
              {(paper?.trades.length ?? 0) === 0 && paperEvents.length === 0 && (
                <p className="muted">Журнал пуст. Запустите paper engine.</p>
              )}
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

          {tab === "settings" && (
            <section className="panel-card">
              <span className="eyebrow">PAPER ENGINE</span>
              <h3>Риск и параметры входа</h3>
              <p className="muted">
                Детерминированное ядро считает вход, SL по swing, TP по RR. Сделки виртуальные,
                Binance trade API не используется.
              </p>
              <div className="settings-grid">
                <label>
                  Paper equity, USDT
                  <input
                    inputMode="decimal"
                    value={initialEquityInput}
                    onChange={(event) => setInitialEquityInput(event.target.value)}
                  />
                </label>
                <label>
                  Risk / trade, %
                  <input
                    inputMode="decimal"
                    value={riskInput}
                    onChange={(event) => setRiskInput(event.target.value)}
                  />
                </label>
                <label>
                  Leverage, x
                  <input
                    inputMode="numeric"
                    value={leverageInput}
                    onChange={(event) => setLeverageInput(event.target.value)}
                  />
                </label>
                <label>
                  RR (1:N)
                  <input
                    inputMode="decimal"
                    value={rrInput}
                    onChange={(event) => setRrInput(event.target.value)}
                  />
                </label>
                <label>
                  Timeframe
                  <select
                    value={timeframeInput}
                    onChange={(event) => setTimeframeInput(event.target.value)}
                  >
                    <option value="15m">15m</option>
                    <option value="1h">1h</option>
                    <option value="4h">4h</option>
                  </select>
                </label>
              </div>
              <div className="button-row">
                <button className="primary-button" onClick={() => void onSavePaperSettings()} disabled={paperBusy}>
                  Сохранить
                </button>
                <button className="danger-ghost" onClick={() => void onResetPaper()} disabled={paperBusy || execution?.mode === "live"}>
                  Сбросить счёт
                </button>
                <button
                  className="ghost-button"
                  onClick={() => void onTestNotification()}
                  disabled={!health?.notifications_configured}
                  title={
                    health?.notifications_configured
                      ? "Отправить тест в Telegram/VK"
                      : "Сначала задайте TELEGRAM_BOT_TOKEN/TELEGRAM_ADMIN_ID или VK_GROUP_TOKEN/VK_ADMIN_ID"
                  }
                >
                  Тест TG/VK
                </button>
              </div>
              <p className="muted">
                Текущий equity: {account ? moneyFmt.format(account.equity) : "—"} · heat{" "}
                {account ? pct(account.portfolio_heat_pct) : "—"} · лимит{" "}
                {account ? `${account.max_portfolio_heat_pct}%` : "—"}
              </p>
            </section>
          )}

          {tab === "settings" && (
            <section className="panel-card execution-card">
              <span className="eyebrow">EXECUTION MODE</span>
              <h3>Paper / Live</h3>
              <p className="muted">
                LIVE отправляет реальные ордера на Binance текущим live-ключом и только после
                вашего approve. Binance testnet — отдельный ключ, сюда не подходит.
              </p>
              <div className="execution-status">
                <span className={`badge ${execution?.mode === "live" ? "warn" : "soft"}`}>
                  {execution?.mode === "live" ? "LIVE" : "PAPER"}
                </span>
                <span className="muted">
                  {execution?.live_connected
                    ? `Binance: ${execution.live_label} · ${
                        execution.live_testnet ? "TESTNET" : "LIVE"
                      }`
                    : "Live Binance key не подключён"}
                </span>
              </div>
              <div className="risk-row">
                <span>Pending live approvals</span>
                <strong>{execution?.pending_live_approvals ?? 0}</strong>
              </div>
              <div className="risk-row">
                <span>Open live positions</span>
                <strong>{execution?.open_live_positions ?? 0}</strong>
              </div>
              {execution?.mode === "live" ? (
                <div className="button-row">
                  <button
                    className="danger-ghost"
                    onClick={() => void onDisableLive()}
                    disabled={executionBusy}
                  >
                    Выключить LIVE
                  </button>
                  <span className="muted">
                    Открытые live-позиции остаются под SL/TP; закрыть можно в Binance overview.
                  </span>
                </div>
              ) : (
                <>
                  <div className="settings-grid">
                    <label>
                      Max notional, USDT
                      <input
                        inputMode="decimal"
                        value={liveNotional}
                        onChange={(event) => setLiveNotional(event.target.value)}
                      />
                    </label>
                    <label>
                      Подтверждение
                      <input
                        value={liveConfirm}
                        onChange={(event) => setLiveConfirm(event.target.value)}
                        placeholder="Введите LIVE"
                      />
                    </label>
                    {totpEnabled && (
                      <label>
                        TOTP код
                        <input
                          inputMode="numeric"
                          value={liveTotp}
                          onChange={(event) => setLiveTotp(event.target.value)}
                          maxLength={6}
                          placeholder="6 цифр"
                        />
                      </label>
                    )}
                  </div>
                  <div className="button-row">
                    <button
                      className="danger-ghost"
                      onClick={() => void onEnableLive()}
                      disabled={
                        executionBusy ||
                        !execution?.live_connected ||
                        execution.live_testnet === true ||
                        liveConfirm !== "LIVE"
                      }
                    >
                      Включить LIVE
                    </button>
                    <span className="muted">
                      Реальные ордера только после approve. По умолчанию PAPER.
                    </span>
                  </div>
                </>
              )}
              {execution?.last_error && (
                <div className="paper-error">{execution.last_error}</div>
              )}
            </section>
          )}
        </main>

        <aside className="rightbar">
          <section className="paper-card">
            <div className="card-head compact">
              <div>
                <span className="eyebrow">PAPER ENGINE</span>
                <h3>Виртуальный счёт</h3>
              </div>
              <span
                className={`badge ${
                  account?.halted
                    ? "warn"
                    : execution?.mode === "live"
                      ? "warn"
                      : account?.is_running
                        ? "live"
                        : "soft"
                }`}
              >
                {execution?.mode === "live"
                  ? "LIVE ARMED"
                  : account?.halted
                    ? "HALTED"
                    : account?.is_running
                      ? "RUNNING"
                      : "STOPPED"}
              </span>
            </div>
            {account ? (
              <>
                <div className="paper-equity">
                  <strong>{moneyFmt.format(account.equity)}</strong>
                  <span className={account.daily_pnl_pct >= 0 ? "positive" : "negative"}>
                    {pct(account.daily_pnl_pct)} today
                  </span>
                </div>
                <div className="paper-stats">
                  <div>
                    <span>Open PnL</span>
                    <strong className={account.open_pnl >= 0 ? "positive" : "negative"}>
                      {moneyFmt.format(account.open_pnl)}
                    </strong>
                  </div>
                  <div>
                    <span>Realized</span>
                    <strong className={account.realized_pnl >= 0 ? "positive" : "negative"}>
                      {moneyFmt.format(account.realized_pnl)}
                    </strong>
                  </div>
                  <div>
                    <span>Trades</span>
                    <strong>{paper?.stats.trades_count ?? 0}</strong>
                  </div>
                  <div>
                    <span>Win rate</span>
                    <strong>{(paper?.stats.win_rate ?? 0).toFixed(0)}%</strong>
                  </div>
                </div>
                {account.halted && (
                  <div className="signal-conflict">HALTED: {account.halt_reason || "risk limit"}</div>
                )}
                {account.last_error && (
                  <div className="paper-error">{account.last_error}</div>
                )}
                <div className="button-row">
                  <button
                    className="primary-button"
                    onClick={() => void onStartPaper()}
                    disabled={paperBusy || account.is_running}
                  >
                    Start
                  </button>
                  <button
                    className="danger-ghost"
                    onClick={() => void onStopPaper()}
                    disabled={paperBusy || !account.is_running}
                  >
                    Stop
                  </button>
                  <button
                    className="ghost-button"
                    onClick={() => void onPaperFlatten()}
                    disabled={paperBusy}
                  >
                    Flatten all
                  </button>
                </div>
                <div className="paper-note">
                  Виртуальные сделки · Binance USDⓈ-M public data · live execution OFF
                </div>
              </>
            ) : (
              <p className="muted">Загрузка paper-счёта…</p>
            )}
            {paperError && <div className="auth-error">{paperError}</div>}
          </section>

          {binanceConnected && (
            <section className="panel-card live-account-card">
              <div className="card-head compact">
                <div>
                  <span className="eyebrow">BINANCE ACCOUNT · READ ONLY</span>
                  <h3>{liveOverview?.label ?? "Подключённый счёт"}</h3>
                </div>
                <span className={`badge ${liveOverview?.testnet ? "soft" : "live"}`}>
                  {liveOverview?.testnet ? "TESTNET" : "LIVE"}
                </span>
              </div>
              {liveOverview ? (
                <>
                  <div className="paper-stats">
                    <div>
                      <span>Wallet</span>
                      <strong>{moneyFmt.format(liveOverview.total_wallet_balance)}</strong>
                    </div>
                    <div>
                      <span>Available</span>
                      <strong>{moneyFmt.format(liveOverview.available_balance)}</strong>
                    </div>
                    <div>
                      <span>Unrealized</span>
                      <strong className={liveOverview.total_unrealized_pnl >= 0 ? "positive" : "negative"}>
                        {moneyFmt.format(liveOverview.total_unrealized_pnl)}
                      </strong>
                    </div>
                    <div>
                      <span>Margin</span>
                      <strong>{moneyFmt.format(liveOverview.total_margin_balance)}</strong>
                    </div>
                  </div>
                  {liveOverview.positions.length === 0 ? (
                    <p className="muted">Открытых позиций на Binance нет.</p>
                  ) : (
                    liveOverview.positions.map((item) => (
                      <div className="position-row" key={`${item.symbol}-${item.side}`}>
                        <div>
                          <strong>
                            {item.symbol} {item.side.toUpperCase()} · {item.leverage}x
                          </strong>
                          <small>
                            {item.qty} @ {priceFmt.format(item.entry_price)} · mark{" "}
                            {priceFmt.format(item.mark_price)} · liq{" "}
                            <span className="warning">{priceFmt.format(item.liquidation_price)}</span>
                          </small>
                          <small className={item.unrealized_pnl >= 0 ? "positive" : "negative"}>
                            PnL {moneyFmt.format(item.unrealized_pnl)} ({pct(item.unrealized_pnl_pct)})
                          </small>
                        </div>
                        {!liveOverview.testnet && (
                          <button
                            className="danger-ghost"
                            onClick={() => void onCloseLive(item.symbol)}
                            disabled={executionBusy}
                          >
                            Close
                          </button>
                        )}
                      </div>
                    ))
                  )}
                  <div className="paper-note">
                    Только чтение · ордера не отправляются · обновление 15s
                  </div>
                </>
              ) : liveOverviewError ? (
                <p className="muted">Binance overview: {liveOverviewError}</p>
              ) : (
                <p className="muted">Загрузка счёта Binance…</p>
              )}
            </section>
          )}

          <section className="position-card">
            <div className="card-head compact">
              <div>
                <span className="eyebrow">POSITION · PAPER</span>
                <h3>
                  {position
                    ? `${position.symbol} ${position.side.toUpperCase()}`
                    : "Нет позиции"}
                  {positions.length > 1 ? ` +${positions.length - 1}` : ""}
                </h3>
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
                  <div><span>Stop</span><strong className="negative">{priceFmt.format(position.stop_price)}</strong></div>
                  <div><span>TP</span><strong className="positive">{priceFmt.format(position.take_profit)}</strong></div>
                  <div><span>Liq</span><strong className="warning">{priceFmt.format(position.liquidation_price)}</strong></div>
                  <div><span>Distance</span><strong>{pct(position.distance_to_liq_pct)}</strong></div>
                  <div><span>Qty</span><strong>{position.qty}</strong></div>
                  <div><span>Margin</span><strong>{moneyFmt.format(position.margin)}</strong></div>
                  <div>
                    <span>Risk</span>
                    <strong>
                      {moneyFmt.format(
                        Math.abs(position.entry_price - position.stop_price) * position.qty,
                      )}
                    </strong>
                  </div>
                  <div>
                    <span>Notional</span>
                    <strong>{moneyFmt.format(position.entry_price * position.qty)}</strong>
                  </div>
                </div>
                <div className="liq-bar">
                  <div className="liq-bar-fill" style={{ width: `${Math.max(12, 100 - position.distance_to_liq_pct * 4)}%` }} />
                  <span>liq buffer {pct(position.distance_to_liq_pct)}</span>
                </div>
                <div className="button-row">
                  <button
                    className="danger-ghost"
                    onClick={() => void onClosePaperPosition(position.id)}
                    disabled={paperBusy}
                  >
                    Close position
                  </button>
                </div>
              </>
            ) : (
              <p className="muted">
                Paper-позиций нет. Запустите engine — вход появится при подтверждённом сигнале.
              </p>
            )}
          </section>

          {positions.length > 1 && (
            <section className="panel-card positions-list-card">
              <div className="card-head compact">
                <span className="eyebrow">OPEN POSITIONS</span>
                <span className="badge soft">{positions.length}</span>
              </div>
              {positions.map((item) => (
                <div className="position-row" key={item.id}>
                  <div>
                    <strong>
                      {item.symbol} {item.side.toUpperCase()}
                    </strong>
                    <small>
                      {item.qty} @ {priceFmt.format(item.entry_price)} · PnL{" "}
                      <span className={item.unrealized_pnl >= 0 ? "positive" : "negative"}>
                        {moneyFmt.format(item.unrealized_pnl)}
                      </span>
                    </small>
                  </div>
                  <button
                    className="danger-ghost"
                    onClick={() => void onClosePaperPosition(item.id)}
                    disabled={paperBusy}
                  >
                    Close
                  </button>
                </div>
              ))}
            </section>
          )}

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
              <span className={`badge ${(paper?.approvals.length ?? 0) ? "warn" : "soft"}`}>
                {paper?.approvals.length ?? 0}
              </span>
            </div>
            {(paper?.approvals.length ?? 0) === 0 && (
              <p className="muted approval-empty">
                Нет ожидающих решений. При неуверенном сигнале engine создаст запрос.
              </p>
            )}
            {(paper?.approvals ?? []).slice(0, 3).map((approval) => (
              <div className="approval-item" key={approval.id}>
                <div className="approval-head">
                  <strong>
                    {approval.side.toUpperCase()} {approval.symbol}
                  </strong>
                  <span className="badge warn">
                    {approval.payload.mode === "live" ? "LIVE · " : ""}
                    {Math.round(approval.confidence * 100)}%
                  </span>
                </div>
                <p>{approval.reasons.join("; ") || "HITL: confidence below auto threshold"}</p>
                <div className="approval-meta">
                  {approval.timeframe.toUpperCase()} · entry{" "}
                  {String(approval.payload.entry ?? "market")} ·{" "}
                  {approval.payload.mode === "live"
                    ? "РЕАЛЬНЫЙ ордер после approve"
                    : "paper only"}
                </div>
                <div className="approval-actions">
                  <button
                    className={approval.payload.mode === "live" ? "danger-ghost" : "primary-button"}
                    onClick={() => void onApprovePaper(approval.id)}
                    disabled={paperBusy}
                  >
                    {approval.payload.mode === "live" ? "Отправить реальный ордер" : "Подтвердить"}
                  </button>
                  <button
                    className="danger-ghost"
                    onClick={() => void onRejectPaper(approval.id)}
                    disabled={paperBusy}
                  >
                    Отклонить
                  </button>
                </div>
              </div>
            ))}
          </section>

          <section className="event-card">
            <div className="card-head compact">
              <span className="eyebrow">EVENT FEED</span>
              <span className="badge soft">PAPER</span>
            </div>
            {paperEvents.slice(0, 4).map((event) => (
              <div className="event-row" key={event.id}>
                <span
                  className={`event-dot ${
                    event.severity === "critical"
                      ? "critical"
                      : event.severity === "warning"
                        ? "warn"
                        : "info"
                  }`}
                />
                <span>{event.title}</span>
                <small>{new Date(event.created_at).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}</small>
              </div>
            ))}
            {paperEvents.length === 0 && (
              <p className="muted approval-empty">Событий пока нет.</p>
            )}
          </section>
        </aside>
      </div>

      <footer className="statusbar">
        <span className={error ? "negative" : "positive"}>● API {error ? "offline" : "online"}</span>
        <span>latency: {latency} ms</span>
        <span>DB: {health?.database ? "connected" : "demo fallback"}</span>
        <span>LLM: {health?.llm_configured ? "configured" : "not configured"}</span>
        <span>notify: {health?.notifications_configured ? "TG/VK on" : "not configured"}</span>
        <span>market: Binance USDⓈ-M live · paper execution</span>
        <span className="statusbar-right">v0.1.0 · UTC {new Date().toISOString().slice(11, 19)}</span>
      </footer>

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
