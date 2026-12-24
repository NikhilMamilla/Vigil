import { useEffect, useState, type ReactNode } from 'react'
import * as api from '../api'
import { useT, type Key } from '../i18n'
import { istTime, rupees } from '../payment'
import { useKeepAlive, wakeService } from '../wake'
import { Heading } from './Heading'
import { UnreachableScreen } from './MessageScreen'
import { WakeScreen } from './WakeScreen'

const TIERS: api.Tier[] = ['allow', 'nudge', 'hold', 'block']
const BANDS: Key[] = ['band_0', 'band_1', 'band_2', 'band_3']

export function DashboardScreen() {
  const t = useT()
  const [loaded, setLoaded] = useState<{ data: api.Dashboard; at: string } | null>(null)
  const [state, setState] = useState<'waking' | 'loading' | 'ready' | 'failed'>('waking')
  useKeepAlive(state === 'ready')

  async function load(wakeFirst: boolean) {
    setState(wakeFirst ? 'waking' : 'loading')
    try {
      if (wakeFirst) {
        await wakeService()
        setState('loading')
      }
      const data = await api.fetchDashboard()
      setLoaded({ data, at: istTime(new Date().toISOString()) })
      setState('ready')
    } catch {
      setState('failed')
    }
  }
  useEffect(() => void load(true), []) // once, on start

  if (state === 'waking') return <WakeScreen />
  if (state === 'failed') return <UnreachableScreen onRetry={() => void load(true)} />
  if (!loaded) return <p role="status">{t('loading')}</p>

  const { summary, holds, payees, labels } = loaded.data
  // Raw payee ids can reveal the internal kind, so an unknown payee is never shown by id.
  const payee = (id: string) => labels[id] ?? t('dashUnknownPayee')
  const yesNo = (value: boolean) => t(value ? 'yes' : 'no')
  const busy = state === 'loading'

  return (
    <div className="dashboard">
      <div className="row dash-head">
        <div>
          <Heading>{t('dashTitle')}</Heading>
          <p>{t('dashDemo')}</p>
        </div>
        {/* aria-disabled, not disabled, so the button keeps keyboard focus during a refresh. */}
        <button className="primary" aria-disabled={busy} onClick={() => void (busy || load(false))}>
          {t('refresh')}
        </button>
      </div>
      <p role="status">{busy ? t('loading') : t('dashUpdated', { time: loaded.at })}</p>

      <section>
        <h2>{t('dashSummary')}</h2>
        {summary.payments_scored === 0 ? (
          <p>{t('dashNoPayments')}</p>
        ) : (
          <dl className="figures">
            <Figure name={t('dashScored')} value={summary.payments_scored} />
            {TIERS.map((tier) => (
              <Figure key={tier} name={t(`tier_${tier}`)} value={summary.tiers[tier]} />
            ))}
            <Figure name={t('outcome_cancelled')} value={summary.cancelled} />
            <Figure name={t('outcome_continued')} value={summary.continued} />
            <Figure name={t('dashReported')} value={summary.reported} />
            <Figure name={t('dashAvgLatency')} value={`${summary.avg_latency_ms} ms`} />
            <Figure name={t('dashP95Latency')} value={`${summary.p95_latency_ms} ms`} />
          </dl>
        )}
      </section>

      <section>
        <h2 id="dash-holds">{t('dashHolds')}</h2>
        <Table
          labelledBy="dash-holds"
          empty={t('dashNoHolds')}
          columns={[
            t('dashTime'), t('dashPayee'), t('dashAmount'), t('dashDecision'), t('dashReasons'), t('dashOutcome'), t('dashReported'),
          ]}
          rows={holds.map((h) => ({
            id: h.request_id,
            cells: [
              istTime(h.timestamp),
              payee(h.payee_id),
              rupees(h.amount_inr),
              <strong>{t(`tier_${h.tier}`)}</strong>,
              h.reason_codes.join(', ') || t('dashNone'),
              t(h.outcome ? `outcome_${h.outcome}` : 'outcome_pending'),
              yesNo(h.reported),
            ],
          }))}
        />
      </section>

      <section>
        <h2 id="dash-flagged">{t('dashFlagged')}</h2>
        <Table
          labelledBy="dash-flagged"
          empty={t('dashNoFlagged')}
          columns={[t('dashPayee'), t('dashReports30'), t('dashBand'), t('dashConfirmed')]}
          rows={payees.map((p) => ({
            id: p.payee_id,
            cells: [payee(p.payee_id), p.reports_30d, t(BANDS[p.risk_band]), yesNo(p.confirmed_scam)],
          }))}
        />
      </section>
      <a href="/">{t('backToApp')}</a>
    </div>
  )
}

function Figure({ name, value }: { name: string; value: ReactNode }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{value}</dd>
    </div>
  )
}

interface TableProps {
  labelledBy: string
  empty: string
  columns: string[]
  rows: { id: string; cells: ReactNode[] }[]
}

/** Rows stack on narrow screens. The explicit roles keep it a table for screen readers there. */
function Table({ labelledBy, empty, columns, rows }: TableProps) {
  if (!rows.length) return <p>{empty}</p>
  return (
    <table role="table" aria-labelledby={labelledBy}>
      <thead role="rowgroup">
        <tr role="row">
          {columns.map((name) => (
            <th key={name} role="columnheader" scope="col">
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody role="rowgroup">
        {rows.map((row) => (
          <tr key={row.id} role="row">
            {row.cells.map((cell, i) => (
              <td key={columns[i]} role="cell">
                <span className="cell-name" aria-hidden="true">
                  {columns[i]}
                </span>
                <span>{cell}</span>
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}
