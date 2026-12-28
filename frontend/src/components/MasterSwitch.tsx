import { useCallback, useEffect, useState } from 'react'
import { Octagon, Pause, Play } from 'lucide-react'
import clsx from 'clsx'
import { api } from '../utils/api'
import { fmtUsdSigned } from '../utils/format'
import { SYSTEM_LABEL, type SystemKey } from '../types/overview'
import type { CloseAllResult, MasterState } from '../types/journal'

const PHRASE = 'CLOSE ALL'
const label = (s: string) => SYSTEM_LABEL[s as SystemKey] ?? s

/** The two master switches (2026-12-28, the user: "A pause kill switch for all systems", "Kill switch for all open
 *  trades"): pause every book's new entries in one press, and close every open paper position after typing a phrase. */
export function MasterSwitch({ openCount, onChanged }: { openCount: number; onChanged: () => void }) {
  const [state, setState] = useState<MasterState | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [asking, setAsking] = useState(false)
  const [typed, setTyped] = useState('')
  const [result, setResult] = useState<CloseAllResult | null>(null)

  const load = useCallback(() => api.books.master().then(setState).catch(() => {}), [])
  useEffect(() => { load() }, [load])

  async function pause(paused: boolean) {
    setBusy(true); setError(null)
    try { setState(await api.books.masterPause(paused)); onChanged() }
    catch (e) { setError(e instanceof Error ? e.message : 'The switch failed') }
    finally { setBusy(false) }
  }
  async function closeAll() {
    setBusy(true); setError(null)
    try {
      const r = await api.books.closeAll(typed.trim())
      setResult(r); setState(r.master); setAsking(false); setTyped(''); onChanged()
    } catch (e) { setError(e instanceof Error ? e.message : 'Close all failed') }
    finally { setBusy(false) }
  }

  const paused = !!state?.paused
  return (
    <section className={clsx('card space-y-3', paused && 'border-amber-700/60')}>
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex-1 min-w-0">
          <div className="text-sm font-semibold text-white">Master switches</div>
          <p className="text-[11px] text-gray-500">
            {paused
              ? <>Paused{state?.at ? ` since ${new Date(state.at * 1000).toLocaleString()}` : ''}: {state?.books.length} book{state?.books.length === 1 ? '' : 's'} switched off by the pause. Open positions are still managed. Resume turns those books back on; a book that was already off stays off.</>
              : <>Pause all stops <b>new entries</b> in every book at once ({state ? `${state.on} of ${state.switchable} on` : '…'}). Open positions keep their stops and targets.</>}
          </p>
        </div>
        <button onClick={() => pause(!paused)} disabled={busy || !state}
          className={clsx('inline-flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-semibold disabled:opacity-50',
            paused ? 'bg-emerald-700 hover:bg-emerald-600 text-white' : 'bg-amber-700 hover:bg-amber-600 text-white')}>
          {paused ? <><Play className="w-3.5 h-3.5" /> Resume all</> : <><Pause className="w-3.5 h-3.5" /> Pause all</>}
        </button>
        <button onClick={() => { setAsking(true); setResult(null); setError(null) }} disabled={busy || openCount === 0}
          title={openCount === 0 ? 'No open positions' : undefined}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-semibold bg-red-800 hover:bg-red-700 text-white disabled:opacity-40">
          <Octagon className="w-3.5 h-3.5" /> Close all open trades{openCount ? ` (${openCount})` : ''}
        </button>
      </div>
      {error && <p className="text-xs text-red-400">{error}</p>}
      {asking && (
        <div className="rounded border border-red-800 bg-red-950/40 p-3 space-y-2 text-xs text-gray-300">
          <p>
            This closes <b>every open paper position in every book</b> at the live price ({openCount} now) and pauses every book so nothing
            re-opens. It cannot be undone. Live positions are not touched (use the <a href="#live" className="text-blue-300 hover:underline">Live tab</a>'s kill switch);
            pair books such as carry keep their own ledgers and are skipped.
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <label className="text-gray-400" htmlFor="close-all-phrase">Type {PHRASE} to confirm</label>
            <input id="close-all-phrase" value={typed} onChange={e => setTyped(e.target.value)} autoFocus autoComplete="off"
              className="bg-gray-900 border border-gray-700 rounded px-2 py-1 text-white w-32" />
            <button onClick={closeAll} disabled={busy || typed.trim() !== PHRASE}
              className="px-3 py-1 rounded bg-red-700 hover:bg-red-600 text-white font-semibold disabled:opacity-40">{busy ? 'Closing…' : 'Close everything'}</button>
            <button onClick={() => { setAsking(false); setTyped('') }} disabled={busy} className="px-3 py-1 rounded bg-gray-800 hover:bg-gray-700">Cancel</button>
          </div>
        </div>
      )}
      {result && (
        <div className="rounded border border-gray-700 bg-gray-900/60 p-3 text-xs text-gray-300 space-y-1">
          <p>Closed {result.closed.length} position{result.closed.length === 1 ? '' : 's'}, net <span className={result.net < 0 ? 'text-red-400' : 'text-emerald-400'}>{fmtUsdSigned(result.net)}</span>. Every book is paused.</p>
          {result.closed.length > 0 && <p className="text-gray-500">{result.closed.map(c => `${label(c.system)} ${c.symbol} ${fmtUsdSigned(c.pnl_usd)}`).join(' · ')}</p>}
          {result.skipped.length > 0 && <p className="text-amber-300">Not closed: {result.skipped.map(s => `${label(s.system)} ${s.symbol} (${s.why})`).join(' · ')}</p>}
        </div>
      )}
    </section>
  )
}
