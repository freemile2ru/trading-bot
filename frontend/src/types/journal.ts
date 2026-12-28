export interface DaySystem { system: string; net: number; trades: number; wins: number }
export interface DaySummary { net: number; trades: number; wins: number; fees: number; by_system: DaySystem[] }
export interface CalendarDay extends DaySummary { date: string }
export interface PnlCalendar {
  month: string; weekday_of_first: number; prev: string; next: string; today: string; first_month: string | null
  days: CalendarDay[]
  total: DaySummary & { days_traded: number; days_up: number; best: { date: string; net: number } | null; worst: { date: string; net: number } | null }
}
export interface JournalTrade {
  id: string; system: string; symbol: string; direction: 'long' | 'short'; opened_ts: number | null; closed_ts: number | null
  hold_min: number | null; entry_price: number | null; exit_price: number | null; risk_usd: number | null
  net_pnl: number | null; r: number | null; exit_reason: string | null; lane: string | null
}
export interface JournalEntry extends DaySummary {
  date: string; opened: number; note: string; loss_run: number; running_net?: number
  sides: Record<'long' | 'short', { trades: number; net: number }>
  exits: { reason: string; trades: number; net: number }[]
  best: JournalTrade | null; worst: JournalTrade | null
  closed_trades?: JournalTrade[]; opened_trades?: JournalTrade[]
}
export interface JournalPage { entries: JournalEntry[]; more: boolean; next_before: string | null }
export interface MasterState { paused: boolean; at: number | null; books: string[]; on: number; switchable: number }
export interface CloseAllResult {
  closed: { system: string; symbol: string; direction: string; pnl_usd: number }[]
  skipped: { system: string; symbol: string; why: string }[]
  net: number; master: MasterState
}
