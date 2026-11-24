import type { EquityPoint, OracleResult, PaperTrade, Portfolio } from './oracle'

export interface Setup {
  name: string
  label: string
  direction: 'long' | 'short'
  strength: number
  reasons: string[]
  timeframe: string
}

export interface FaComponent {
  score: number
  note: string
}

export interface Fundamentals {
  score: number
  label: 'bullish' | 'bearish' | 'neutral'
  components: Record<string, FaComponent>
  market_cap_rank: number | null
  rs_vs_btc_24h: number
}

export interface ScanTriggers {
  bb_squeeze: boolean
  divergence: string
  volume_ratio: number
  near_level: boolean
  distance_to_level_pct: number
  atr_pct: number
  tf_labels: Record<string, string | null>
}

export interface ScanRow {
  symbol: string
  base: string
  name: string | null
  rank: number | null
  price: number
  change_1h: number | null
  change_24h: number | null
  change_7d: number | null
  conviction: number
  direction: 'long' | 'short' | 'neutral'
  confidence: number
  composite_score: number
  ta_score: number
  fa: Fundamentals
  setups: Setup[]
  conviction_detail: {
    conviction: number
    setup_multiplier: number
    aligned_setups: string[]
    opposing_setups: string[]
  }
  regime: string
  /** Scraped-news reading (news/scoring.py); absent on rows from before it existed. */
  news?: { score: number | null; burst: number | null; stories_6h: number | null }
  best_timeframe: string | null
  tf_alignment: { multiplier: number; bullish_tfs: number; bearish_tfs: number; total_tfs: number }
  hold_duration: string | null
  levels: { stop_loss: number; take_profit_1: number; take_profit_2: number }
  triggers: ScanTriggers
  scanned_at: number
  tier: 'full' | 'light'
}

export interface FiredSignal {
  symbol: string
  base: string
  action: 'BUY' | 'SELL'
  confidence: number
  conviction: number
  entry_price: number
  stop_loss: number | null
  take_profit_1: number | null
  take_profit_2: number | null
  hold_duration: string | null
  timeframe: string | null
  setups: Setup[]
  fa_label: string
  regime: string
  thesis: string
  risk_factors: string | string[]
  alerts: string[]
  fired_at: number
  oracle: OracleResult
}

export interface WatchlistEntry {
  symbol: string
  added_at: number
  last_seen: number
  conviction: number
  reasons: string[]
  checks_below: number
  pinned: boolean
}

export interface ScannerStatus {
  running: string[]
  last_general: number
  last_watchlist: number
  general_interval: number
  watchlist_interval: number
  subscribers: number
  /** The firing bar: |conviction| and confidence a scan needs before Claude is asked. */
  min_conviction?: number
  min_confidence?: number
}

export interface SelectionEntry {
  symbol: string
  base: string
  tradeability: number
  rank: number
  selected: boolean
  range_pct: number
  quote_volume: number
}

export interface ScanSnapshot {
  rows: ScanRow[]
  fired: FiredSignal[]
  watchlist: WatchlistEntry[]
  updated_at: number | null
  universe_size: number
  pool_size?: number
  selection?: SelectionEntry[]
  next_sweep_at?: number
  llm_budget_used?: number
  llm_budget_total?: number
  scanner?: ScannerStatus
}

export interface WatchlistChange {
  entries: WatchlistEntry[]
  added: { symbol: string; reasons?: string[] }[]
  removed: { symbol: string; reason: string }[]
}

// ── Autotrader (autonomous experiment, separate wallet) ─────────────────────────

export interface AutoTrade extends PaperTrade {
  /** Which lane placed it: ta (scanner + Claude), events, unlocks, weekly — see autotrader/lanes.py. */
  lane?: string
  lane_mult?: number
  lane_why?: string
  expires_at?: number
  entry_score?: number
  entry_reasons?: string[]
  conviction_at_entry?: number
  armed_minutes?: number
  stop_moved?: boolean
  original_stop_loss?: number
  exit_note?: string
  confirmed_by?: 'claude' | 'scanner_signal'
  claude_confidence?: number
  claude_thesis?: string
  entry_type?: 'market' | 'limit'
  claude_entry?: number | null
  limit_price?: number
  adjustments?: TradeAdjustment[]
  last_review?: { ts: number; action: 'add' | 'reduce' | 'hold'; reason: string }
  realized_pnl_usd?: number
  initial_quantity?: number
}

export interface TradeAdjustment {
  ts: number
  action: 'add' | 'reduce'
  kind: 'pyramid' | 'average_down' | 'de_risk' | 'bank' | 'trim' | null
  price: number
  quantity: number
  reason: string
  new_stop: number | null
  quantity_after: number
  avg_entry_after: number
}

export interface AutoOrder {
  id: string
  symbol: string
  direction: 'long' | 'short'
  limit_price: number
  stop_loss: number
  take_profit_1: number
  take_profit_2: number
  size_pct: number
  placed_at: number
  expires_at: number
  status: 'pending' | 'filled' | 'cancelled'
  close_reason?: string
  resolved_at?: number
  current_price: number | null
  claude_entry?: number | null
  claude_confidence?: number
  market_price_at_decision?: number
  fill_price?: number
  plan?: { note: string; gap_pct: number; margin_pct: number }
}

export type AutoStatus =
  | 'in_trade' | 'order_pending' | 'busy_elsewhere' | 'confirming' | 'armed' | 'vetoed' | 'blocked' | 'cooldown' | 'watching'

export interface AutoSymbolState {
  symbol: string
  base: string
  price: number
  conviction: number
  status: AutoStatus
  direction?: 'long' | 'short' | null
  score?: number
  reasons: string[]
  armed_at?: number | null
  updated_at: number
}

export interface LaneCell { n: number; avg_r: number | null; net_r: number }

export interface AutoSummary extends Omit<Portfolio, 'open_trades' | 'closed_trades'> {
  open_trades: AutoTrade[]
  closed_trades: AutoTrade[]
  outcomes: {
    win: number; loss: number; expired: number; breakeven: number; flip: number; left_watchlist: number
    stale?: number; trailing_stop?: number
  }
  orders: AutoOrder[]
  order_history: AutoOrder[]
  order_stats: { filled: number; cancelled: number }
  states: AutoSymbolState[]
  enabled: boolean
  paused: boolean
  benchmark: { initial_balance: number; equity_history: EquityPoint[] }
  config: {
    entry_score: number
    min_conviction: number
    risk_pct: number
    tp1_r: number
    tp2_r: number
    cooldown_seconds: number
    min_claude_confidence: number
    veto_seconds: number
    llm_budget_used: number
    llm_budget_total: number
    llm_budget_warn: number
    max_open_risk_pct: number
    open_risk_pct: number
    maker_entries?: boolean
  }
  /** Maker entries vs the market entries they replaced (their shadow twins). */
  maker?: {
    enabled: boolean; placed: number; filled: number; missed: number; fill_rate_pct: number | null
    avg_price_improvement_bps: number | null
    filled_vs_twin: { trades: number; maker_r: number | null; market_twin_r: number | null }
    missed_twin_r: { trades: number; avg_r: number | null }
    net_r_vs_market: number | null
    pullback_r?: number | null; books?: string[]
  }
  /** The same report for pullback entries only (since 2026-10-19). */
  pullback?: AutoSummary['maker']
  /** Event shorts mirrored from the event book (coin short + BTC hedge, as one result). */
  events?: { enabled: boolean; leg_pct: number; open: number; closed: number; wins: number; net_usd: number }
  /** Forced daily entries (at least one trade a day), measured on their own. */
  daily_min?: { enabled: boolean; hours: number; risk_x: number; closed: number; wins: number; avg_r: number | null; net_usd: number; open: number }
  /** Dry-market widening: after `hours` idle the scanner covers `universe` coins and every one is a candidate. */
  dry?: { active: boolean; idle_h: number; hours: number; universe: number | null }
  /** Lanes: the scanner path beside mirrors of the evidence books, each sized by its record in the current regime. */
  lanes?: {
    regime: string; regime_label: string | null; rule: string; cell_n: number; min_n: number; measure_x: number
    net_cap_pct?: number; net_exposure_usd?: number
    /** The reversal lane's sizing (autotrader/sizing.py) and hold check (autotrader/hold_check.py), 2026-11-09. */
    sizing?: { rule: string; risk_pct: number; stop_atr: number; leg_cap_pct: number; heat_cap_pct: number; heat_used_usd: number; lock_arm_pct: number }
    hold?: { rule: string; grace_h: number; horizon_h: number; hard_cap_h: number }
    reversal_audit?: { n: number; actual: number; old_lock_cf: number; new_lock_cf: number; sized_n: number; sized_pnl: number
                       by_exit: Record<string, { n: number; pnl: number; wins: number }>
                       tight_lock?: LockShadow; lock_shadows?: Record<string, LockShadow> }
    /** The side switch (2026-11-17): listed books open no long until their refused longs earn the side back. */
    sides?: { rule: string; back_n: number; back_pct: number
              books: Record<string, { longs_off: boolean; record: { n: number; settled: number; mean_pct: number | null; halves_pct: (number | null)[]; wins: number; earned: boolean } }> }
    /** The long regime (trading/long_regime.py, 2026-11-23): longs open only while BTC trends up. */
    long_regime?: { rule: string; rule_text: string; evidence: string
                    now: { open: boolean; bull: boolean | null; rule: string; why: string; btc_trend?: string | null; btc_7d_pct?: number | null }
                    record: { refused: number; settled: number; mean_pct: number | null; wins: number } }
    /** The shared short heat (trading/short_heat.py, 2026-11-23): open short risk at the stops across auto, prop and the index leg; the composite has its own cap (own_cap_books, 2026-11-24). */
    short_heat?: { on: boolean; cap_pct: number; cap_usd: number; heat_usd: number; by_book: Record<string, number>; limits_usd: Record<string, number>
                   skipped: number; recent: { ts: number; book: string; symbol: string; risk_usd: number; heat_usd: number; limit_usd: number }[] }
    /** The short gate (trading/short_gate.py, 2026-11-20): the directional short books open no short while BTC rises, nor
     *  (2026-11-23) on a thrust day — breadth_min of the large coins up over 24h. `flip` is the refused names bought instead. */
    short_gate?: { rule: string; rule_text: string; breadth_min?: number; back_n: number; back_pct: number; evidence: string
                   now: { open: boolean; rule: string; why: string; cause?: 'trend' | 'thrust' | null; btc_trend?: string | null; btc_7d_pct?: number | null; breadth_24h?: number | null }
                   record: { refused: number; settled: number; verdict: string; wrong: boolean
                             last: { n: number; mean_pct?: number; sum_pct?: number; wins?: number; t?: number | null }
                             flip?: { n: number; mean_pct?: number; sum_pct?: number; wins?: number; t?: number | null }
                             by_cause?: Record<string, { n: number; mean_pct?: number; sum_pct?: number; wins?: number; t?: number | null }> } }
    /** The reversal signal's index leg (experiments/reversal_index.py, 2026-11-17): paired with the coin legs of each slot, in R. */
    index_leg?: { n: number; verdict_n: number; min_gap_r: number; verdict: string; open: number; stop_pct: number
                  index: { n: number; mean: number | null; t: number | null }; coin: { n: number; mean: number | null; t: number | null }
                  diff: { n: number; mean: number | null; t: number | null }; halves: (number | null)[]; index_pnl: number; coin_pnl: number }
    lanes: { lane: string; label: string; mult: number; why: string; open: number; enabled?: boolean
             all: LaneCell; regime_cell: LaneCell; regimes: Record<string, LaneCell>
             sides?: Record<'long' | 'short', { mult: number; all: LaneCell; regime: LaneCell }> }[]
  }
  updated_at: number
}

/** GET /api/signals/coins — per coin: signal tally and every open position across systems. */
export interface CoinTrade {
  system: 'main' | 'auto'
  mode: 'paper' | 'live'
  direction: 'long' | 'short'
  entry: number
  pnl_usd?: number | null
  pending?: boolean
  opened_at?: string
}
export interface CoinStatus {
  signals: { d1: number; d7: number; total: number; buys: number; sells: number; last: number } | null
  trades: CoinTrade[]
}

/** A profit-lock variant shadowed beside every sized reversal leg (autotrader/lanes.tight_lock_verdict). */
export interface LockShadow {
  policy: string; label?: string; arm_pct: number; keep: number; n: number; needed: number; min_r: number; actual_usd: number; shadow_usd: number
  delta_r?: number; t?: number | null; halves_r?: (number | null)[]; verdict: string
}
