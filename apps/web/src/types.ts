export interface AuthUser {
  id: string;
  email: string;
  role: string;
  tenant_id: string;
  tenant_name: string;
  totp_enabled: boolean;
}

export interface TOTPSetup {
  secret: string;
  uri: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: AuthUser;
}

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
  notifications_configured: boolean;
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

export interface BacktestMetrics {
  initial_equity: number;
  final_equity: number;
  net_pnl: number;
  roi_pct: number;
  max_drawdown_pct: number;
  win_rate: number;
  profit_factor: number;
  expectancy: number;
  avg_r: number;
  trades_count: number;
  halted: boolean;
  halt_reason: string;
}

export interface BacktestTrade {
  symbol: string;
  side: string;
  entry_time: string;
  exit_time: string;
  entry_price: number;
  exit_price: number;
  qty: number;
  pnl: number;
  pnl_pct: number;
  r_multiple: number;
  exit_reason: string;
  fees: number;
  mae_r: number;
  mfe_r: number;
}

export interface BacktestResult {
  id: string;
  status: string;
  message: string;
  metrics: BacktestMetrics | null;
  equity_curve: { time: string; equity: number }[];
  trades: BacktestTrade[];
}

export interface BinanceAccount {
  id: string;
  label: string;
  testnet: boolean;
  masked_api_key: string;
  permissions_ok: boolean;
  created_at: string;
}

export interface BinanceTestResult {
  status: string;
  latency_ms: number;
  can_trade: boolean;
  can_withdraw: boolean | null;
  message: string;
}

export interface LivePosition {
  symbol: string;
  side: string;
  qty: number;
  entry_price: number;
  mark_price: number;
  liquidation_price: number;
  leverage: number;
  margin: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
  distance_to_liq_pct: number;
}

export interface BinanceOverview {
  label: string;
  testnet: boolean;
  total_wallet_balance: number;
  available_balance: number;
  total_unrealized_pnl: number;
  total_margin_balance: number;
  positions: LivePosition[];
  updated_at: string;
}

export interface Ticker {
  symbol: string;
  last_price: number;
  change_pct: number;
  high: number;
  low: number;
  volume: number;
  quote_volume: number;
  timestamp: string;
}

export interface MarketState {
  timeframe: string;
  trend: string;
  last_event: string | null;
  confidence: number;
}

export interface MarketConflict {
  conflict_type: string;
  severity: string;
  htf_timeframe: string;
  htf_trend: string;
  ltf_timeframe: string;
  ltf_trend: string;
}

export interface MarketContext {
  symbol: string;
  states: MarketState[];
  conflict: MarketConflict | null;
  updated_at: string;
}

export interface EngineEvaluation {
  symbol: string;
  timeframe: string;
  direction: string | null;
  decision: string;
  confidence: number;
  conflict: Record<string, string> | null;
  reasons: string[];
  facts: Record<string, unknown>;
  zones_count: number;
  profile: Record<string, unknown> | null;
}

export interface PaperAccount {
  id: string;
  initial_equity: number;
  equity: number;
  peak_equity: number;
  open_pnl: number;
  realized_pnl: number;
  daily_pnl_pct: number;
  drawdown_pct: number;
  risk_pct: number;
  leverage: number;
  rr: number;
  timeframe: string;
  is_running: boolean;
  halted: boolean;
  halt_reason: string;
  portfolio_heat_pct: number;
  max_positions: number;
  max_portfolio_heat_pct: number;
  max_daily_loss_pct: number;
  max_drawdown_pct: number;
  last_cycle_at: string | null;
  last_error: string | null;
}

export interface PaperPosition {
  id: string;
  symbol: string;
  side: string;
  qty: number;
  entry_price: number;
  stop_price: number;
  take_profit: number;
  mark_price: number;
  liquidation_price: number;
  leverage: number;
  margin: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
  distance_to_liq_pct: number;
  opened_at: string;
}

export interface PaperTrade {
  id: string;
  symbol: string;
  side: string;
  entry_price: number;
  exit_price: number;
  qty: number;
  pnl: number;
  pnl_pct: number;
  r_multiple: number;
  fees: number;
  reason: string;
  opened_at: string;
  closed_at: string;
}

export interface PaperApproval {
  id: string;
  symbol: string;
  timeframe: string;
  side: string;
  status: string;
  confidence: number;
  reasons: string[];
  payload: Record<string, unknown>;
  created_at: string;
  expires_at: string | null;
}

export interface PaperStats {
  trades_count: number;
  win_rate: number;
  profit_factor: number;
  avg_r: number;
  total_pnl: number;
}

export interface PaperState {
  account: PaperAccount;
  positions: PaperPosition[];
  approvals: PaperApproval[];
  trades: PaperTrade[];
  stats: PaperStats;
}

export interface ExecutionState {
  mode: "paper" | "live";
  armed_at: string | null;
  live_connected: boolean;
  live_label: string | null;
  live_testnet: boolean | null;
  max_notional_usdt: number;
  pending_live_approvals: number;
  open_live_positions: number;
  last_error: string | null;
}

export interface PaperEvent {
  id: string;
  severity: string;
  category: string;
  symbol: string | null;
  title: string;
  summary: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface DataCoverage {
  symbol: string;
  timeframe: string;
  files: number;
  rows: number;
  start: string;
  end: string;
}

export interface DataJob {
  id: string;
  symbol: string;
  timeframe: string;
  start: string;
  end: string;
  status: string;
  progress: number;
  error: string | null;
  created_at: string;
  updated_at: string;
}

export interface Approval {
  id: string;
  action: string;
  reason: string;
  payload: Record<string, unknown>;
  status: string;
  requested_by: string;
  created_at: string;
  expires_at: string | null;
  approved_by: string | null;
  result: Record<string, unknown>;
}
