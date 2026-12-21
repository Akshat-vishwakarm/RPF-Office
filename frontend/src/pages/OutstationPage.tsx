import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Pencil, Plus } from 'lucide-react'

import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { apiRequest } from '../services/api'
import type { ExternalDeploymentItem, PaginatedResponse, PostItem, StaffItem } from '../types/api'
import { formatLocaleDate, todayIsoDate } from '../utils/date'
import { StatusBadge } from '../components/StatusBadge'
import {
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Select,
  TableSkeleton,
  Textarea,
} from '../components/ui/Primitives'

const TYPES = ['training', 'security_aid', 'special_assignment', 'official_travel', 'other'] as const

interface OutstationForm {
  post_id: string
  staff_id: string
  assignment_type: (typeof TYPES)[number]
  destination: string
  start_date: string
  end_date: string
  reference_no: string
  status: 'scheduled' | 'active' | 'completed' | 'cancelled'
  remarks: string
}

export function OutstationPage() {
  const { t, i18n } = useTranslation()
  const { activePostId, hasPermission } = useAuth()
  const { showToast } = useToast()
  const qc = useQueryClient()
  const canManage = hasPermission('outstation:manage')

  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<ExternalDeploymentItem | null>(null)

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

  const { data, isLoading } = useQuery({
    queryKey: ['external-deployments', activePostId],
    queryFn: () => {
      const p = new URLSearchParams({ page_size: '50' })
      if (activePostId) p.set('post_id', activePostId)
      return apiRequest<PaginatedResponse<ExternalDeploymentItem>>(`/external-deployments?${p.toString()}`)
    },
  })

  const { register, handleSubmit, reset } = useForm<OutstationForm>()

  const saveMutation = useMutation({
    mutationFn: (v: OutstationForm) => {
      if (editing) {
        return apiRequest(`/external-deployments/${editing.id}`, {
          method: 'PUT',
          body: JSON.stringify(v),
        })
      }
      return apiRequest('/external-deployments', {
        method: 'POST',
        body: JSON.stringify(v),
      })
    },
    onSuccess: () => {
      showToast(t('outstation.savedToast'))
      setModalOpen(false)
      void qc.invalidateQueries({ queryKey: ['external-deployments'] })
      void qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  const openAdd = () => {
    setEditing(null)
    reset({
      post_id: activePostId || posts[0]?.id || '',
      staff_id: staffList[0]?.id || '',
      assignment_type: 'training',
      destination: '',
      start_date: todayIsoDate(),
      end_date: todayIsoDate(),
      reference_no: '',
      status: 'scheduled',
      remarks: '',
    })
    setModalOpen(true)
  }

  const openEdit = (item: ExternalDeploymentItem) => {
    setEditing(item)
    reset({
      post_id: item.post_id,
      staff_id: item.staff_id,
      assignment_type: item.assignment_type,
      destination: item.destination,
      start_date: item.start_date,
      end_date: item.end_date,
      reference_no: item.reference_no || '',
      status: item.status,
      remarks: item.remarks || '',
    })
    setModalOpen(true)
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{t('outstation.title')}</h1>
          <p className="text-sm text-slate-600">{t('outstation.subtitle')}</p>
        </div>
        {canManage && (
          <Button onClick={openAdd}>
            <Plus className="h-4 w-4" />
            {t('outstation.addDeployment')}
          </Button>
        )}
      </div>

      <Card className="overflow-hidden">
        {isLoading ? (
          <TableSkeleton rows={5} cols={6} />
        ) : !data || data.items.length === 0 ? (
          <EmptyState />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-600">
                <tr>
                  <th className="px-4 py-3">{t('staff.fullName')}</th>
                  <th className="px-4 py-3">{t('outstation.assignmentType')}</th>
                  <th className="px-4 py-3">{t('outstation.destination')}</th>
                  <th className="px-4 py-3">{t('leave.startDate')}</th>
                  <th className="px-4 py-3">{t('leave.endDate')}</th>
                  <th className="px-4 py-3">{t('outstation.referenceNo')}</th>
                  <th className="px-4 py-3">{t('app.status')}</th>
                  {canManage && <th className="px-4 py-3 text-right">{t('app.actions')}</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((ex) => (
                  <tr key={ex.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">
                        {ex.rank_code} {ex.staff_name}
                      </div>
                      <div className="text-xs text-slate-500">
                        {ex.staff_code} · {ex.post_code}
                      </div>
                    </td>
                    <td className="px-4 py-3">{t(`outstation.types.${ex.assignment_type}`)}</td>
                    <td className="px-4 py-3 font-medium text-slate-900">{ex.destination}</td>
                    <td className="px-4 py-3">{formatLocaleDate(ex.start_date, i18n.language)}</td>
                    <td className="px-4 py-3">{formatLocaleDate(ex.end_date, i18n.language)}</td>
                    <td className="px-4 py-3 font-mono text-xs">{ex.reference_no || '—'}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={ex.status} />
                    </td>
                    {canManage && (
                      <td className="px-4 py-3 text-right">
                        <Button variant="ghost" size="sm" onClick={() => openEdit(ex)}>
                          <Pencil className="h-3.5 w-3.5" />
                          {t('app.edit')}
                        </Button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={modalOpen}
        title={editing ? t('outstation.editDeployment') : t('outstation.addDeployment')}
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
                <label className="mb-1 block text-xs font-medium text-slate-700">{t('staff.fullName')}</label>
                <Select {...register('staff_id')}>
                  {staffList.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.rank_code} {s.full_name} ({s.employee_code})
                    </option>
                  ))}
                </Select>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('outstation.assignmentType')}
              </label>
              <Select {...register('assignment_type')}>
                {TYPES.map((tp) => (
                  <option key={tp} value={tp}>
                    {t(`outstation.types.${tp}`)}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('outstation.destination')} *
              </label>
              <Input required {...register('destination')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('leave.startDate')}
              </label>
              <Input type="date" required {...register('start_date')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('leave.endDate')}
              </label>
              <Input type="date" required {...register('end_date')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('outstation.referenceNo')}
              </label>
              <Input {...register('reference_no')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('app.status')}
              </label>
              <Select {...register('status')}>
                <option value="scheduled">{t('status.scheduled')}</option>
                <option value="active">{t('status.active')}</option>
                <option value="completed">{t('status.completed')}</option>
                <option value="cancelled">{t('status.cancelled')}</option>
              </Select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">{t('app.remarks')}</label>
            <Textarea rows={2} {...register('remarks')} />
          </div>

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
