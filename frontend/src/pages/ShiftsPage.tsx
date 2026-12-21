import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Moon, Pencil, Plus } from 'lucide-react'

import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { apiRequest } from '../services/api'
import type { PostItem, ShiftItem } from '../types/api'
import { StatusBadge } from '../components/StatusBadge'
import {
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Select,
  TableSkeleton,
} from '../components/ui/Primitives'

interface ShiftForm {
  post_id: string
  code: string
  name: string
  start_time: string
  end_time: string
  min_rest_hours: number
  sort_order: number
  is_active: boolean
}

export function ShiftsPage() {
  const { t } = useTranslation()
  const { activePostId, hasPermission } = useAuth()
  const { showToast } = useToast()
  const qc = useQueryClient()
  const canManage = hasPermission('shifts:manage')

  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<ShiftItem | null>(null)

  const { data: posts = [] } = useQuery({
    queryKey: ['posts'],
    queryFn: () => apiRequest<PostItem[]>('/posts'),
  })

  const { data: shifts = [], isLoading } = useQuery({
    queryKey: ['shifts', activePostId],
    queryFn: () => {
      const p = new URLSearchParams({ include_inactive: 'true' })
      if (activePostId) p.set('post_id', activePostId)
      return apiRequest<ShiftItem[]>(`/shifts?${p.toString()}`)
    },
  })

  const { register, handleSubmit, reset } = useForm<ShiftForm>()

  const saveMutation = useMutation({
    mutationFn: (v: ShiftForm) => {
      const payload = {
        ...v,
        start_time: v.start_time.length === 5 ? `${v.start_time}:00` : v.start_time,
        end_time: v.end_time.length === 5 ? `${v.end_time}:00` : v.end_time,
        min_rest_hours: Number(v.min_rest_hours),
        sort_order: Number(v.sort_order),
      }
      if (editing) {
        return apiRequest(`/shifts/${editing.id}`, {
          method: 'PUT',
          body: JSON.stringify(payload),
        })
      }
      return apiRequest('/shifts', {
        method: 'POST',
        body: JSON.stringify(payload),
      })
    },
    onSuccess: () => {
      showToast(t('shifts.savedToast'))
      setModalOpen(false)
      void qc.invalidateQueries({ queryKey: ['shifts'] })
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  const openAdd = () => {
    setEditing(null)
    reset({
      post_id: activePostId || posts[0]?.id || '',
      code: '',
      name: '',
      start_time: '07:00',
      end_time: '15:00',
      min_rest_hours: 8,
      sort_order: 20,
      is_active: true,
    })
    setModalOpen(true)
  }

  const openEdit = (sh: ShiftItem) => {
    setEditing(sh)
    reset({
      post_id: sh.post_id,
      code: sh.code,
      name: sh.name,
      start_time: sh.start_time.slice(0, 5),
      end_time: sh.end_time.slice(0, 5),
      min_rest_hours: sh.min_rest_hours,
      sort_order: sh.sort_order,
      is_active: sh.is_active,
    })
    setModalOpen(true)
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{t('shifts.title')}</h1>
          <p className="text-sm text-slate-600">{t('shifts.subtitle')}</p>
        </div>
        {canManage && (
          <Button onClick={openAdd}>
            <Plus className="h-4 w-4" />
            {t('shifts.addShift')}
          </Button>
        )}
      </div>

      <Card className="overflow-hidden">
        {isLoading ? (
          <TableSkeleton rows={4} cols={6} />
        ) : shifts.length === 0 ? (
          <EmptyState />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-600">
                <tr>
                  <th className="px-4 py-3">{t('shifts.code')}</th>
                  <th className="px-4 py-3">{t('shifts.name')}</th>
                  <th className="px-4 py-3">{t('shifts.startTime')}</th>
                  <th className="px-4 py-3">{t('shifts.endTime')}</th>
                  <th className="px-4 py-3">{t('shifts.duration')}</th>
                  <th className="px-4 py-3">{t('shifts.crossesMidnight')}</th>
                  <th className="px-4 py-3">{t('shifts.minRestHours')}</th>
                  <th className="px-4 py-3">{t('app.status')}</th>
                  {canManage && <th className="px-4 py-3 text-right">{t('app.actions')}</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {shifts.map((sh) => (
                  <tr key={sh.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-[#0F2942]">{sh.code}</td>
                    <td className="px-4 py-3 font-semibold text-slate-900">{sh.name}</td>
                    <td className="px-4 py-3 font-mono">{sh.start_time.slice(0, 5)}</td>
                    <td className="px-4 py-3 font-mono">{sh.end_time.slice(0, 5)}</td>
                    <td className="px-4 py-3">
                      {t('shifts.hoursUnit', { hours: (sh.duration_minutes / 60).toFixed(1) })}
                    </td>
                    <td className="px-4 py-3">
                      {sh.crosses_midnight ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-800">
                          <Moon className="h-3 w-3" />
                          {t('app.yes')}
                        </span>
                      ) : (
                        <span className="text-slate-500">{t('app.no')}</span>
                      )}
                    </td>
                    <td className="px-4 py-3">{t('shifts.hoursUnit', { hours: sh.min_rest_hours })}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={sh.is_active ? 'active' : 'inactive'} />
                    </td>
                    {canManage && (
                      <td className="px-4 py-3 text-right">
                        <Button variant="ghost" size="sm" onClick={() => openEdit(sh)}>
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
        title={editing ? t('shifts.editShift') : t('shifts.addShift')}
        onClose={() => setModalOpen(false)}
      >
        <form onSubmit={handleSubmit((v) => saveMutation.mutate(v))} className="space-y-4">
          {!editing && (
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
          )}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">{t('shifts.code')} *</label>
              <Input disabled={!!editing} required {...register('code')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">{t('shifts.name')} *</label>
              <Input required {...register('name')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">{t('shifts.startTime')} *</label>
              <Input type="time" required {...register('start_time')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">{t('shifts.endTime')} *</label>
              <Input type="time" required {...register('end_time')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">{t('shifts.minRestHours')}</label>
              <Input type="number" min={0} max={48} {...register('min_rest_hours')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">{t('locations.sortOrder')}</label>
              <Input type="number" min={0} {...register('sort_order')} />
            </div>
          </div>
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" {...register('is_active')} className="rounded border-slate-300" />
            {t('app.active')}
          </label>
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
