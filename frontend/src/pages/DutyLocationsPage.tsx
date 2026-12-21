import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Pencil, Plus } from 'lucide-react'

import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { apiRequest } from '../services/api'
import type { DutyLocationItem, PostItem } from '../types/api'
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

interface LocationForm {
  post_id: string
  code: string
  name: string
  description: string
  default_required_staff: number
  sort_order: number
  is_active: boolean
}

export function DutyLocationsPage() {
  const { t } = useTranslation()
  const { activePostId, hasPermission } = useAuth()
  const { showToast } = useToast()
  const qc = useQueryClient()
  const canManage = hasPermission('locations:manage')

  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<DutyLocationItem | null>(null)

  const { data: posts = [] } = useQuery({
    queryKey: ['posts'],
    queryFn: () => apiRequest<PostItem[]>('/posts'),
  })

  const { data: locations = [], isLoading } = useQuery({
    queryKey: ['locations', activePostId],
    queryFn: () => {
      const p = new URLSearchParams({ include_inactive: 'true' })
      if (activePostId) p.set('post_id', activePostId)
      return apiRequest<DutyLocationItem[]>(`/duty-locations?${p.toString()}`)
    },
  })

  const { register, handleSubmit, reset } = useForm<LocationForm>()

  const saveMutation = useMutation({
    mutationFn: (v: LocationForm) => {
      const payload = {
        ...v,
        default_required_staff: Number(v.default_required_staff),
        sort_order: Number(v.sort_order),
        code: v.code || null,
        description: v.description || null,
      }
      if (editing) {
        return apiRequest(`/duty-locations/${editing.id}`, {
          method: 'PUT',
          body: JSON.stringify(payload),
        })
      }
      return apiRequest('/duty-locations', {
        method: 'POST',
        body: JSON.stringify(payload),
      })
    },
    onSuccess: () => {
      showToast(t('locations.savedToast'))
      setModalOpen(false)
      void qc.invalidateQueries({ queryKey: ['locations'] })
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  const openAdd = () => {
    setEditing(null)
    reset({
      post_id: activePostId || posts[0]?.id || '',
      code: '',
      name: '',
      description: '',
      default_required_staff: 1,
      sort_order: 100,
      is_active: true,
    })
    setModalOpen(true)
  }

  const openEdit = (loc: DutyLocationItem) => {
    setEditing(loc)
    reset({
      post_id: loc.post_id,
      code: loc.code || '',
      name: loc.name,
      description: loc.description || '',
      default_required_staff: loc.default_required_staff,
      sort_order: loc.sort_order,
      is_active: loc.is_active,
    })
    setModalOpen(true)
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{t('locations.title')}</h1>
          <p className="text-sm text-slate-600">{t('locations.subtitle')}</p>
        </div>
        {canManage && (
          <Button onClick={openAdd}>
            <Plus className="h-4 w-4" />
            {t('locations.addLocation')}
          </Button>
        )}
      </div>

      <Card className="overflow-hidden">
        {isLoading ? (
          <TableSkeleton rows={6} cols={5} />
        ) : locations.length === 0 ? (
          <EmptyState />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-600">
                <tr>
                  <th className="px-4 py-3">{t('locations.code')}</th>
                  <th className="px-4 py-3">{t('locations.name')}</th>
                  <th className="px-4 py-3">{t('locations.description')}</th>
                  <th className="px-4 py-3">{t('locations.requiredStaff')}</th>
                  <th className="px-4 py-3">{t('app.status')}</th>
                  {canManage && <th className="px-4 py-3 text-right">{t('app.actions')}</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {locations.map((loc) => (
                  <tr key={loc.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">{loc.code || '—'}</td>
                    <td className="px-4 py-3 font-semibold text-slate-900">{loc.name}</td>
                    <td className="px-4 py-3 text-slate-600">{loc.description || '—'}</td>
                    <td className="px-4 py-3 font-medium text-[#0F2942]">{loc.default_required_staff}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={loc.is_active ? 'active' : 'inactive'} />
                    </td>
                    {canManage && (
                      <td className="px-4 py-3 text-right">
                        <Button variant="ghost" size="sm" onClick={() => openEdit(loc)}>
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
        title={editing ? t('locations.editLocation') : t('locations.addLocation')}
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
              <label className="mb-1 block text-xs font-medium text-slate-700">{t('locations.name')} *</label>
              <Input required {...register('name')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">{t('locations.code')}</label>
              <Input {...register('code')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">{t('locations.requiredStaff')}</label>
              <Input type="number" min={0} max={50} {...register('default_required_staff')} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">{t('locations.sortOrder')}</label>
              <Input type="number" min={0} {...register('sort_order')} />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">{t('locations.description')}</label>
            <Textarea rows={2} {...register('description')} />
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
