import { useEffect, useState, type ReactNode } from 'react'
import contract from '../../../contracts/reason_codes.json'
import * as api from '../api'
import { Badge, TierBadge, type Tone } from '../Badge'
import { useT, type Key } from '../i18n'
import type { IconName } from '../Icons'
import { istTime, rupees } from '../payment'
import { useKeepAlive, wakeService } from '../wake'
import { Heading } from './Heading'
import { UnreachableScreen } from './MessageScreen'
import { WakeScreen } from './WakeScreen'

/** The API returns only codes here. The contract has their sentences, so far in English. */
const REASON: Record<string, string> = Object.fromEntries(contract.codes.map((c) => [c.code, c.en]))
const TIERS: api.Tier[] = ['allow', 'nudge', 'hold', 'block']
type Look = [Key, IconName, Tone]
const BANDS: Look[] = [
  ['band_0', 'shield-check', 'plain'],
  ['band_1', 'info', 'plain'],
  ['band_2', 'triangle-alert', 'stop'],
  ['band_3', 'octagon-alert', 'stop'],
]
const OUTCOMES: Record<'cancelled' | 'continued' | 'pending', Look> = {
  cancelled: ['outcome_cancelled', 'x', 'plain'],
  continued: ['outcome_continued', 'check', 'plain'],
  pending: ['outcome_pending', 'clock', 'plain'],
}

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
  const badge = ([word, icon, tone]: Look) => (
    <Badge icon={icon} tone={tone}>
      {t(word)}
    </Badge>
  )
  const yesNo = (value: boolean) => badge(value ? ['yes', 'check', 'plain'] : ['no', 'x', 'plain'])
  const busy = state === 'loading'

  return (
    <div className="dashboard">
      <Heading>{t('dashTitle')}</Heading>
      <p>{t('dashDemo')}</p>
      <div className="refresh">
        {/* aria-disabled, not disabled, so the button keeps keyboard focus during a refresh. */}
        <button className="primary" aria-disabled={busy} onClick={() => void (busy || load(false))}>
          {t('refresh')}
        </button>
        <p role="status">{busy ? t('loading') : t('dashUpdated', { time: loaded.at })}</p>
      </div>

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
          numeric={2}
          columns={[
            t('dashTime'), t('dashPayee'), t('dashAmount'), t('dashDecision'), t('dashReasons'), t('dashOutcome'), t('dashReported'),
          ]}
          rows={holds.map((h) => ({
            id: h.request_id,
            cells: [
              istTime(h.timestamp),
              payee(h.payee_id),
              rupees(h.amount_inr),
              <TierBadge tier={h.tier} />,
              h.reason_codes.length ? (
                <ul className="reason-list" lang="en">
                  {h.reason_codes.map((code) => (
                    <li key={code}>{REASON[code] ?? code}</li>
                  ))}
                </ul>
              ) : (
                t('dashNone')
              ),
              badge(OUTCOMES[h.outcome ?? 'pending']),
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
          numeric={1}
          columns={[t('dashPayee'), t('dashReports30'), t('dashBand'), t('dashConfirmed')]}
          rows={payees.map((p) => ({
            id: p.payee_id,
            cells: [payee(p.payee_id), p.reports_30d, badge(BANDS[p.risk_band]), yesNo(p.confirmed_scam)],
          }))}
        />
      </section>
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
  /** Index of the column that holds numbers. */
  numeric: number
  rows: { id: string; cells: ReactNode[] }[]
}

/** Scrolls sideways on narrow screens. It can take focus so that the arrow keys scroll it. */
function Table({ labelledBy, empty, columns, numeric, rows }: TableProps) {
  if (!rows.length) return <p>{empty}</p>
  const align = (i: number) => (i === numeric ? 'number' : undefined)
  return (
    <div className="table-scroll" role="region" aria-labelledby={labelledBy} tabIndex={0}>
      <table aria-labelledby={labelledBy}>
        <thead>
          <tr>
            {columns.map((name, i) => (
              <th key={name} scope="col" className={align(i)}>
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              {row.cells.map((cell, i) => (
                <td key={columns[i]} className={align(i)}>
                  <div>{cell}</div>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
