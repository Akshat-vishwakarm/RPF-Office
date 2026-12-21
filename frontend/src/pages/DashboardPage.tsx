import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  Activity,
  Briefcase,
  CalendarClock,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  ShieldCheck,
  Stethoscope,
  UserCheck,
  UserMinus,
  Users,
} from 'lucide-react'

import { useAuth } from '../hooks/useAuth'
import { apiRequest } from '../services/api'
import type { DashboardData } from '../types/api'
import { formatLocaleDate, formatLocaleDateTime, todayIsoDate } from '../utils/date'
import { StatusBadge } from '../components/StatusBadge'
import { Button, Card, EmptyState, ErrorBanner, Input, TableSkeleton } from '../components/ui/Primitives'

export function DashboardPage() {
  const { t, i18n } = useTranslation()
  const { activePostId } = useAuth()
  const [summaryDate, setSummaryDate] = useState<string>(todayIsoDate())

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['dashboard', summaryDate, activePostId],
    queryFn: () => {
      const params = new URLSearchParams({ summary_date: summaryDate })
      if (activePostId) params.set('post_id', activePostId)
      return apiRequest<DashboardData>(`/dashboard?${params.toString()}`)
    },
  })

  if (error) {
    return <ErrorBanner message={(error as Error).message} />
  }

  const cards = data?.cards

  const summaryItems = cards
    ? [
        { label: t('dashboard.cards.sanctioned'), value: cards.total_sanctioned_staff, icon: ShieldCheck, accent: 'text-[#0F2942]' },
        { label: t('dashboard.cards.activeEmployees'), value: cards.total_active_employees, icon: Users, accent: 'text-[#0F2942]' },
        { label: t('dashboard.cards.present'), value: cards.present_staff, icon: UserCheck, accent: 'text-emerald-700' },
        { label: t('dashboard.cards.onLeave'), value: cards.staff_on_leave, icon: CalendarClock, accent: 'text-amber-700' },
        { label: t('dashboard.cards.onRest'), value: cards.staff_on_rest, icon: Clock, accent: 'text-blue-700' },
        { label: t('dashboard.cards.sick'), value: cards.sick_staff, icon: Stethoscope, accent: 'text-red-700' },
        { label: t('dashboard.cards.outstation'), value: cards.staff_on_outstation, icon: Briefcase, accent: 'text-amber-700' },
        { label: t('dashboard.cards.unassigned'), value: cards.unassigned_duty_positions, icon: UserMinus, accent: cards.unassigned_duty_positions > 0 ? 'text-red-700' : 'text-emerald-700' },
      ]
    : []

  const maxRankCount = Math.max(1, ...(data?.strength_by_rank.map((r) => r.count) || [1]))

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{t('dashboard.title')}</h1>
          <p className="text-sm text-slate-600">{t('dashboard.subtitle')}</p>
        </div>
        <div className="flex items-center gap-2">
          <label htmlFor="dash-date" className="text-xs font-medium text-slate-600">
            {t('dashboard.summaryDate')}:
          </label>
          <Input
            id="dash-date"
            type="date"
            value={summaryDate}
            onChange={(e) => setSummaryDate(e.target.value)}
            className="w-40"
          />
          <Button variant="outline" size="sm" onClick={() => void refetch()}>
            {t('app.refresh')}
          </Button>
        </div>
      </div>

      {isLoading ? (
        <Card>
          <TableSkeleton rows={4} cols={4} />
        </Card>
      ) : (
        <>
          {/* Deployment Completion Progress Banner */}
          {cards && (
            <Card className="border-blue-200 bg-white p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-5 w-5 text-[#0F2942]" />
                  <span className="text-sm font-semibold text-slate-900">
                    {t('dashboard.cards.completion')}
                  </span>
                </div>
                <span className="text-lg font-bold text-[#0F2942]">
                  {cards.deployment_completion_pct}%
                </span>
              </div>
              <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-[#0F2942] transition-all"
                  style={{ width: `${Math.min(100, cards.deployment_completion_pct)}%` }}
                />
              </div>
            </Card>
          )}

          {/* 8 Summary Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {summaryItems.map((item) => {
              const Icon = item.icon
              return (
                <Card key={item.label} className="p-4">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-medium text-slate-500">{item.label}</span>
                    <Icon className={`h-4 w-4 ${item.accent}`} />
                  </div>
                  <div className={`mt-2 text-2xl font-bold ${item.accent}`}>{item.value}</div>
                </Card>
              )
            })}
          </div>

          {/* Shift Summaries + Rank Strength Chart */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card className="p-5">
              <h2 className="mb-4 text-sm font-semibold text-slate-900">
                {t('dashboard.shiftSummaryTitle')}
              </h2>
              {data && data.shift_summaries.length > 0 ? (
                <div className="space-y-3">
                  {data.shift_summaries.map((sh) => {
                    const pct =
                      sh.required_positions > 0
                        ? Math.min(100, Math.round((sh.assigned_count / sh.required_positions) * 100))
                        : 0
                    return (
                      <div key={sh.shift_id} className="rounded-md border border-slate-100 bg-slate-50 p-3">
                        <div className="flex items-center justify-between text-sm">
                          <span className="font-semibold text-slate-900">
                            {sh.shift_name}{' '}
                            <span className="text-xs font-normal text-slate-500">
                              ({sh.start_time}–{sh.end_time})
                            </span>
                          </span>
                          <span className="text-xs font-medium text-[#0F2942]">
                            {t('dashboard.assignedOf', {
                              assigned: sh.assigned_count,
                              required: sh.required_positions,
                            })}
                          </span>
                        </div>
                        <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200">
                          <div
                            className="h-full rounded-full bg-blue-700"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    )
                  })}
                </div>
              ) : (
                <EmptyState />
              )}
            </Card>

            <Card className="p-5">
              <h2 className="mb-4 text-sm font-semibold text-slate-900">
                {t('dashboard.strengthChartTitle')}
              </h2>
              {data && data.strength_by_rank.length > 0 ? (
                <div className="space-y-3">
                  {data.strength_by_rank.map((rk) => (
                    <div key={rk.rank_code} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-slate-700">
                          {rk.rank_code} — {rk.rank_name}
                        </span>
                        <span className="font-semibold text-slate-900">{rk.count}</span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded bg-slate-100">
                        <div
                          className="h-full rounded bg-[#0F2942]"
                          style={{ width: `${(rk.count / maxRankCount) * 100}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState />
              )}
            </Card>
          </div>

          {/* Pending Approvals, Upcoming Leave, and Recent Activity */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <Card className="p-5">
              <div className="mb-3 flex items-center gap-2">
                <ClipboardCheck className="h-4 w-4 text-[#0F2942]" />
                <h2 className="text-sm font-semibold text-slate-900">
                  {t('dashboard.pendingApprovalsTitle')}
                </h2>
              </div>
              {data && data.pending_roster_approvals.length > 0 ? (
                <ul className="divide-y divide-slate-100">
                  {data.pending_roster_approvals.map((r) => (
                    <li key={r.id} className="flex items-center justify-between py-2.5 text-sm">
                      <div>
                        <div className="font-medium text-slate-900">
                          {r.post_code} · {formatLocaleDate(r.roster_date, i18n.language)}
                        </div>
                        <StatusBadge status={r.status} />
                      </div>
                      <Link
                        to={`/rosters/${r.id}`}
                        className="text-xs font-medium text-blue-700 hover:underline"
                      >
                        {t('dashboard.openRoster')}
                      </Link>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState />
              )}
            </Card>

            <Card className="p-5">
              <div className="mb-3 flex items-center gap-2">
                <CalendarClock className="h-4 w-4 text-[#0F2942]" />
                <h2 className="text-sm font-semibold text-slate-900">
                  {t('dashboard.upcomingLeaveTitle')}
                </h2>
              </div>
              {data && data.upcoming_leave.length > 0 ? (
                <ul className="divide-y divide-slate-100">
                  {data.upcoming_leave.map((lv) => (
                    <li key={lv.id} className="py-2.5 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-900">
                          {lv.rank_code} {lv.staff_name}
                        </span>
                        <StatusBadge status={lv.status} />
                      </div>
                      <div className="mt-1 text-slate-500">
                        {lv.category} · {formatLocaleDate(lv.start_date, i18n.language)} –{' '}
                        {formatLocaleDate(lv.end_date, i18n.language)}
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState />
              )}
            </Card>

            <Card className="p-5">
              <div className="mb-3 flex items-center gap-2">
                <Activity className="h-4 w-4 text-[#0F2942]" />
                <h2 className="text-sm font-semibold text-slate-900">
                  {t('dashboard.recentActivityTitle')}
                </h2>
              </div>
              {data && data.recent_activity.length > 0 ? (
                <ul className="divide-y divide-slate-100">
                  {data.recent_activity.map((act) => (
                    <li key={act.id} className="py-2.5 text-xs">
                      <div className="font-medium text-slate-900">{act.action}</div>
                      <div className="mt-0.5 text-slate-500">
                        {act.actor_name} · {formatLocaleDateTime(act.created_at, i18n.language)}
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState />
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  )
}
