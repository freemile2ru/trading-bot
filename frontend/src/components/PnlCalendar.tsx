import { useEffect, useState } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import clsx from 'clsx'
import { api } from '../utils/api'
import { fmtUsdSigned } from '../utils/format'
import { SYSTEM_LABEL, type SystemKey } from '../types/overview'
import type { CalendarDay, PnlCalendar as Cal } from '../types/journal'

const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const label = (s: string) => SYSTEM_LABEL[s as SystemKey] ?? s
const monthName = (m: string) => new Date(`${m}-01T00:00:00Z`).toLocaleString(undefined, { month: 'long', year: 'numeric', timeZone: 'UTC' })
const compact = (n: number) => {
  const a = Math.abs(n)
  const body = a >= 10_000 ? `${(a / 1000).toFixed(1)}k` : a.toLocaleString(undefined, { maximumFractionDigits: 0 })
  return `${n > 0 ? '+' : n < 0 ? '−' : ''}$${body}`
}

/** A month of realised P&L, one cell per UTC day (2026-12-28, the user: "Calendar that keeps track of daily PNL and
 *  option to click and expand to view breakdown by system"). A trade sits on the day it closed; click a day for its
 *  split by system. Colour is the sign, its strength the size against the month's largest day. */
export function PnlCalendar({ system, mode, includeRetired, onOpenDay }: {
  system?: string; mode?: string; includeRetired?: boolean; onOpenDay?: (date: string) => void
}) {
  const [month, setMonth] = useState<string | undefined>(undefined)
  const [data, setData] = useState<Cal | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [picked, setPicked] = useState<string | null>(null)

  useEffect(() => {
    let stale = false
    const load = () => api.trades.calendar({ month, system: system || undefined, mode: mode || undefined, include_retired: includeRetired })
      .then(d => { if (!stale) { setData(d); setError(null) } })
      .catch(e => { if (!stale) setError(e instanceof Error ? e.message : 'Could not load the calendar') })
    load()
    const id = setInterval(load, 60_000)
    return () => { stale = true; clearInterval(id) }
  }, [month, system, mode, includeRetired])

  if (error && !data) return <div className="card text-sm text-red-400">{error}</div>
  if (!data) return <div className="card h-96 animate-pulse" />

  const scale = Math.max(1, ...data.days.map(d => Math.abs(d.net)))
  const day = data.days.find(d => d.date === picked) ?? null
  const t = data.total
  const atEnd = data.month >= data.today.slice(0, 7)
  const atStart = !!data.first_month && data.month <= data.first_month
  return (
    <section className="card space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <button onClick={() => { setMonth(data.prev); setPicked(null) }} disabled={atStart} aria-label="Previous month"
          className="p-1 rounded bg-gray-800 hover:bg-gray-700 disabled:opacity-30"><ChevronLeft className="w-4 h-4" /></button>
        <h2 className="font-bold text-white w-40 text-center">{monthName(data.month)}</h2>
        <button onClick={() => { setMonth(data.next); setPicked(null) }} disabled={atEnd} aria-label="Next month"
          className="p-1 rounded bg-gray-800 hover:bg-gray-700 disabled:opacity-30"><ChevronRight className="w-4 h-4" /></button>
        <div className="ml-auto flex flex-wrap items-baseline gap-x-5 gap-y-1 text-xs text-gray-400">
          <span>Month <b className={clsx('text-sm tabular-nums', t.net < 0 ? 'text-red-400' : t.net > 0 ? 'text-emerald-400' : 'text-gray-300')}>{fmtUsdSigned(t.net)}</b></span>
          <span>{t.trades} trades · {t.trades ? Math.round(t.wins / t.trades * 100) : 0}% won</span>
          <span>{t.days_up} of {t.days_traded} days up</span>
          {t.best && <span>best {t.best.date.slice(5)} <span className="text-emerald-400 tabular-nums">{fmtUsdSigned(t.best.net, 0)}</span></span>}
          {t.worst && t.worst.net < 0 && <span>worst {t.worst.date.slice(5)} <span className="text-red-400 tabular-nums">{fmtUsdSigned(t.worst.net, 0)}</span></span>}
        </div>
      </div>

      <div className="grid grid-cols-7 gap-1 text-[11px]">
        {WEEKDAYS.map(w => <div key={w} className="text-center text-gray-500 font-semibold py-1">{w}</div>)}
        {Array.from({ length: data.weekday_of_first }).map((_, i) => <div key={`pad${i}`} />)}
        {data.days.map(d => {
          const strength = d.trades ? 0.12 + 0.5 * Math.abs(d.net) / scale : 0
          const future = d.date > data.today
          return (
            <button key={d.date} onClick={() => setPicked(p => (p === d.date ? null : d.date))} disabled={!d.trades}
              aria-pressed={picked === d.date} aria-label={`${d.date}: ${d.trades ? `${fmtUsdSigned(d.net)} on ${d.trades} trades` : 'no trades closed'}`}
              style={d.trades ? { backgroundColor: d.net >= 0 ? `rgba(16,185,129,${strength})` : `rgba(239,68,68,${strength})` } : undefined}
              className={clsx('h-16 sm:h-20 rounded border text-left p-1.5 flex flex-col transition-colors',
                picked === d.date ? 'border-blue-400' : d.date === data.today ? 'border-gray-500' : 'border-gray-800',
                !d.trades && 'bg-gray-900/40 cursor-default', future && 'opacity-40')}>
              <span className="text-gray-400 tabular-nums">{Number(d.date.slice(8))}</span>
              {d.trades > 0 && <>
                <span className={clsx('mt-auto font-bold tabular-nums text-xs sm:text-sm', d.net < 0 ? 'text-red-300' : 'text-emerald-300')}>{compact(d.net)}</span>
                <span className="text-[10px] text-gray-400">{d.trades} trade{d.trades > 1 ? 's' : ''}</span>
              </>}
            </button>
          )
        })}
      </div>
      <p className="text-[11px] text-gray-500">Realised, after fees and funding, on the UTC day each trade closed. Open positions are not counted. Click a day for the split by system.</p>

      {day && <DayBreakdown day={day} onOpenDay={onOpenDay} />}
    </section>
  )
}

function DayBreakdown({ day, onOpenDay }: { day: CalendarDay; onOpenDay?: (date: string) => void }) {
  const biggest = Math.max(1, ...day.by_system.map(s => Math.abs(s.net)))
  return (
    <div className="rounded border border-gray-700 bg-gray-900/60 p-3 space-y-2">
      <div className="flex flex-wrap items-baseline gap-3 text-sm">
        <span className="font-semibold text-white">{day.date}</span>
        <span className={clsx('font-bold tabular-nums', day.net < 0 ? 'text-red-400' : 'text-emerald-400')}>{fmtUsdSigned(day.net)}</span>
        <span className="text-xs text-gray-400">{day.trades} trades · {day.wins} won · fees {fmtUsdSigned(-day.fees)}</span>
        {onOpenDay && <button onClick={() => onOpenDay(day.date)} className="ml-auto text-xs text-blue-300 hover:underline">Open in the journal</button>}
      </div>
      <table className="w-full text-xs">
        <thead><tr className="text-gray-500 text-left"><th className="font-normal py-1">System</th><th className="font-normal text-right">Trades</th><th className="font-normal text-right">Won</th><th className="font-normal text-right">Net</th><th className="w-2/5" /></tr></thead>
        <tbody>
          {[...day.by_system].sort((a, b) => b.net - a.net).map(s => (
            <tr key={s.system} className="border-t border-gray-800">
              <td className="py-1 text-gray-200">{label(s.system)}</td>
              <td className="text-right tabular-nums text-gray-400">{s.trades}</td>
              <td className="text-right tabular-nums text-gray-400">{s.wins}</td>
              <td className={clsx('text-right tabular-nums font-semibold', s.net < 0 ? 'text-red-400' : 'text-emerald-400')}>{fmtUsdSigned(s.net)}</td>
              <td className="pl-3"><span className={clsx('block h-1.5 rounded', s.net < 0 ? 'bg-red-500/70' : 'bg-emerald-500/70')} style={{ width: `${Math.max(2, Math.abs(s.net) / biggest * 100)}%` }} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
