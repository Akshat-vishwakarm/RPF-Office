import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { ArrowLeft } from 'lucide-react'

import { useAuth } from '../hooks/useAuth'
import { apiRequest } from '../services/api'
import type { StaffDetail } from '../types/api'
import { formatLocaleDate } from '../utils/date'
import { StatusBadge } from '../components/StatusBadge'
import { Card, EmptyState, ErrorBanner, TableSkeleton } from '../components/ui/Primitives'

type TabKey = 'overview' | 'dutyHistory' | 'leaveHistory' | 'deploymentHistory'

export function StaffDetailPage() {
  const { staffId } = useParams<{ staffId: string }>()
  const { t, i18n } = useTranslation()
  const { hasPermission } = useAuth()
  const [tab, setTab] = useState<TabKey>('overview')

  const canViewContact = hasPermission('staff:view_contact')

  const { data, isLoading, error } = useQuery({
    queryKey: ['staff-detail', staffId],
    queryFn: () => apiRequest<StaffDetail>(`/staff/${staffId}`),
    enabled: !!staffId,
  })

  if (isLoading) {
    return (
      <Card>
        <TableSkeleton rows={5} cols={4} />
      </Card>
    )
  }

  if (error || !data) {
    return <ErrorBanner message={(error as Error)?.message || t('app.noData')} />
  }

  const tabs: Array<{ key: TabKey; label: string }> = [
    { key: 'overview', label: t('staff.tabs.overview') },
    { key: 'dutyHistory', label: `${t('staff.tabs.dutyHistory')} (${data.duty_history.length})` },
    { key: 'leaveHistory', label: `${t('staff.tabs.leaveHistory')} (${data.leave_history.length})` },
    { key: 'deploymentHistory', label: `${t('staff.tabs.deploymentHistory')} (${data.outstation_history.length})` },
  ]

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link
            to="/staff"
            className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            {t('app.back')}
          </Link>
          <div>
            <h1 className="text-xl font-bold text-slate-900">
              {data.rank_code} {data.full_name}
            </h1>
            <p className="text-xs text-slate-500">
              {data.employee_code} · {data.post_code} — {data.post_name}
            </p>
          </div>
        </div>
        <StatusBadge status={data.status} />
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-1 border-b border-slate-200">
        {tabs.map((tb) => (
          <button
            key={tb.key}
            type="button"
            onClick={() => setTab(tb.key)}
            className={`border-b-2 px-4 py-2.5 text-sm font-medium transition-colors cursor-pointer ${
              tab === tb.key
                ? 'border-[#0F2942] text-[#0F2942]'
                : 'border-transparent text-slate-600 hover:text-slate-900'
            }`}
          >
            {tb.label}
          </button>
        ))}
      </div>

      {tab === 'overview' && (
        <Card className="p-6">
          <dl className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <dt className="text-xs font-medium text-slate-500">{t('staff.employeeId')}</dt>
              <dd className="mt-1 font-mono font-semibold text-slate-900">{data.employee_code}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-slate-500">{t('staff.rank')}</dt>
              <dd className="mt-1 text-slate-900">{data.rank_code} — {data.rank_name}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-slate-500">{t('staff.post')}</dt>
              <dd className="mt-1 text-slate-900">{data.post_code} — {data.post_name}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-slate-500">{t('staff.joiningDate')}</dt>
              <dd className="mt-1 text-slate-900">{formatLocaleDate(data.joining_date, i18n.language)}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-slate-500">{t('staff.phone')}</dt>
              <dd className="mt-1 text-slate-900">
                {canViewContact ? data.phone || '—' : t('staff.contactRestricted')}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-slate-500">{t('staff.email')}</dt>
              <dd className="mt-1 text-slate-900">
                {canViewContact ? data.email || '—' : t('staff.contactRestricted')}
              </dd>
            </div>
          </dl>
        </Card>
      )}

      {tab === 'dutyHistory' && (
        <Card className="overflow-hidden">
          {data.duty_history.length === 0 ? (
            <EmptyState />
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600">
                  <tr>
                    <th className="px-4 py-3">{t('rosters.selectDate')}</th>
                    <th className="px-4 py-3">{t('staff.post')}</th>
                    <th className="px-4 py-3">{t('rosters.dutyLocationCol')}</th>
                    <th className="px-4 py-3">{t('shifts.name')}</th>
                    <th className="px-4 py-3">{t('app.status')}</th>
                    <th className="px-4 py-3">{t('app.notes')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.duty_history.map((d) => (
                    <tr key={d.assignment_id}>
                      <td className="px-4 py-3 font-medium">
                        <Link to={`/rosters/${d.roster_id}`} className="text-blue-700 hover:underline">
                          {formatLocaleDate(d.roster_date, i18n.language)}
                        </Link>
                      </td>
                      <td className="px-4 py-3">{d.post_code}</td>
                      <td className="px-4 py-3">{d.location_name}</td>
                      <td className="px-4 py-3">
                        {d.shift_name} ({d.shift_start.slice(0, 5)}–{d.shift_end.slice(0, 5)})
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={d.roster_status} />
                      </td>
                      <td className="px-4 py-3 text-slate-600">{d.notes || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {tab === 'leaveHistory' && (
        <Card className="overflow-hidden">
          {data.leave_history.length === 0 ? (
            <EmptyState />
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600">
                  <tr>
                    <th className="px-4 py-3">{t('leave.category')}</th>
                    <th className="px-4 py-3">{t('leave.startDate')}</th>
                    <th className="px-4 py-3">{t('leave.endDate')}</th>
                    <th className="px-4 py-3">{t('app.status')}</th>
                    <th className="px-4 py-3">{t('leave.reason')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.leave_history.map((lv) => (
                    <tr key={lv.id}>
                      <td className="px-4 py-3 font-semibold">{lv.category}</td>
                      <td className="px-4 py-3">{formatLocaleDate(lv.start_date, i18n.language)}</td>
                      <td className="px-4 py-3">{formatLocaleDate(lv.end_date, i18n.language)}</td>
                      <td className="px-4 py-3">
                        <StatusBadge status={lv.status} />
                      </td>
                      <td className="px-4 py-3 text-slate-600">{lv.reason || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {tab === 'deploymentHistory' && (
        <Card className="overflow-hidden">
          {data.outstation_history.length === 0 ? (
            <EmptyState />
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600">
                  <tr>
                    <th className="px-4 py-3">{t('outstation.assignmentType')}</th>
                    <th className="px-4 py-3">{t('outstation.destination')}</th>
                    <th className="px-4 py-3">{t('leave.startDate')}</th>
                    <th className="px-4 py-3">{t('leave.endDate')}</th>
                    <th className="px-4 py-3">{t('app.status')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.outstation_history.map((ex) => (
                    <tr key={ex.id}>
                      <td className="px-4 py-3 font-medium">{ex.assignment_type}</td>
                      <td className="px-4 py-3">{ex.destination}</td>
                      <td className="px-4 py-3">{formatLocaleDate(ex.start_date, i18n.language)}</td>
                      <td className="px-4 py-3">{formatLocaleDate(ex.end_date, i18n.language)}</td>
                      <td className="px-4 py-3">
                        <StatusBadge status={ex.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}
    </div>
  )
}
