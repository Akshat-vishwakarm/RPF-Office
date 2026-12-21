import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { FileSpreadsheet, FileText, Printer } from 'lucide-react'

import { useAuth } from '../hooks/useAuth'
import { apiRequest, buildApiUrl } from '../services/api'
import type { ReportDataOut } from '../types/api'
import { todayIsoDate } from '../utils/date'
import { Button, Card, EmptyState, ErrorBanner, Input, Select, TableSkeleton } from '../components/ui/Primitives'

const REPORT_TYPES = [
  'daily_deployment',
  'monthly_deployment',
  'employee_history',
  'leave_register',
  'rest_register',
  'sick_register',
  'outstation',
  'strength',
  'shift_wise',
] as const

export function ReportsPage() {
  const { t, i18n } = useTranslation()
  const { activePostId, hasPermission } = useAuth()
  const canExport = hasPermission('reports:export')

  const [reportType, setReportType] = useState<(typeof REPORT_TYPES)[number]>('daily_deployment')
  const [fromDate, setFromDate] = useState(todayIsoDate())
  const [toDate, setToDate] = useState(todayIsoDate())
  const [docLang, setDocLang] = useState<'en' | 'hi' | 'mr'>(
    (i18n.language.slice(0, 2) as 'en' | 'hi' | 'mr') || 'en',
  )

  const params = new URLSearchParams({
    report_type: reportType,
    from_date: fromDate,
    to_date: toDate,
    lang: docLang,
  })
  if (activePostId) params.set('post_id', activePostId)

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['report-data', reportType, fromDate, toDate, docLang, activePostId],
    queryFn: () => apiRequest<ReportDataOut>(`/reports/data?${params.toString()}`),
  })

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{t('reports.title')}</h1>
          <p className="text-sm text-slate-600">{t('reports.subtitle')}</p>
        </div>

        <div className="no-print flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => window.print()}>
            <Printer className="h-3.5 w-3.5" />
            {t('app.print')}
          </Button>
          {canExport && (
            <>
              <a
                href={buildApiUrl(`/reports/export/pdf?${params.toString()}`)}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#173B5E]"
              >
                <FileText className="h-3.5 w-3.5" />
                {t('app.exportPdf')}
              </a>
              <a
                href={buildApiUrl(`/reports/export/excel?${params.toString()}`)}
                className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <FileSpreadsheet className="h-3.5 w-3.5 text-emerald-700" />
                {t('app.exportExcel')}
              </a>
            </>
          )}
        </div>
      </div>

      <Card className="no-print p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5 lg:items-end">
          <div className="lg:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {t('reports.reportType')}
            </label>
            <Select
              value={reportType}
              onChange={(e) => setReportType(e.target.value as (typeof REPORT_TYPES)[number])}
            >
              {REPORT_TYPES.map((rt) => (
                <option key={rt} value={rt}>
                  {t(`reports.types.${rt}`)}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {t('reports.fromDate')}
            </label>
            <Input type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {t('reports.toDate')}
            </label>
            <Input type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {t('reports.exportLanguage')}
            </label>
            <Select
              value={docLang}
              onChange={(e) => setDocLang(e.target.value as 'en' | 'hi' | 'mr')}
            >
              <option value="en">English</option>
              <option value="hi">हिन्दी</option>
              <option value="mr">मराठी</option>
            </Select>
          </div>
        </div>
        <div className="mt-3 flex justify-end">
          <Button variant="outline" size="sm" onClick={() => void refetch()}>
            {t('reports.generatePreview')}
          </Button>
        </div>
      </Card>

      {error && <ErrorBanner message={(error as Error).message} />}

      <Card className="overflow-hidden">
        {isLoading ? (
          <TableSkeleton rows={6} cols={5} />
        ) : !data || data.rows.length === 0 ? (
          <EmptyState />
        ) : (
          <div>
            <div className="border-b border-slate-200 bg-slate-50 px-4 py-3 text-sm font-semibold text-[#0F2942]">
              {data.title} ({data.total_rows})
            </div>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-100 text-left text-xs font-semibold text-slate-700">
                  <tr>
                    {data.headers.map((h, idx) => (
                      <th key={idx} className="px-4 py-3 whitespace-nowrap">
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {data.rows.map((r, rIdx) => (
                    <tr key={rIdx} className="hover:bg-slate-50/70">
                      {r.map((cell, cIdx) => (
                        <td key={cIdx} className="px-4 py-2.5 text-slate-800">
                          {cell}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Card>
    </div>
  )
}
