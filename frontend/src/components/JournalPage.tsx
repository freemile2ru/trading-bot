import { useCallback, useEffect, useState } from 'react'
import { BookOpen, ChevronDown, ChevronRight } from 'lucide-react'
import clsx from 'clsx'
import { api } from '../utils/api'
import { fmtUsdSigned } from '../utils/format'
import { SYSTEM_LABEL, type SystemKey } from '../types/overview'
import type { JournalEntry, JournalTrade } from '../types/journal'
import { PnlCalendar } from './PnlCalendar'

const label = (s: string) => SYSTEM_LABEL[s as SystemKey] ?? s
const coin = (s: string) => s.replace(/USDT$/, '')
const reason = (r: string) => r.replace(/_/g, ' ')
const hhmm = (ts: number | null) => (ts ? new Date(ts * 1000).toISOString().slice(11, 16) : '—')
const weekday = (d: string) => new Date(`${d}T00:00:00Z`).toLocaleString(undefined, { weekday: 'long', timeZone: 'UTC' })
const cls = (n: number | null | undefined) => ((n ?? 0) < 0 ? 'text-red-400' : (n ?? 0) > 0 ? 'text-emerald-400' : 'text-gray-300')

/** The day in sentences, written from the numbers: what a hand-kept journal would open with. */
function story(e: JournalEntry): string[] {
  const out: string[] = []
  if (!e.trades) {
    out.push(e.opened ? `Nothing closed. ${e.opened} position${e.opened > 1 ? 's' : ''} opened.` : 'No trade opened or closed.')
    return out
  }
  out.push(`${e.trades} trade${e.trades > 1 ? 's' : ''} closed, ${e.wins} won (${Math.round(e.wins / e.trades * 100)}%), net ${fmtUsdSigned(e.net)} after ${fmtUsdSigned(-e.fees)} of fees. ${e.opened} opened.`)
  const { long, short } = e.sides
  if (long.trades && short.trades) out.push(`Longs ${fmtUsdSigned(long.net)} on ${long.trades}, shorts ${fmtUsdSigned(short.net)} on ${short.trades}.`)
  else out.push(`All ${long.trades ? 'longs' : 'shorts'}.`)
  if (e.best) out.push(`Best: ${coin(e.best.symbol)} ${e.best.direction} on ${label(e.best.system)}, ${fmtUsdSigned(e.best.net_pnl)}${e.best.exit_reason ? ` (${reason(e.best.exit_reason)})` : ''}.`)
  if (e.worst) out.push(`Worst: ${coin(e.worst.symbol)} ${e.worst.direction} on ${label(e.worst.system)}, ${fmtUsdSigned(e.worst.net_pnl)}${e.worst.exit_reason ? ` (${reason(e.worst.exit_reason)})` : ''}.`)
  if (e.loss_run >= 3) out.push(`${e.loss_run} losses in a row at one point.`)
  return out
}

function Trades({ rows, by }: { rows: JournalTrade[]; by: 'closed_ts' | 'opened_ts' }) {
  if (!rows.length) return <p className="text-xs text-gray-500">None.</p>
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead><tr className="text-gray-500 text-left">
          <th className="font-normal py-1">UTC</th><th className="font-normal">System</th><th className="font-normal">Coin</th><th className="font-normal">Side</th>
          <th className="font-normal text-right">Risk</th><th className="font-normal text-right">Net</th><th className="font-normal text-right">R</th><th className="font-normal pl-3">Exit</th>
        </tr></thead>
        <tbody>
          {rows.map(t => (
            <tr key={`${t.system}:${t.id}`} className="border-t border-gray-800">
              <td className="py-1 tabular-nums text-gray-400">{hhmm(t[by])}</td>
              <td className="text-gray-300">{label(t.system)}{t.lane ? <span className="text-gray-500"> · {t.lane}</span> : null}</td>
              <td className="text-gray-200 font-semibold">{coin(t.symbol)}</td>
              <td className={t.direction === 'long' ? 'text-emerald-400' : 'text-red-400'}>{t.direction}</td>
              <td className="text-right tabular-nums text-gray-400">{t.risk_usd ? `$${t.risk_usd.toFixed(0)}` : '—'}</td>
              <td className={clsx('text-right tabular-nums font-semibold', cls(t.net_pnl))}>{t.closed_ts ? fmtUsdSigned(t.net_pnl) : 'open'}</td>
              <td className="text-right tabular-nums text-gray-400">{t.closed_ts && t.r != null ? t.r.toFixed(2) : '—'}</td>
              <td className="pl-3 text-gray-400">{t.exit_reason ? reason(t.exit_reason) : '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Entry({ entry, startOpen }: { entry: JournalEntry; startOpen: boolean }) {
  const [open, setOpen] = useState(startOpen)
  const [full, setFull] = useState<JournalEntry | null>(null)
  const [note, setNote] = useState(entry.note)
  const [saved, setSaved] = useState(entry.note)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!open || full) return
    api.trades.journalDay(entry.date).then(setFull).catch(e => setError(e instanceof Error ? e.message : 'Could not load the day'))
  }, [open, full, entry.date])

  async function save() {
    setSaving(true); setError(null)
    try { const r = await api.trades.journalNote(entry.date, note); setSaved(r.note); setNote(r.note) }
    catch (e) { setError(e instanceof Error ? e.message : 'Could not save the note') }
    finally { setSaving(false) }
  }

  return (
    <section id={`journal-${entry.date}`} className="card space-y-3">
      <button onClick={() => setOpen(o => !o)} aria-expanded={open} className="w-full flex flex-wrap items-baseline gap-x-4 gap-y-1 text-left">
        {open ? <ChevronDown className="w-4 h-4 text-gray-500 self-center" /> : <ChevronRight className="w-4 h-4 text-gray-500 self-center" />}
        <span className="font-bold text-white">{entry.date}</span>
        <span className="text-xs text-gray-500">{weekday(entry.date)}</span>
        <span className={clsx('font-bold tabular-nums', cls(entry.net))}>{entry.trades ? fmtUsdSigned(entry.net) : '—'}</span>
        <span className="text-xs text-gray-400">{entry.trades} closed · {entry.opened} opened</span>
        {saved && <span className="text-xs text-blue-300">note</span>}
        {entry.running_net != null && <span className="ml-auto text-xs text-gray-500">running total <span className={clsx('tabular-nums', cls(entry.running_net))}>{fmtUsdSigned(entry.running_net, 0)}</span></span>}
      </button>

      <ul className="text-sm text-gray-300 space-y-0.5 pl-8">{story(entry).map((s, i) => <li key={i}>{s}</li>)}</ul>

      {open && (
        <div className="pl-8 space-y-4">
          {entry.by_system.length > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div>
                <h3 className="text-xs font-semibold text-gray-400 mb-1">By system</h3>
                <table className="w-full text-xs"><tbody>
                  {[...entry.by_system].sort((a, b) => b.net - a.net).map(s => (
                    <tr key={s.system} className="border-t border-gray-800">
                      <td className="py-1 text-gray-200">{label(s.system)}</td>
                      <td className="text-right tabular-nums text-gray-400">{s.wins} of {s.trades} won</td>
                      <td className={clsx('text-right tabular-nums font-semibold', cls(s.net))}>{fmtUsdSigned(s.net)}</td>
                    </tr>
                  ))}
                </tbody></table>
              </div>
              <div>
                <h3 className="text-xs font-semibold text-gray-400 mb-1">By exit</h3>
                <table className="w-full text-xs"><tbody>
                  {entry.exits.map(x => (
                    <tr key={x.reason} className="border-t border-gray-800">
                      <td className="py-1 text-gray-200">{reason(x.reason)}</td>
                      <td className="text-right tabular-nums text-gray-400">{x.trades}</td>
                      <td className={clsx('text-right tabular-nums font-semibold', cls(x.net))}>{fmtUsdSigned(x.net)}</td>
                    </tr>
                  ))}
                </tbody></table>
              </div>
            </div>
          )}
          <div>
            <h3 className="text-xs font-semibold text-gray-400 mb-1">Closed, in order</h3>
            {full ? <Trades rows={full.closed_trades ?? []} by="closed_ts" /> : <div className="h-10 animate-pulse bg-gray-800/50 rounded" />}
          </div>
          {full && (full.opened_trades?.length ?? 0) > 0 && (
            <div>
              <h3 className="text-xs font-semibold text-gray-400 mb-1">Opened</h3>
              <Trades rows={full.opened_trades ?? []} by="opened_ts" />
            </div>
          )}
          <div>
            <label htmlFor={`note-${entry.date}`} className="text-xs font-semibold text-gray-400">Your note</label>
            <textarea id={`note-${entry.date}`} value={note} onChange={e => setNote(e.target.value)} rows={3} maxLength={4000}
              placeholder="What happened, what you saw, what to do differently."
              className="mt-1 w-full bg-gray-900 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-100 placeholder:text-gray-600" />
            <div className="flex items-center gap-3 mt-1">
              <button onClick={save} disabled={saving || note.trim() === saved} className="px-3 py-1 rounded bg-blue-700 hover:bg-blue-600 text-white text-xs font-semibold disabled:opacity-40">{saving ? 'Saving…' : 'Save note'}</button>
              {error && <span className="text-xs text-red-400">{error}</span>}
            </div>
          </div>
        </div>
      )}
      {!open && saved && <p className="pl-8 text-sm text-blue-200/90 whitespace-pre-wrap">{saved}</p>}
    </section>
  )
}

/** The Journal tab (2026-12-28, the user: "Create a journal tab that logs and displays daily trading journal"): the
 *  month's calendar, then one entry per day written from that day's trades, each with room for a note. */
export function JournalPage() {
  const [entries, setEntries] = useState<JournalEntry[] | null>(null)
  const [next, setNext] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loadingMore, setLoadingMore] = useState(false)
  const [focus, setFocus] = useState<string | null>(null)

  const load = useCallback(() => api.trades.journal({ days: 14 })
    .then(p => { setEntries(p.entries); setNext(p.next_before); setError(null) })
    .catch(e => setError(e instanceof Error ? e.message : 'Could not load the journal')), [])
  useEffect(() => { load() }, [load])

  async function more(until?: string) {
    if (!next) return
    setLoadingMore(true)
    try {
      let before: string | null = next
      let got: JournalEntry[] = []
      // Keep paging until the day asked for is on the page (a click on an older calendar day).
      do {
        const p = await api.trades.journal({ days: 30, before: before ?? undefined })
        got = got.concat(p.entries); before = p.next_before
      } while (until && before && before > until)
      setEntries(e => (e ?? []).concat(got)); setNext(before)
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not load more') }
    finally { setLoadingMore(false) }
  }

  async function openDay(date: string) {
    if (entries && !entries.some(e => e.date === date) && next && date < next) await more(date)
    setFocus(date)
    requestAnimationFrame(() => document.getElementById(`journal-${date}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
  }

  // A link from the Trades tab's calendar: #journal/2026-12-04 opens that day's entry.
  const [wanted] = useState(() => { const d = window.location.hash.split('/')[1]; return /^\d{4}-\d{2}-\d{2}$/.test(d ?? '') ? d : null })
  const [jumped, setJumped] = useState(false)
  useEffect(() => {
    if (wanted && entries && !jumped) { setJumped(true); openDay(wanted) }
  })

  return (
    <div className="space-y-4">
      <section className="card flex items-center gap-3">
        <BookOpen className="w-5 h-5 text-blue-400" />
        <div>
          <div className="text-sm font-semibold text-white">Journal</div>
          <p className="text-[11px] text-gray-500">One entry per UTC day, written from that day's trades across every book: what closed, where the day was made or lost, and your own note. Click a calendar day to jump to its entry.</p>
        </div>
      </section>
      <PnlCalendar onOpenDay={openDay} />
      {error && <p className="text-xs text-red-400">{error}</p>}
      {!entries ? [0, 1, 2].map(i => <div key={i} className="card h-28 animate-pulse" />)
        : entries.length === 0 ? <div className="card text-sm text-gray-500">No trades yet, so nothing to journal.</div>
        : entries.map((e, i) => <Entry key={`${e.date}:${focus === e.date}`} entry={e} startOpen={focus === e.date || (focus === null && i === 0)} />)}
      {next && <button onClick={() => more()} disabled={loadingMore} className="w-full py-2 rounded bg-gray-800 hover:bg-gray-700 text-xs text-gray-300 disabled:opacity-50">{loadingMore ? 'Loading…' : 'Older days'}</button>}
    </div>
  )
}
