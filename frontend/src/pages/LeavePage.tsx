import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Calendar, Check, Pencil, Plus, Table as TableIcon, X } from 'lucide-react'

import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { apiRequest } from '../services/api'
import type { LeaveRecordItem, PaginatedResponse, PostItem, StaffItem } from '../types/api'
import { formatLocaleDate, todayIsoDate } from '../utils/date'
import { StatusBadge } from '../components/StatusBadge'
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Input,
  Modal,
  Select,
  TableSkeleton,
  Textarea,
} from '../components/ui/Primitives'

const CATEGORIES = ['R', 'CR', 'CL', 'EL', 'ML', 'SICK', 'OVERSTAY', 'OTHER'] as const

interface LeaveFormValues {
  post_id: string
  staff_id: string
  category: (typeof CATEGORIES)[number]
  custom_category_label: string
  start_date: string
  end_date: string
  reason: string
  auto_approve: boolean
}

export function LeavePage() {
  const { t, i18n } = useTranslation()
  const { activePostId, hasPermission } = useAuth()
  const { showToast } = useToast()
  const qc = useQueryClient()

  const canCreate = hasPermission('leave:create')
  const canApprove = hasPermission('leave:approve')

  const [viewMode, setViewMode] = useState<'table' | 'calendar'>('table')
  const [catFilter, setCatFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [staffFilter, setStaffFilter] = useState('')
  const [monthStr, setMonthStr] = useState(todayIsoDate().slice(0, 7))
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<LeaveRecordItem | null>(null)

  const { data: posts = [] } = useQuery({
    queryKey: ['posts'],
    queryFn: () => apiRequest<PostItem[]>('/posts'),
  })

  const { data: staffData } = useQuery({
    queryKey: ['staff-all', activePostId],
    queryFn: () => {
      const p = new URLSearchParams({ page_size: '200', status: 'active' })
      if (activePostId) p.set('post_id', activePostId)
      return apiRequest<PaginatedResponse<StaffItem>>(`/staff?${p.toString()}`)
    },
  })
  const staffList = staffData?.items || []

  const { data, isLoading, error } = useQuery({
    queryKey: ['leave-records', activePostId, catFilter, statusFilter, staffFilter],
    queryFn: () => {
      const p = new URLSearchParams({ page_size: '100' })
      if (activePostId) p.set('post_id', activePostId)
      if (catFilter) p.set('category', catFilter)
      if (statusFilter) p.set('status', statusFilter)
      if (staffFilter) p.set('staff_id', staffFilter)
      return apiRequest<PaginatedResponse<LeaveRecordItem>>(`/leave?${p.toString()}`)
    },
  })

  const { register, handleSubmit, reset, watch } = useForm<LeaveFormValues>()
  const watchedCat = watch('category')

  const saveMutation = useMutation({
    mutationFn: (v: LeaveFormValues) => {
      const payload = {
        ...v,
        custom_category_label: v.category === 'OTHER' ? v.custom_category_label || null : null,
      }
      if (editing) {
        return apiRequest(`/leave/${editing.id}`, {
          method: 'PUT',
          body: JSON.stringify(payload),
        })
      }
      return apiRequest('/leave', {
        method: 'POST',
        body: JSON.stringify(payload),
      })
    },
    onSuccess: () => {
      showToast(t('leave.savedToast'))
      setModalOpen(false)
      void qc.invalidateQueries({ queryKey: ['leave-records'] })
      void qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  const actionMutation = useMutation({
    mutationFn: ({ id, action }: { id: string; action: 'approve' | 'reject' | 'cancel' }) =>
      apiRequest(`/leave/${id}/${action}`, {
        method: 'POST',
        body: action === 'cancel' ? undefined : JSON.stringify({ remarks: null }),
      }),
    onSuccess: (_, vars) => {
      showToast(
        vars.action === 'approve' ? t('leave.approvedToast') : t('leave.rejectedToast'),
      )
      void qc.invalidateQueries({ queryKey: ['leave-records'] })
      void qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  const calendarDays = useMemo(() => {
    const [y, m] = monthStr.split('-').map(Number)
    if (!y || !m) return []
    const lastDay = new Date(y, m, 0).getDate()
    const days: Array<{ date: string; day: number; items: LeaveRecordItem[] }> = []
    const rows = data?.items || []
    for (let d = 1; d <= lastDay; d++) {
      const iso = `${y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`
      days.push({
        date: iso,
        day: d,
        items: rows.filter(
          (r) => r.status !== 'rejected' && r.status !== 'cancelled' && r.start_date <= iso && r.end_date >= iso,
        ),
      })
    }
    return days
  }, [monthStr, data?.items])

  const openAdd = () => {
    setEditing(null)
    reset({
      post_id: activePostId || posts[0]?.id || '',
      staff_id: staffList[0]?.id || '',
      category: 'CL',
      custom_category_label: '',
      start_date: todayIsoDate(),
      end_date: todayIsoDate(),
      reason: '',
      auto_approve: false,
    })
    setModalOpen(true)
  }

  const openEdit = (lv: LeaveRecordItem) => {
    setEditing(lv)
    reset({
      post_id: lv.post_id,
      staff_id: lv.staff_id,
      category: lv.category,
      custom_category_label: lv.custom_category_label || '',
      start_date: lv.start_date,
      end_date: lv.end_date,
      reason: lv.reason || '',
      auto_approve: false,
    })
    setModalOpen(true)
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{t('leave.title')}</h1>
          <p className="text-sm text-slate-600">{t('leave.subtitle')}</p>
        </div>
        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-md border border-slate-300 bg-white p-0.5">
            <button
              type="button"
              onClick={() => setViewMode('table')}
              className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-xs font-medium cursor-pointer ${
                viewMode === 'table' ? 'bg-[#0F2942] text-white' : 'text-slate-700'
              }`}
            >
              <TableIcon className="h-3.5 w-3.5" />
              {t('leave.listView')}
            </button>
            <button
              type="button"
              onClick={() => setViewMode('calendar')}
              className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-xs font-medium cursor-pointer ${
                viewMode === 'calendar' ? 'bg-[#0F2942] text-white' : 'text-slate-700'
              }`}
            >
              <Calendar className="h-3.5 w-3.5" />
              {t('leave.calendarView')}
            </button>
          </div>
          {canCreate && (
            <Button onClick={openAdd}>
              <Plus className="h-4 w-4" />
              {t('leave.addRecord')}
            </Button>
          )}
        </div>
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <Select value={catFilter} onChange={(e) => setCatFilter(e.target.value)}>
            <option value="">{t('leave.category')}</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {t(`leave.categories.${c}`)}
              </option>
            ))}
          </Select>
          <Select value={staffFilter} onChange={(e) => setStaffFilter(e.target.value)}>
            <option value="">{t('staff.fullName')}</option>
            {staffList.map((s) => (
              <option key={s.id} value={s.id}>
                {s.rank_code} {s.full_name} ({s.employee_code})
              </option>
            ))}
          </Select>
          <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">{t('staff.allStatuses')}</option>
            <option value="pending">{t('status.pending')}</option>
            <option value="approved">{t('status.approved')}</option>
            <option value="rejected">{t('status.rejected')}</option>
            <option value="cancelled">{t('status.cancelled')}</option>
          </Select>
        </div>
      </Card>

      {error && <ErrorBanner message={(error as Error).message} />}

      {viewMode === 'table' ? (
        <Card className="overflow-hidden">
          {isLoading ? (
            <TableSkeleton rows={6} cols={6} />
          ) : !data || data.items.length === 0 ? (
            <EmptyState />
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-600">
                  <tr>
                    <th className="px-4 py-3">{t('staff.fullName')}</th>
                    <th className="px-4 py-3">{t('leave.category')}</th>
                    <th className="px-4 py-3">{t('leave.startDate')}</th>
                    <th className="px-4 py-3">{t('leave.endDate')}</th>
                    <th className="px-4 py-3">{t('leave.reason')}</th>
                    <th className="px-4 py-3">{t('app.status')}</th>
                    <th className="px-4 py-3 text-right">{t('app.actions')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((lv) => (
                    <tr key={lv.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3">
                        <div className="font-semibold text-slate-900">
                          {lv.rank_code} {lv.staff_name}
                        </div>
                        <div className="text-xs text-slate-500">
                          {lv.staff_code} · {lv.post_code}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`rounded px-2 py-0.5 text-xs font-semibold ${
                            lv.category === 'SICK' || lv.category === 'OVERSTAY'
                              ? 'bg-red-50 text-red-800'
                              : lv.category === 'R' || lv.category === 'CR'
                                ? 'bg-blue-50 text-blue-800'
                                : 'bg-amber-50 text-amber-800'
                          }`}
                        >
                          {lv.category}
                        </span>
                      </td>
                      <td className="px-4 py-3">{formatLocaleDate(lv.start_date, i18n.language)}</td>
                      <td className="px-4 py-3">{formatLocaleDate(lv.end_date, i18n.language)}</td>
                      <td className="max-w-xs truncate px-4 py-3 text-slate-600">{lv.reason || '—'}</td>
                      <td className="px-4 py-3">
                        <StatusBadge status={lv.status} />
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-1">
                          {canCreate && lv.status === 'pending' && (
                            <button
                              type="button"
                              onClick={() => openEdit(lv)}
                              className="rounded p-1.5 text-slate-600 hover:bg-slate-100 cursor-pointer"
                              title={t('app.edit')}
                            >
                              <Pencil className="h-4 w-4" />
                            </button>
                          )}
                          {canApprove && lv.status === 'pending' && (
                            <>
                              <button
                                type="button"
                                onClick={() => actionMutation.mutate({ id: lv.id, action: 'approve' })}
                                className="rounded p-1.5 text-emerald-700 hover:bg-emerald-50 cursor-pointer"
                                title={t('leave.approve')}
                              >
                                <Check className="h-4 w-4" />
                              </button>
                              <button
                                type="button"
                                onClick={() => actionMutation.mutate({ id: lv.id, action: 'reject' })}
                                className="rounded p-1.5 text-red-600 hover:bg-red-50 cursor-pointer"
                                title={t('leave.reject')}
                              >
                                <X className="h-4 w-4" />
                              </button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      ) : (
        <Card className="p-4 space-y-4">
          <div className="flex items-center justify-between">
            <Input
              type="month"
              value={monthStr}
              onChange={(e) => setMonthStr(e.target.value)}
              className="w-48"
            />
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-7">
            {calendarDays.map((day) => (
              <div
                key={day.date}
                className="min-h-24 rounded border border-slate-200 bg-slate-50/50 p-2 text-xs"
              >
                <div className="font-semibold text-slate-800">{day.day}</div>
                <div className="mt-1 space-y-1">
                  {day.items.slice(0, 3).map((item) => (
                    <div
                      key={item.id}
                      className={`truncate rounded px-1.5 py-0.5 text-[10px] font-medium ${
                        item.category === 'SICK' || item.category === 'OVERSTAY'
                          ? 'bg-red-100 text-red-900'
                          : 'bg-amber-100 text-amber-900'
                      }`}
                      title={`${item.rank_code} ${item.staff_name} (${item.category})`}
                    >
                      {item.category}: {item.staff_name}
                    </div>
                  ))}
                  {day.items.length > 3 && (
                    <div className="text-[10px] text-slate-500">+{day.items.length - 3} more</div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Modal
        open={modalOpen}
        title={editing ? t('leave.editRecord') : t('leave.addRecord')}
        onClose={() => setModalOpen(false)}
      >
        <form onSubmit={handleSubmit((v) => saveMutation.mutate(v))} className="space-y-4">
          {!editing && (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">{t('staff.post')}</label>
                <Select {...register('post_id')}>
                  {posts.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.code} — {p.name}
                    </option>
                  ))}
                </Select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">{t('staff.fullName')} *</label>
                <Select required {...register('staff_id')}>
                  {staffList.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.rank_code} {s.full_name} ({s.employee_code})
                    </option>
                  ))}
                </Select>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">{t('leave.category')}</label>
              <Select {...register('category')}>
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {t(`leave.categories.${c}`)}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">{t('leave.startDate')}</label>
              <Input type="date" required {...register('start_date')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">{t('leave.endDate')}</label>
              <Input type="date" required {...register('end_date')} />
            </div>
          </div>

          {watchedCat === 'OTHER' && (
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('leave.customCategory')}
              </label>
              <Input {...register('custom_category_label')} />
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">{t('leave.reason')}</label>
            <Textarea rows={2} {...register('reason')} />
          </div>

          {!editing && canApprove && (
            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input type="checkbox" {...register('auto_approve')} className="rounded border-slate-300" />
              {t('leave.autoApprove')}
            </label>
          )}

          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setModalOpen(false)}>
              {t('app.cancel')}
            </Button>
            <Button type="submit" disabled={saveMutation.isPending}>
              {t('app.save')}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
