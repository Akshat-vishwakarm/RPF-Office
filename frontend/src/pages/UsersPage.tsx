import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Pencil, Plus } from 'lucide-react'

import { useToast } from '../hooks/useToast'
import { apiRequest } from '../services/api'
import type { PaginatedResponse, PostItem, RoleDetailItem, UserItem } from '../types/api'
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

export function UsersPage() {
  const { t } = useTranslation()
  const { showToast } = useToast()
  const qc = useQueryClient()

  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<UserItem | null>(null)
  const [username, setUsername] = useState('')
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [roleCode, setRoleCode] = useState('duty_officer')
  const [allPosts, setAllPosts] = useState(false)
  const [selectedPosts, setSelectedPosts] = useState<string[]>([])
  const [isActive, setIsActive] = useState(true)

  const { data: usersData, isLoading } = useQuery({
    queryKey: ['users'],
    queryFn: () => apiRequest<PaginatedResponse<UserItem>>('/users?page_size=50'),
  })

  const { data: roles = [] } = useQuery({
    queryKey: ['roles'],
    queryFn: () => apiRequest<RoleDetailItem[]>('/roles'),
  })

  const { data: posts = [] } = useQuery({
    queryKey: ['posts'],
    queryFn: () => apiRequest<PostItem[]>('/posts?include_inactive=true'),
  })

  const saveMutation = useMutation({
    mutationFn: () => {
      if (editing) {
        const body: Record<string, unknown> = {
          full_name: fullName,
          email,
          is_active: isActive,
          can_access_all_posts: allPosts,
          primary_post_id: selectedPosts[0] || null,
          role_codes: [roleCode],
          post_ids: selectedPosts,
        }
        if (password.trim()) body.password = password
        return apiRequest(`/users/${editing.id}`, {
          method: 'PUT',
          body: JSON.stringify(body),
        })
      }
      return apiRequest('/users', {
        method: 'POST',
        body: JSON.stringify({
          username,
          full_name: fullName,
          email,
          password,
          is_active: isActive,
          can_access_all_posts: allPosts,
          primary_post_id: selectedPosts[0] || null,
          role_codes: [roleCode],
          post_ids: selectedPosts,
        }),
      })
    },
    onSuccess: () => {
      showToast(t('users.savedToast'))
      setModalOpen(false)
      void qc.invalidateQueries({ queryKey: ['users'] })
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  const openCreate = () => {
    setEditing(null)
    setUsername('')
    setFullName('')
    setEmail('')
    setPassword('')
    setRoleCode('duty_officer')
    setAllPosts(false)
    setSelectedPosts(posts[0] ? [posts[0].id] : [])
    setIsActive(true)
    setModalOpen(true)
  }

  const openEdit = (u: UserItem) => {
    setEditing(u)
    setUsername(u.username)
    setFullName(u.full_name)
    setEmail(u.email)
    setPassword('')
    setRoleCode(u.roles[0]?.code || 'viewer')
    setAllPosts(u.can_access_all_posts)
    setSelectedPosts(u.posts.map((p) => p.id))
    setIsActive(u.is_active)
    setModalOpen(true)
  }

  const togglePost = (pid: string) => {
    setSelectedPosts((prev) =>
      prev.includes(pid) ? prev.filter((id) => id !== pid) : [...prev, pid],
    )
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{t('users.title')}</h1>
          <p className="text-sm text-slate-600">{t('users.subtitle')}</p>
        </div>
        <Button onClick={openCreate}>
          <Plus className="h-4 w-4" />
          {t('users.addUser')}
        </Button>
      </div>

      <Card className="overflow-hidden">
        {isLoading ? (
          <TableSkeleton rows={5} cols={5} />
        ) : !usersData || usersData.items.length === 0 ? (
          <EmptyState />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-600">
                <tr>
                  <th className="px-4 py-3">{t('users.username')}</th>
                  <th className="px-4 py-3">{t('users.fullName')}</th>
                  <th className="px-4 py-3">{t('users.roles')}</th>
                  <th className="px-4 py-3">{t('users.posts')}</th>
                  <th className="px-4 py-3">{t('app.status')}</th>
                  <th className="px-4 py-3 text-right">{t('app.actions')}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {usersData.items.map((u) => (
                  <tr key={u.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-[#0F2942]">
                      {u.username}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{u.full_name}</div>
                      <div className="text-xs text-slate-500">{u.email}</div>
                    </td>
                    <td className="px-4 py-3">
                      {u.roles.map((r) => (
                        <span
                          key={r.id}
                          className="mr-1 rounded bg-blue-50 px-2 py-0.5 text-xs font-semibold text-[#0F2942]"
                        >
                          {r.name}
                        </span>
                      ))}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {u.can_access_all_posts
                        ? t('users.allPostsAccess')
                        : u.posts.map((p) => p.code).join(', ') || '—'}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={u.is_active ? 'active' : 'inactive'} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Button variant="ghost" size="sm" onClick={() => openEdit(u)}>
                        <Pencil className="h-3.5 w-3.5" />
                        {t('app.edit')}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={modalOpen}
        title={editing ? t('users.editUser') : t('users.addUser')}
        onClose={() => setModalOpen(false)}
      >
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('users.username')}
              </label>
              <Input
                value={username}
                disabled={!!editing}
                onChange={(e) => setUsername(e.target.value)}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('users.fullName')}
              </label>
              <Input value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('users.email')}
              </label>
              <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {editing ? t('users.passwordOptional') : t('users.password')}
              </label>
              <Input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('users.roles')}
              </label>
              <Select value={roleCode} onChange={(e) => setRoleCode(e.target.value)}>
                {roles.map((r) => (
                  <option key={r.id} value={r.code}>
                    {r.name}
                  </option>
                ))}
              </Select>
            </div>
            <div className="flex items-end pb-2">
              <label className="flex items-center gap-2 text-sm text-slate-700">
                <input
                  type="checkbox"
                  checked={isActive}
                  onChange={(e) => setIsActive(e.target.checked)}
                />
                {t('app.active')}
              </label>
            </div>
          </div>

          <div className="space-y-2 border-t border-slate-200 pt-3">
            <label className="flex items-center gap-2 text-sm font-medium text-slate-800">
              <input
                type="checkbox"
                checked={allPosts}
                onChange={(e) => setAllPosts(e.target.checked)}
              />
              {t('users.allPostsAccess')}
            </label>
            <div className="flex flex-wrap gap-3">
              {posts.map((p) => (
                <label key={p.id} className="flex items-center gap-1.5 text-xs text-slate-700">
                  <input
                    type="checkbox"
                    checked={selectedPosts.includes(p.id)}
                    onChange={() => togglePost(p.id)}
                  />
                  {p.code} — {p.name}
                </label>
              ))}
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setModalOpen(false)}>
              {t('app.cancel')}
            </Button>
            <Button onClick={() => saveMutation.mutate()} disabled={saveMutation.isPending}>
              {t('app.save')}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
