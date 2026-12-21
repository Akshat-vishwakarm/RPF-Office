import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { AlertTriangle, CheckCircle2, FileUp, ShieldCheck } from 'lucide-react'

import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { apiRequest, buildApiUrl } from '../services/api'
import type {
  DutyLocationItem,
  ImportJobItem,
  ImportRowItem,
  PaginatedResponse,
  PostItem,
  ShiftItem,
  StaffItem,
} from '../types/api'
import { todayIsoDate } from '../utils/date'
import { StatusBadge } from '../components/StatusBadge'
import { Button, Card, EmptyState, Input, Select } from '../components/ui/Primitives'

export function ImportDutyChartPage() {
  const { t } = useTranslation()
  const { activePostId, hasPermission } = useAuth()
  const { showToast } = useToast()
  const qc = useQueryClient()

  const canCreate = hasPermission('imports:create')
  const canVerify = hasPermission('imports:verify')

  const [selectedPostId, setSelectedPostId] = useState(activePostId || '')
  const [ocrLangs, setOcrLangs] = useState('eng+hin+mar')
  const [file, setFile] = useState<File | null>(null)
  const [activeJobId, setActiveJobId] = useState<string | null>(null)
  const [commitDate, setCommitDate] = useState(todayIsoDate())

  const { data: posts = [] } = useQuery({
    queryKey: ['posts'],
    queryFn: () => apiRequest<PostItem[]>('/posts'),
  })

  const effectivePostId = selectedPostId || activePostId || posts[0]?.id || ''

  const { data: jobs = [] } = useQuery({
    queryKey: ['import-jobs', effectivePostId],
    queryFn: () => {
      const qs = effectivePostId ? `?post_id=${effectivePostId}` : ''
      return apiRequest<ImportJobItem[]>(`/imports${qs}`)
    },
  })

  const currentJob =
    jobs.find((j) => j.id === activeJobId) || (jobs.length > 0 ? jobs[0] : null)

  const jobPostId = currentJob?.post_id || effectivePostId

  const { data: locations = [] } = useQuery({
    queryKey: ['locations', jobPostId],
    queryFn: () => apiRequest<DutyLocationItem[]>(`/duty-locations?post_id=${jobPostId}`),
    enabled: !!jobPostId,
  })

  const { data: shifts = [] } = useQuery({
    queryKey: ['shifts', jobPostId],
    queryFn: () => apiRequest<ShiftItem[]>(`/shifts?post_id=${jobPostId}`),
    enabled: !!jobPostId,
  })

  const { data: staffData } = useQuery({
    queryKey: ['staff-all', jobPostId],
    queryFn: () =>
      apiRequest<PaginatedResponse<StaffItem>>(
        `/staff?post_id=${jobPostId}&status=active&page_size=200`,
      ),
    enabled: !!jobPostId,
  })
  const staffList = staffData?.items || []

  const uploadMutation = useMutation({
    mutationFn: async () => {
      if (!file || !effectivePostId) throw new Error('Select a post and file first')
      const formData = new FormData()
      formData.append('post_id', effectivePostId)
      formData.append('languages', ocrLangs)
      formData.append('file', file)
      return apiRequest<ImportJobItem>('/imports/upload', {
        method: 'POST',
        body: formData,
      })
    },
    onSuccess: (created) => {
      setActiveJobId(created.id)
      if (created.detected_date) setCommitDate(created.detected_date)
      setFile(null)
      void qc.invalidateQueries({ queryKey: ['import-jobs'] })
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  const updateRowMutation = useMutation({
    mutationFn: ({
      jobId,
      rowId,
      patch,
    }: {
      jobId: string
      rowId: string
      patch: Partial<ImportRowItem>
    }) =>
      apiRequest<ImportRowItem>(`/imports/${jobId}/rows/${rowId}`, {
        method: 'PUT',
        body: JSON.stringify(patch),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['import-jobs'] })
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  const commitMutation = useMutation({
    mutationFn: () =>
      apiRequest<ImportJobItem>(`/imports/${currentJob!.id}/commit`, {
        method: 'POST',
        body: JSON.stringify({ roster_date: commitDate }),
      }),
    onSuccess: () => {
      showToast(t('imports.committedToast'))
      void qc.invalidateQueries({ queryKey: ['import-jobs'] })
      void qc.invalidateQueries({ queryKey: ['rosters'] })
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  const handleUpload = (e: FormEvent) => {
    e.preventDefault()
    uploadMutation.mutate()
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">{t('imports.title')}</h1>
        <p className="text-sm text-slate-600">{t('imports.subtitle')}</p>
      </div>

      <div className="rounded-md border border-amber-300 bg-amber-50 px-4 py-3 text-xs font-medium text-amber-900">
        {t('imports.safetyBanner')}
      </div>

      {canCreate && (
        <Card className="p-5">
          <form onSubmit={handleUpload} className="grid grid-cols-1 gap-4 md:grid-cols-4 md:items-end">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">{t('staff.post')}</label>
              <Select
                value={effectivePostId}
                onChange={(e) => setSelectedPostId(e.target.value)}
              >
                {posts.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.code} — {p.name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('imports.ocrLanguages')}
              </label>
              <Select value={ocrLangs} onChange={(e) => setOcrLangs(e.target.value)}>
                <option value="eng+hin+mar">English + हिन्दी + मराठी</option>
                <option value="eng">English</option>
                <option value="hin+eng">हिन्दी + English</option>
                <option value="mar+eng">मराठी + English</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('imports.uploadLabel')}
              </label>
              <input
                type="file"
                accept=".jpg,.jpeg,.png,.pdf"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="block w-full text-xs text-slate-700 file:mr-3 file:rounded file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-[#0F2942] hover:file:bg-slate-200"
              />
            </div>
            <Button type="submit" disabled={!file || uploadMutation.isPending}>
              <FileUp className="h-4 w-4" />
              {uploadMutation.isPending ? t('imports.processing') : t('imports.uploadAndExtract')}
            </Button>
          </form>
        </Card>
      )}

      {/* Job Selector */}
      {jobs.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {jobs.slice(0, 6).map((j) => (
            <button
              key={j.id}
              type="button"
              onClick={() => setActiveJobId(j.id)}
              className={`rounded-md border px-3 py-1.5 text-xs font-medium cursor-pointer ${
                currentJob?.id === j.id
                  ? 'border-[#0F2942] bg-[#0F2942] text-white'
                  : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
              }`}
            >
              {j.original_filename} · <span className="uppercase">{j.status}</span>
            </button>
          ))}
        </div>
      )}

      {!currentJob ? (
        <Card>
          <EmptyState />
        </Card>
      ) : (
        <div className="space-y-5">
          {/* Document Previews & Raw Text */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <Card className="p-4">
              <div className="mb-2 flex items-center justify-between text-xs font-semibold text-slate-700">
                <span>{t('imports.originalPreview')}</span>
                <StatusBadge status={currentJob.status} />
              </div>
              {currentJob.mime_type === 'application/pdf' ? (
                <a
                  href={buildApiUrl(`/imports/${currentJob.id}/file?kind=source`)}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs text-blue-700 underline"
                >
                  {currentJob.original_filename}
                </a>
              ) : (
                <img
                  src={buildApiUrl(`/imports/${currentJob.id}/file?kind=source`)}
                  alt={currentJob.original_filename}
                  className="max-h-64 w-full rounded border border-slate-200 object-contain bg-slate-50"
                />
              )}
            </Card>

            <Card className="p-4">
              <div className="mb-2 flex items-center justify-between text-xs font-semibold text-slate-700">
                <span>{t('imports.preprocessedPreview')}</span>
                {currentJob.confidence_avg !== null && (
                  <span className="text-slate-500">
                    {t('imports.confidence', { score: currentJob.confidence_avg })}
                  </span>
                )}
              </div>
              <img
                src={buildApiUrl(`/imports/${currentJob.id}/file?kind=preprocessed`)}
                alt="Preprocessed OCR"
                className="max-h-64 w-full rounded border border-slate-200 object-contain bg-slate-50"
              />
            </Card>

            <Card className="p-4">
              <div className="mb-2 text-xs font-semibold text-slate-700">{t('imports.rawText')}</div>
              <pre className="max-h-64 overflow-auto whitespace-pre-wrap rounded border border-slate-200 bg-slate-50 p-2.5 text-xs text-slate-800">
                {currentJob.raw_text || '—'}
              </pre>
            </Card>
          </div>

          {/* Editable Verification Table */}
          <Card className="overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-slate-50 px-4 py-3">
              <h2 className="text-sm font-semibold text-slate-900">
                {t('imports.extractedRows')} ({currentJob.rows.length})
              </h2>
              {currentJob.created_roster_id ? (
                <Link
                  to={`/rosters/${currentJob.created_roster_id}`}
                  className="inline-flex items-center gap-1.5 rounded-md bg-emerald-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-800"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {t('imports.openCreatedRoster')}
                </Link>
              ) : (
                canVerify && (
                  <div className="flex flex-wrap items-center gap-2">
                    <label className="text-xs font-medium text-slate-700">
                      {t('imports.commitDate')}:
                    </label>
                    <Input
                      type="date"
                      value={commitDate}
                      onChange={(e) => setCommitDate(e.target.value)}
                      className="w-40"
                    />
                    <Button
                      size="sm"
                      onClick={() => commitMutation.mutate()}
                      disabled={
                        commitMutation.isPending ||
                        !currentJob.rows.some((r) => r.is_verified && r.section_type === 'assignment')
                      }
                    >
                      <ShieldCheck className="h-4 w-4" />
                      {t('imports.commitDraft')}
                    </Button>
                  </div>
                )
              )}
            </div>

            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="bg-slate-50 text-left font-semibold uppercase tracking-wide text-slate-600">
                  <tr>
                    <th className="px-3 py-2.5">#</th>
                    <th className="px-3 py-2.5">OCR Line</th>
                    <th className="px-3 py-2.5">{t('rosters.dutyLocationCol')}</th>
                    <th className="px-3 py-2.5">{t('shifts.name')}</th>
                    <th className="px-3 py-2.5">{t('staff.fullName')}</th>
                    <th className="px-3 py-2.5">{t('app.status')}</th>
                    <th className="px-3 py-2.5 text-right">{t('app.actions')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {currentJob.rows.map((row) => (
                    <tr
                      key={row.id}
                      className={row.is_uncertain && !row.is_verified ? 'bg-amber-50/70' : ''}
                    >
                      <td className="px-3 py-2.5 font-mono text-slate-500">{row.row_index}</td>
                      <td className="max-w-xs px-3 py-2.5">
                        <div className="font-medium text-slate-900">{row.raw_line}</div>
                        <div className="mt-0.5 text-[11px] text-slate-500">
                          {t('imports.confidence', { score: row.confidence_score })}
                        </div>
                      </td>
                      <td className="px-3 py-2.5">
                        <Select
                          value={row.matched_location_id || ''}
                          disabled={!canVerify || currentJob.status === 'committed'}
                          onChange={(e) =>
                            updateRowMutation.mutate({
                              jobId: currentJob.id,
                              rowId: row.id,
                              patch: { matched_location_id: e.target.value || null },
                            })
                          }
                          className={
                            row.uncertain_fields.includes('location')
                              ? 'border-amber-500 bg-amber-50'
                              : ''
                          }
                        >
                          <option value="">— {row.detected_location || 'Select'} —</option>
                          {locations.map((l) => (
                            <option key={l.id} value={l.id}>
                              {l.name}
                            </option>
                          ))}
                        </Select>
                      </td>
                      <td className="px-3 py-2.5">
                        <Select
                          value={row.matched_shift_id || ''}
                          disabled={!canVerify || currentJob.status === 'committed'}
                          onChange={(e) =>
                            updateRowMutation.mutate({
                              jobId: currentJob.id,
                              rowId: row.id,
                              patch: { matched_shift_id: e.target.value || null },
                            })
                          }
                          className={
                            row.uncertain_fields.includes('shift')
                              ? 'border-amber-500 bg-amber-50'
                              : ''
                          }
                        >
                          <option value="">— {row.detected_shift || 'Select'} —</option>
                          {shifts.map((s) => (
                            <option key={s.id} value={s.id}>
                              {s.name}
                            </option>
                          ))}
                        </Select>
                      </td>
                      <td className="px-3 py-2.5">
                        <Select
                          value={row.matched_staff_id || ''}
                          disabled={!canVerify || currentJob.status === 'committed'}
                          onChange={(e) =>
                            updateRowMutation.mutate({
                              jobId: currentJob.id,
                              rowId: row.id,
                              patch: { matched_staff_id: e.target.value || null },
                            })
                          }
                          className={
                            row.uncertain_fields.includes('staff')
                              ? 'border-amber-500 bg-amber-50'
                              : ''
                          }
                        >
                          <option value="">— {row.detected_staff_name || 'Select'} —</option>
                          {staffList.map((st) => (
                            <option key={st.id} value={st.id}>
                              {st.rank_code} {st.full_name} ({st.employee_code})
                            </option>
                          ))}
                        </Select>
                      </td>
                      <td className="px-3 py-2.5">
                        {row.is_verified ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 font-medium text-emerald-800">
                            <CheckCircle2 className="h-3 w-3" />
                            {t('imports.verifiedBadge')}
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 font-medium text-amber-900">
                            <AlertTriangle className="h-3 w-3" />
                            {t('imports.uncertainBadge')}
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2.5 text-right">
                        {canVerify && currentJob.status !== 'committed' && (
                          <Button
                            size="sm"
                            variant={row.is_verified ? 'outline' : 'primary'}
                            disabled={
                              !row.matched_location_id ||
                              !row.matched_shift_id ||
                              !row.matched_staff_id
                            }
                            onClick={() =>
                              updateRowMutation.mutate({
                                jobId: currentJob.id,
                                rowId: row.id,
                                patch: { is_verified: !row.is_verified },
                              })
                            }
                          >
                            {t('imports.markVerified')}
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}
