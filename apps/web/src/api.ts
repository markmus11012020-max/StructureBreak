import type {
  AIChatResponse,
  Candle,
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
