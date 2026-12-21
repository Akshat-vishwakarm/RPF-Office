import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'

import { useAuth } from '../hooks/useAuth'
import { apiRequest } from '../services/api'
import type { AuditLogItem, PaginatedResponse } from '../types/api'
import { formatLocaleDateTime } from '../utils/date'
import { Button, Card, EmptyState, ErrorBanner, Input, TableSkeleton } from '../components/ui/Primitives'

export function AuditLogsPage() {
  const { t, i18n } = useTranslation()
  const { activePostId } = useAuth()
  const [actionFilter, setActionFilter] = useState('')
  const [page, setPage] = useState(1)

  const { data, isLoading, error } = useQuery({
    queryKey: ['audit-logs', activePostId, actionFilter, page],
    queryFn: () => {
      const p = new URLSearchParams({ page: String(page), page_size: '25' })
      if (activePostId) p.set('post_id', activePostId)
      if (actionFilter.trim()) p.set('action', actionFilter.trim())
      return apiRequest<PaginatedResponse<AuditLogItem>>(`/audit-logs?${p.toString()}`)
    },
  })

  const totalPages = Math.max(1, Math.ceil((data?.total || 0) / 25))

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{t('audit.title')}</h1>
          <p className="text-sm text-slate-600">{t('audit.subtitle')}</p>
        </div>
        <Input
          value={actionFilter}
          onChange={(e) => {
            setActionFilter(e.target.value)
            setPage(1)
          }}
          placeholder={t('audit.actionFilter')}
          className="w-72"
        />
      </div>

      {error && <ErrorBanner message={(error as Error).message} />}

      <Card className="overflow-hidden">
        {isLoading ? (
          <TableSkeleton rows={6} cols={5} />
        ) : !data || data.items.length === 0 ? (
          <EmptyState />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold uppercase tracking-wide text-slate-600">
                <tr>
                  <th className="px-4 py-3">{t('audit.timestamp')}</th>
                  <th className="px-4 py-3">{t('audit.actor')}</th>
                  <th className="px-4 py-3">{t('audit.action')}</th>
                  <th className="px-4 py-3">{t('audit.entity')}</th>
                  <th className="px-4 py-3">{t('audit.post')}</th>
                  <th className="px-4 py-3">{t('audit.details')}</th>
                  <th className="px-4 py-3">{t('audit.ipAddress')}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-2.5 whitespace-nowrap text-slate-600">
                      {formatLocaleDateTime(log.created_at, i18n.language)}
                    </td>
                    <td className="px-4 py-2.5 font-medium text-slate-900">
                      {log.user_full_name || log.username || 'System'}
                    </td>
                    <td className="px-4 py-2.5 font-mono font-semibold text-[#0F2942]">
                      {log.action}
                    </td>
                    <td className="px-4 py-2.5 text-slate-600">{log.entity_type}</td>
                    <td className="px-4 py-2.5 text-slate-600">{log.post_code || '—'}</td>
                    <td className="max-w-xs truncate px-4 py-2.5 font-mono text-[11px] text-slate-500">
                      {JSON.stringify(log.metadata_json)}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-slate-500">{log.ip_address || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {data && data.total > 25 && (
          <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-xs text-slate-600">
            <span>{t('app.pageOf', { page, total: totalPages })}</span>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
              >
                {t('app.previous')}
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
              >
                {t('app.next')}
              </Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  )
}
