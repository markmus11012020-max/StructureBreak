import type {
  AIChatResponse,
  Approval,
  AuthResponse,
  AuthUser,
  BacktestResult,
  BinanceAccount,
  BinanceOverview,
  BinanceTestResult,
  Candle,
  DataCoverage,
  DataJob,
  EngineEvaluation,
  ExecutionState,
  Health,
  MarketContext,
  PaperEvent,
  PaperState,
  Position,
  Risk,
  SymbolInfo,
  Ticker,
  TOTPSetup,
  Zone,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { credentials: "include" });
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return (await response.json()) as T;
}

async function postJson<T>(path: string, payload: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // keep the HTTP status text
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export async function login(email: string, password: string, totpCode?: string): Promise<AuthResponse> {
  return postJson<AuthResponse>("/api/v1/auth/login", {
    email,
    password,
    totp_code: totpCode || null,
  });
}

export async function register(
  email: string,
  password: string,
  tenantName: string,
): Promise<AuthResponse> {
  return postJson<AuthResponse>("/api/v1/auth/register", {
    email,
    password,
    tenant_name: tenantName,
  });
}

export async function fetchMe(): Promise<AuthUser> {
  return getJson<AuthUser>("/api/v1/auth/me");
}

export async function logout(): Promise<void> {
  await postJson<{ status: string }>("/api/v1/auth/logout", {});
}

export async function setupTotp(): Promise<TOTPSetup> {
  return postJson<TOTPSetup>("/api/v1/auth/totp/setup", {});
}

export async function enableTotp(code: string): Promise<{ status: string }> {
  return postJson<{ status: string }>("/api/v1/auth/totp/enable", { code });
}

export async function disableTotp(code: string): Promise<{ status: string }> {
  return postJson<{ status: string }>("/api/v1/auth/totp/disable", { code });
}

export async function fetchHealth(): Promise<Health> {
  return getJson<Health>("/health");
}

export async function fetchSymbols(): Promise<SymbolInfo[]> {
  return getJson<SymbolInfo[]>("/api/v1/symbols");
}

export async function fetchCandles(symbol: string, limit = 420): Promise<Candle[]> {
  return getJson<Candle[]>(`/api/v1/demo/candles?symbol=${symbol}&limit=${limit}`);
}

export async function fetchZones(symbol: string, timeframe = "1h"): Promise<Zone[]> {
  return getJson<Zone[]>(`/api/v1/demo/zones?symbol=${symbol}&timeframe=${timeframe}`);
}

export async function fetchLiveTicker(symbol: string): Promise<Ticker> {
  return getJson<Ticker>(`/api/v1/market/ticker?symbol=${symbol}`);
}

export async function fetchLiveKlines(
  symbol: string,
  interval: string,
  limit = 500,
): Promise<Candle[]> {
  return getJson<Candle[]>(
    `/api/v1/market/klines?symbol=${symbol}&interval=${interval}&limit=${limit}`,
  );
}

export async function fetchLiveZones(symbol: string, interval: string): Promise<Zone[]> {
  return getJson<Zone[]>(`/api/v1/market/zones?symbol=${symbol}&interval=${interval}`);
}

export async function fetchMarketContext(symbol: string): Promise<MarketContext> {
  return getJson<MarketContext>(`/api/v1/market/context?symbol=${symbol}`);
}

export async function fetchEngineEvaluation(
  symbol: string,
  timeframe: string,
): Promise<EngineEvaluation> {
  return getJson<EngineEvaluation>(
    `/api/v1/engine/evaluate?symbol=${symbol}&timeframe=${timeframe}`,
  );
}

export async function fetchDataCoverage(): Promise<DataCoverage[]> {
  return getJson<DataCoverage[]>("/api/v1/data/coverage");
}

export async function fetchDataJobs(): Promise<DataJob[]> {
  return getJson<DataJob[]>("/api/v1/data/jobs");
}

export async function downloadData(params: {
  symbol: string;
  timeframe: string;
  start: string;
  end: string;
}): Promise<DataJob> {
  return postJson<DataJob>("/api/v1/data/download", params);
}

export async function fetchHistoryCandles(
  symbol: string,
  timeframe = "1h",
  limit = 420,
): Promise<Candle[]> {
  return getJson<Candle[]>(
    `/api/v1/data/candles?symbol=${symbol}&timeframe=${timeframe}&limit=${limit}`,
  );
}

export async function fetchHistoryZones(symbol: string, timeframe = "1h"): Promise<Zone[]> {
  return getJson<Zone[]>(`/api/v1/data/zones?symbol=${symbol}&timeframe=${timeframe}`);
}

export async function fetchPositions(symbol: string): Promise<Position[]> {
  return getJson<Position[]>(`/api/v1/positions?symbol=${symbol}`);
}

export async function fetchRisk(): Promise<Risk> {
  return getJson<Risk>("/api/v1/risk");
}

export async function fetchPaperState(): Promise<PaperState> {
  return getJson<PaperState>("/api/v1/paper/state");
}

export async function fetchExecutionState(): Promise<ExecutionState> {
  return getJson<ExecutionState>("/api/v1/execution/state");
}

export async function setExecutionMode(params: {
  mode: "paper" | "live";
  confirm: string;
  totp_code?: string;
  max_notional_usdt?: number;
}): Promise<ExecutionState> {
  return postJson<ExecutionState>("/api/v1/execution/mode", params);
}

export async function closeLivePosition(symbol: string): Promise<{ status: string; message: string }> {
  return postJson<{ status: string; message: string }>("/api/v1/execution/close", { symbol });
}

export async function startPaper(): Promise<PaperState> {
  return postJson<PaperState>("/api/v1/paper/start", {});
}

export async function stopPaper(): Promise<PaperState> {
  return postJson<PaperState>("/api/v1/paper/stop", {});
}

export async function updatePaperSettings(params: {
  risk_pct?: number;
  leverage?: number;
  rr?: number;
  timeframe?: string;
}): Promise<PaperState> {
  return postJson<PaperState>("/api/v1/paper/settings", params);
}

export async function closePaperPosition(id: string): Promise<{ status: string; message: string }> {
  return postJson<{ status: string; message: string }>(`/api/v1/paper/positions/${id}/close`, {});
}

export async function approvePaperApproval(
  id: string,
): Promise<{ status: string; state: PaperState }> {
  return postJson<{ status: string; state: PaperState }>(
    `/api/v1/paper/approvals/${id}/approve`,
    {},
  );
}

export async function rejectPaperApproval(
  id: string,
): Promise<{ status: string; state: PaperState }> {
  return postJson<{ status: string; state: PaperState }>(
    `/api/v1/paper/approvals/${id}/reject`,
    {},
  );
}

export async function fetchPaperEvents(limit = 40): Promise<PaperEvent[]> {
  return getJson<PaperEvent[]>(`/api/v1/paper/events?limit=${limit}`);
}

export async function sendTestNotification(): Promise<{ status: string; id: string }> {
  return postJson<{ status: string; id: string }>("/api/v1/paper/notifications/test", {});
}

export async function resetPaper(
  confirm = false,
  initialEquity?: number,
): Promise<PaperState> {
  return postJson<PaperState>("/api/v1/paper/reset", {
    confirm,
    initial_equity: initialEquity ?? null,
  });
}

export async function sendChat(
  message: string,
  symbol: string,
  context: Record<string, unknown> = {},
): Promise<AIChatResponse> {
  const response = await fetch(`${API_BASE}/api/v1/ai/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ message, symbol, context }),
  });
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return (await response.json()) as AIChatResponse;
}

export async function runBacktest(params: {
  symbol: string;
  timeframe: string;
  start?: string;
  end?: string;
  initial_equity?: number;
  risk_pct?: number;
  leverage?: number;
}): Promise<BacktestResult> {
  const response = await fetch(`${API_BASE}/api/v1/backtests`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(params),
  });
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return (await response.json()) as BacktestResult;
}

export async function fetchApprovals(): Promise<Approval[]> {
  return getJson<Approval[]>("/api/v1/approvals");
}

export async function createApproval(payload: {
  action: string;
  reason: string;
  payload?: Record<string, unknown>;
  requested_by?: string;
  ttl_seconds?: number;
}): Promise<Approval> {
  const response = await fetch(`${API_BASE}/api/v1/approvals`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
  return (await response.json()) as Approval;
}

export async function decideApproval(
  id: string,
  decision: "approve" | "reject",
): Promise<Approval> {
  const response = await fetch(`${API_BASE}/api/v1/approvals/${id}/${decision}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ actor: "owner" }),
  });
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
  return (await response.json()) as Approval;
}

export async function fetchBinanceAccounts(): Promise<BinanceAccount[]> {
  return getJson<BinanceAccount[]>("/api/v1/accounts/binance");
}

export async function fetchBinanceOverview(): Promise<BinanceOverview> {
  return getJson<BinanceOverview>("/api/v1/accounts/binance/overview");
}

export async function testBinanceAccount(payload: {
  api_key: string;
  api_secret: string;
  testnet: boolean;
}): Promise<BinanceTestResult> {
  return postJson<BinanceTestResult>("/api/v1/accounts/binance/test", payload);
}

export async function connectBinanceAccount(payload: {
  api_key: string;
  api_secret: string;
  testnet: boolean;
  label?: string;
}): Promise<BinanceAccount> {
  return postJson<BinanceAccount>("/api/v1/accounts/binance", payload);
}

export async function disconnectBinanceAccount(id: string): Promise<{ status: string }> {
  const response = await fetch(`${API_BASE}/api/v1/accounts/binance/${id}`, {
    method: "DELETE",
    credentials: "include",
  });
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
  return (await response.json()) as { status: string };
}

export async function killSwitch(
  scope: "pause_new_entries" | "cancel_all" | "flatten_all",
  confirm = false,
): Promise<{ status: string; scope: string; message: string }> {
  const response = await fetch(`${API_BASE}/api/v1/kill-switch`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ scope, confirm }),
  });
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return await response.json();
}
