export interface Candle {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface ProfileBin {
  price_low: number;
  price_high: number;
  volume: number;
}

export interface VolumeProfile {
  low: number;
  high: number;
  poc: number;
  vah: number;
  val: number;
  total_volume: number;
  hvn: number[];
  lvn: number[];
  bins: ProfileBin[];
}

export interface Zone {
  kind: string;
  start_index: number;
  end_index: number;
  start_time: string;
  end_time: string;
  low: number;
  high: number;
  touches: number;
  volume: number;
  profile: VolumeProfile;
}

export interface Position {
  id: string;
  symbol: string;
  side: string;
  qty: number;
  entry_price: number;
  mark_price: number;
  liquidation_price: number;
  leverage: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
  funding: number;
  margin: number;
  distance_to_liq_pct: number;
  is_demo: boolean;
}

export interface Risk {
  equity: number;
  risk_per_trade_pct: number;
  max_risk_per_trade_pct: number;
  leverage_default: number;
  leverage_max: number;
  max_portfolio_heat_pct: number;
  max_daily_loss_pct: number;
  max_drawdown_pct: number;
  max_positions: number;
  portfolio_heat_pct: number;
  daily_pnl_pct: number;
  drawdown_pct: number;
}

export interface Health {
  status: string;
  app: string;
  version: string;
  environment: string;
  database: boolean;
  llm_configured: boolean;
}

export interface SymbolInfo {
  symbol: string;
  name: string;
  kind: string;
}

export interface AIChatResponse {
  content: string;
  provider_configured: boolean;
  model: string;
  latency_ms: number;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  meta?: string;
}
