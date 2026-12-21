import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { ClipboardList, Plus } from 'lucide-react'

import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { apiRequest } from '../services/api'
import type { PaginatedResponse, PostItem, RosterItem } from '../types/api'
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

export function RostersListPage() {
  const { t, i18n } = useTranslation()
  const { activePostId, hasPermission } = useAuth()
  const { showToast } = useToast()
  const navigate = useNavigate()
  const qc = useQueryClient()

  const canCreate = hasPermission('rosters:create')
  const [statusFilter, setStatusFilter] = useState('')
  const [createOpen, setCreateOpen] = useState(false)
  const [newPostId, setNewPostId] = useState(activePostId || '')
  const [newDate, setNewDate] = useState(todayIsoDate())
  const [newNotes, setNewNotes] = useState('')

  const { data: posts = [] } = useQuery({
    queryKey: ['posts'],
    queryFn: () => apiRequest<PostItem[]>('/posts'),
  })

  const { data, isLoading, error } = useQuery({
    queryKey: ['rosters', activePostId, statusFilter],
    queryFn: () => {
      const params = new URLSearchParams({ page_size: '30' })
      if (activePostId) params.set('post_id', activePostId)
      if (statusFilter) params.set('status', statusFilter)
      return apiRequest<PaginatedResponse<RosterItem>>(`/rosters?${params.toString()}`)
    },
  })

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest<RosterItem>('/rosters', {
        method: 'POST',
        body: JSON.stringify({
          post_id: newPostId || activePostId || posts[0]?.id,
          roster_date: newDate,
          notes: newNotes || null,
        }),
      }),
    onSuccess: (created) => {
      setCreateOpen(false)
      void qc.invalidateQueries({ queryKey: ['rosters'] })
      navigate(`/rosters/${created.id}`)
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{t('rosters.title')}</h1>
          <p className="text-sm text-slate-600">{t('rosters.subtitle')}</p>
        </div>
        {canCreate && (
          <Button
            onClick={() => {
              setNewPostId(activePostId || posts[0]?.id || '')
              setNewDate(todayIsoDate())
              setNewNotes('')
              setCreateOpen(true)
            }}
          >
            <Plus className="h-4 w-4" />
            {t('rosters.createRoster')}
          </Button>
        )}
      </div>

      <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="text-xs font-medium text-slate-600">{t('rosters.manualNotice')}</div>
        <Select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="w-48"
        >
          <option value="">{t('staff.allStatuses')}</option>
          <option value="draft">{t('status.draft')}</option>
          <option value="submitted">{t('status.submitted')}</option>
          <option value="returned">{t('status.returned')}</option>
          <option value="approved">{t('status.approved')}</option>
          <option value="published">{t('status.published')}</option>
          <option value="archived">{t('status.archived')}</option>
        </Select>
      </Card>

      {error && <ErrorBanner message={(error as Error).message} />}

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
                  <th className="px-4 py-3">{t('rosters.selectDate')}</th>
                  <th className="px-4 py-3">{t('staff.post')}</th>
                  <th className="px-4 py-3">{t('app.status')}</th>
                  <th className="px-4 py-3">{t('rosters.assignStaff')}</th>
                  <th className="px-4 py-3">{t('app.notes')}</th>
                  <th className="px-4 py-3 text-right">{t('app.actions')}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-semibold text-[#0F2942]">
                      {formatLocaleDate(r.roster_date, i18n.language)}
                    </td>
                    <td className="px-4 py-3">
                      {r.post_code} — {r.post_name}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={r.status} />
                    </td>
                    <td className="px-4 py-3 font-medium">{r.assignment_count}</td>
                    <td className="max-w-xs truncate px-4 py-3 text-slate-600">{r.notes || '—'}</td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/rosters/${r.id}`}
                        className="inline-flex items-center gap-1.5 rounded-md bg-[#0F2942] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#173B5E]"
                      >
                        <ClipboardList className="h-3.5 w-3.5" />
                        {t('dashboard.openRoster')}
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={createOpen}
        title={t('rosters.createRoster')}
        onClose={() => setCreateOpen(false)}
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">{t('staff.post')}</label>
            <Select
              value={newPostId || activePostId || posts[0]?.id || ''}
              onChange={(e) => setNewPostId(e.target.value)}
            >
              {posts.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.code} — {p.name}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">{t('rosters.selectDate')}</label>
            <Input type="date" value={newDate} onChange={(e) => setNewDate(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">{t('app.notes')}</label>
            <Textarea
              rows={2}
              value={newNotes}
              onChange={(e) => setNewNotes(e.target.value)}
              placeholder={t('rosters.incompleteDraftInfo')}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setCreateOpen(false)}>
              {t('app.cancel')}
            </Button>
            <Button onClick={() => createMutation.mutate()} disabled={createMutation.isPending}>
              {t('app.create')}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
