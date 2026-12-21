import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Eye, Plus, Search, UserCheck, UserX, Pencil } from 'lucide-react'

import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { apiRequest } from '../services/api'
import type { PaginatedResponse, PostItem, RankItem, StaffItem } from '../types/api'
import { formatLocaleDate } from '../utils/date'
import { StatusBadge } from '../components/StatusBadge'
import {
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorBanner,
  Input,
  Modal,
  Select,
  TableSkeleton,
} from '../components/ui/Primitives'

const staffSchema = z.object({
  employee_code: z.string().min(2),
  full_name: z.string().min(2),
  rank_id: z.string().min(1),
  post_id: z.string().min(1),
  status: z.enum(['active', 'inactive', 'suspended', 'transferred']),
  phone: z.string().optional(),
  email: z.string().email().optional().or(z.literal('')),
  emergency_contact: z.string().optional(),
  joining_date: z.string().optional(),
  notes: z.string().optional(),
})

type StaffFormValues = z.infer<typeof staffSchema>

export function StaffListPage() {
  const { t, i18n } = useTranslation()
  const { activePostId, hasPermission } = useAuth()
  const { showToast } = useToast()
  const queryClient = useQueryClient()

  const [search, setSearch] = useState('')
  const [rankFilter, setRankFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [page, setPage] = useState(1)

  const [modalOpen, setModalOpen] = useState(false)
  const [editingStaff, setEditingStaff] = useState<StaffItem | null>(null)
  const [confirmDeactivate, setConfirmDeactivate] = useState<StaffItem | null>(null)

  const canManage = hasPermission('staff:manage')
  const canViewContact = hasPermission('staff:view_contact')

  const { data: ranks = [] } = useQuery({
    queryKey: ['ranks'],
    queryFn: () => apiRequest<RankItem[]>('/staff/ranks'),
  })

  const { data: posts = [] } = useQuery({
    queryKey: ['posts'],
    queryFn: () => apiRequest<PostItem[]>('/posts'),
  })

  const { data, isLoading, error } = useQuery({
    queryKey: ['staff', activePostId, search, rankFilter, statusFilter, page],
    queryFn: () => {
      const params = new URLSearchParams({ page: String(page), page_size: '20' })
      if (activePostId) params.set('post_id', activePostId)
      if (search.trim()) params.set('search', search.trim())
      if (rankFilter) params.set('rank_id', rankFilter)
      if (statusFilter) params.set('status', statusFilter)
      return apiRequest<PaginatedResponse<StaffItem>>(`/staff?${params.toString()}`)
    },
  })

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<StaffFormValues>({
    resolver: zodResolver(staffSchema),
  })

  const saveMutation = useMutation({
    mutationFn: async (values: StaffFormValues) => {
      const payload = {
        ...values,
        phone: values.phone || null,
        email: values.email || null,
        emergency_contact: values.emergency_contact || null,
        joining_date: values.joining_date || null,
        notes: values.notes || null,
      }
      if (editingStaff) {
        return apiRequest<StaffItem>(`/staff/${editingStaff.id}`, {
          method: 'PUT',
          body: JSON.stringify(payload),
        })
      }
      return apiRequest<StaffItem>('/staff', {
        method: 'POST',
        body: JSON.stringify(payload),
      })
    },
    onSuccess: () => {
      showToast(t('staff.savedToast'))
      setModalOpen(false)
      void queryClient.invalidateQueries({ queryKey: ['staff'] })
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  const toggleStatusMutation = useMutation({
    mutationFn: async (st: StaffItem) => {
      const action = st.status === 'active' ? 'deactivate' : 'activate'
      return apiRequest<StaffItem>(`/staff/${st.id}/${action}`, { method: 'POST' })
    },
    onSuccess: () => {
      showToast(t('staff.deactivatedToast'))
      setConfirmDeactivate(null)
      void queryClient.invalidateQueries({ queryKey: ['staff'] })
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  const openCreateModal = () => {
    setEditingStaff(null)
    reset({
      employee_code: '',
      full_name: '',
      rank_id: ranks[0]?.id || '',
      post_id: activePostId || posts[0]?.id || '',
      status: 'active',
      phone: '',
      email: '',
      emergency_contact: '',
      joining_date: '',
      notes: '',
    })
    setModalOpen(true)
  }

  const openEditModal = (st: StaffItem) => {
    setEditingStaff(st)
    reset({
      employee_code: st.employee_code,
      full_name: st.full_name,
      rank_id: st.rank_id,
      post_id: st.post_id,
      status: st.status,
      phone: st.phone || '',
      email: st.email || '',
      emergency_contact: st.emergency_contact || '',
      joining_date: st.joining_date || '',
      notes: st.notes || '',
    })
    setModalOpen(true)
  }

  const totalPages = Math.max(1, Math.ceil((data?.total || 0) / 20))

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{t('staff.title')}</h1>
          <p className="text-sm text-slate-600">{t('staff.subtitle')}</p>
        </div>
        {canManage && (
          <Button onClick={openCreateModal}>
            <Plus className="h-4 w-4" />
            {t('staff.addStaff')}
          </Button>
        )}
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
          <div className="relative md:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <Input
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(1)
              }}
              placeholder={t('staff.searchPlaceholder')}
              className="pl-9"
            />
          </div>
          <Select
            value={rankFilter}
            onChange={(e) => {
              setRankFilter(e.target.value)
              setPage(1)
            }}
          >
            <option value="">{t('staff.allRanks')}</option>
            {ranks.map((r) => (
              <option key={r.id} value={r.id}>
                {r.code} — {r.name}
              </option>
            ))}
          </Select>
          <Select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value)
              setPage(1)
            }}
          >
            <option value="">{t('staff.allStatuses')}</option>
            <option value="active">{t('status.active')}</option>
            <option value="inactive">{t('status.inactive')}</option>
            <option value="suspended">{t('status.suspended')}</option>
            <option value="transferred">{t('status.transferred')}</option>
          </Select>
        </div>
      </Card>

      {error && <ErrorBanner message={(error as Error).message} />}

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
                  <th className="px-4 py-3">{t('staff.employeeId')}</th>
                  <th className="px-4 py-3">{t('staff.fullName')}</th>
                  <th className="px-4 py-3">{t('staff.rank')}</th>
                  <th className="px-4 py-3">{t('staff.post')}</th>
                  <th className="px-4 py-3">{t('staff.joiningDate')}</th>
                  {canViewContact && <th className="px-4 py-3">{t('staff.phone')}</th>}
                  <th className="px-4 py-3">{t('app.status')}</th>
                  <th className="px-4 py-3 text-right">{t('app.actions')}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {data.items.map((st) => (
                  <tr key={st.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-[#0F2942]">
                      {st.employee_code}
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-900">
                      <Link to={`/staff/${st.id}`} className="hover:text-blue-700 hover:underline">
                        {st.full_name}
                      </Link>
                    </td>
                    <td className="px-4 py-3">
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-800">
                        {st.rank_code}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{st.post_code}</td>
                    <td className="px-4 py-3 text-slate-600">
                      {formatLocaleDate(st.joining_date, i18n.language)}
                    </td>
                    {canViewContact && (
                      <td className="px-4 py-3 text-slate-600">{st.phone || '—'}</td>
                    )}
                    <td className="px-4 py-3">
                      <StatusBadge status={st.status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <Link
                          to={`/staff/${st.id}`}
                          className="rounded p-1.5 text-slate-600 hover:bg-slate-100"
                          title={t('staff.tabs.overview')}
                        >
                          <Eye className="h-4 w-4" />
                        </Link>
                        {canManage && (
                          <>
                            <button
                              type="button"
                              onClick={() => openEditModal(st)}
                              className="rounded p-1.5 text-slate-600 hover:bg-slate-100 cursor-pointer"
                              title={t('app.edit')}
                            >
                              <Pencil className="h-4 w-4" />
                            </button>
                            {st.status === 'active' ? (
                              <button
                                type="button"
                                onClick={() => setConfirmDeactivate(st)}
                                className="rounded p-1.5 text-red-600 hover:bg-red-50 cursor-pointer"
                                title={t('staff.deactivateAction')}
                              >
                                <UserX className="h-4 w-4" />
                              </button>
                            ) : (
                              <button
                                type="button"
                                onClick={() => toggleStatusMutation.mutate(st)}
                                className="rounded p-1.5 text-emerald-700 hover:bg-emerald-50 cursor-pointer"
                                title={t('staff.activateAction')}
                              >
                                <UserCheck className="h-4 w-4" />
                              </button>
                            )}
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

        {data && data.total > 20 && (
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

      {/* Add / Edit Modal */}
      <Modal
        open={modalOpen}
        title={editingStaff ? t('staff.editStaff') : t('staff.addStaff')}
        onClose={() => setModalOpen(false)}
      >
        <form onSubmit={handleSubmit((v) => saveMutation.mutate(v))} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('staff.employeeId')} *
              </label>
              <Input disabled={!!editingStaff} {...register('employee_code')} />
              {errors.employee_code && (
                <p className="mt-1 text-xs text-red-600">{errors.employee_code.message}</p>
              )}
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('staff.fullName')} *
              </label>
              <Input {...register('full_name')} />
              {errors.full_name && (
                <p className="mt-1 text-xs text-red-600">{errors.full_name.message}</p>
              )}
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('staff.rank')} *
              </label>
              <Select {...register('rank_id')}>
                {ranks.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.code} — {r.name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('staff.post')} *
              </label>
              <Select {...register('post_id')}>
                {posts.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.code} — {p.name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('app.status')}
              </label>
              <Select {...register('status')}>
                <option value="active">{t('status.active')}</option>
                <option value="inactive">{t('status.inactive')}</option>
                <option value="suspended">{t('status.suspended')}</option>
                <option value="transferred">{t('status.transferred')}</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('staff.joiningDate')}
              </label>
              <Input type="date" {...register('joining_date')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('staff.phone')}
              </label>
              <Input {...register('phone')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('staff.email')}
              </label>
              <Input type="email" {...register('email')} />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" onClick={() => setModalOpen(false)}>
              {t('app.cancel')}
            </Button>
            <Button type="submit" disabled={isSubmitting || saveMutation.isPending}>
              {t('app.save')}
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={!!confirmDeactivate}
        title={t('staff.deactivateTitle')}
        message={t('staff.deactivateMessage', { name: confirmDeactivate?.full_name || '' })}
        confirmLabel={t('staff.deactivateAction')}
        danger
        isSubmitting={toggleStatusMutation.isPending}
        onCancel={() => setConfirmDeactivate(null)}
        onConfirm={() => confirmDeactivate && toggleStatusMutation.mutate(confirmDeactivate)}
      />
    </div>
  )
}
