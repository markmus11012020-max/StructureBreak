import type {
  AIChatResponse,
  Approval,
  BacktestResult,
  Candle,
  DataCoverage,
  Health,
  Position,
  Risk,
  SymbolInfo,
  Zone,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return (await response.json()) as T;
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

export async function fetchDataCoverage(): Promise<DataCoverage[]> {
  return getJson<DataCoverage[]>("/api/v1/data/coverage");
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

export async function sendChat(
  message: string,
  symbol: string,
  context: Record<string, unknown> = {},
): Promise<AIChatResponse> {
  const response = await fetch(`${API_BASE}/api/v1/ai/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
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
    body: JSON.stringify({ actor: "owner" }),
  });
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
  return (await response.json()) as Approval;
}

export async function killSwitch(
  scope: "pause_new_entries" | "cancel_all" | "flatten_all",
  confirm = false,
): Promise<{ status: string; scope: string; message: string }> {
  const response = await fetch(`${API_BASE}/api/v1/kill-switch`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scope, confirm }),
  });
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return await response.json();
}
