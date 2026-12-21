import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Plus } from 'lucide-react'

import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import type { SupportedLanguage } from '../i18n'
import { apiRequest } from '../services/api'
import type { PostItem, SystemSettingItem } from '../types/api'
import { StatusBadge } from '../components/StatusBadge'
import { Button, Card, Input, Modal, Select } from '../components/ui/Primitives'

export function SettingsPage() {
  const { t, i18n } = useTranslation()
  const { user, changeLanguage, hasPermission, refreshUser } = useAuth()
  const { showToast } = useToast()
  const qc = useQueryClient()

  const canManageSettings = hasPermission('settings:manage')
  const canManagePosts = hasPermission('posts:manage')

  const [defaultPostId, setDefaultPostId] = useState(user?.preference?.default_post_id || '')
  const [minRestHours, setMinRestHours] = useState(8)
  const [hardBlockRest, setHardBlockRest] = useState(true)
  const [retentionDays, setRetentionDays] = useState(30)
  const [maxUploadMb, setMaxUploadMb] = useState(10)

  const [postModalOpen, setPostModalOpen] = useState(false)
  const [postCode, setPostCode] = useState('')
  const [postName, setPostName] = useState('')
  const [postStrength, setPostStrength] = useState(15)

  const { data: posts = [] } = useQuery({
    queryKey: ['posts-all'],
    queryFn: () => apiRequest<PostItem[]>('/posts?include_inactive=true'),
  })

  const { data: sysSettings = [] } = useQuery({
    queryKey: ['system-settings'],
    queryFn: () => apiRequest<SystemSettingItem[]>('/settings'),
  })

  useEffect(() => {
    const rest = sysSettings.find((s) => s.key === 'min_rest_hours_between_shifts')
    if (rest) {
      setMinRestHours(Number(rest.value_json.hours ?? 8))
      setHardBlockRest(Boolean(rest.value_json.enforce_hard_block ?? true))
    }
    const ret = sysSettings.find((s) => s.key === 'ocr_retention_days')
    if (ret) setRetentionDays(Number(ret.value_json.days ?? 30))
    const up = sysSettings.find((s) => s.key === 'max_upload_size_mb')
    if (up) setMaxUploadMb(Number(up.value_json.mb ?? 10))
  }, [sysSettings])

  const savePrefsMutation = useMutation({
    mutationFn: () =>
      apiRequest('/auth/preferences', {
        method: 'PUT',
        body: JSON.stringify({
          language: i18n.language.slice(0, 2),
          default_post_id: defaultPostId || null,
        }),
      }),
    onSuccess: async () => {
      await refreshUser()
      showToast(t('settings.savedToast'))
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  const saveRulesMutation = useMutation({
    mutationFn: async () => {
      await apiRequest('/settings/min_rest_hours_between_shifts', {
        method: 'PUT',
        body: JSON.stringify({
          value_json: { hours: Number(minRestHours), enforce_hard_block: hardBlockRest },
        }),
      })
      await apiRequest('/settings/ocr_retention_days', {
        method: 'PUT',
        body: JSON.stringify({ value_json: { days: Number(retentionDays) } }),
      })
      await apiRequest('/settings/max_upload_size_mb', {
        method: 'PUT',
        body: JSON.stringify({ value_json: { mb: Number(maxUploadMb) } }),
      })
    },
    onSuccess: () => {
      showToast(t('settings.savedToast'))
      void qc.invalidateQueries({ queryKey: ['system-settings'] })
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  const createPostMutation = useMutation({
    mutationFn: () =>
      apiRequest('/posts', {
        method: 'POST',
        body: JSON.stringify({
          code: postCode,
          name: postName,
          sanctioned_strength: Number(postStrength),
        }),
      }),
    onSuccess: () => {
      setPostModalOpen(false)
      setPostCode('')
      setPostName('')
      void qc.invalidateQueries({ queryKey: ['posts-all'] })
      void qc.invalidateQueries({ queryKey: ['posts'] })
      void refreshUser()
    },
    onError: (err: Error) => showToast(err.message, 'error'),
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">{t('settings.title')}</h1>
        <p className="text-sm text-slate-600">{t('settings.subtitle')}</p>
      </div>

      {/* Personal Preferences */}
      <Card className="p-5">
        <h2 className="mb-4 text-sm font-semibold text-slate-900">
          {t('settings.userPrefsTitle')}
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {t('settings.languageLabel')}
            </label>
            <Select
              value={i18n.language.slice(0, 2)}
              onChange={(e) => void changeLanguage(e.target.value as SupportedLanguage)}
            >
              <option value="en">English</option>
              <option value="hi">हिन्दी</option>
              <option value="mr">मराठी</option>
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {t('settings.defaultPostLabel')}
            </label>
            <Select value={defaultPostId} onChange={(e) => setDefaultPostId(e.target.value)}>
              <option value="">{t('app.allPosts')}</option>
              {user?.posts.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.code} — {p.name}
                </option>
              ))}
            </Select>
          </div>
        </div>
        <div className="mt-4 flex justify-end">
          <Button onClick={() => savePrefsMutation.mutate()} disabled={savePrefsMutation.isPending}>
            {t('settings.saveSettings')}
          </Button>
        </div>
      </Card>

      {/* Admin System Rules */}
      {canManageSettings && (
        <Card className="p-5">
          <h2 className="mb-4 text-sm font-semibold text-slate-900">
            {t('settings.systemRulesTitle')}
          </h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('shifts.minRestHours')}
              </label>
              <Input
                type="number"
                min={0}
                max={48}
                value={minRestHours}
                onChange={(e) => setMinRestHours(Number(e.target.value))}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                OCR Retention (Days)
              </label>
              <Input
                type="number"
                min={1}
                max={365}
                value={retentionDays}
                onChange={(e) => setRetentionDays(Number(e.target.value))}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Max Upload Size (MB)
              </label>
              <Input
                type="number"
                min={1}
                max={50}
                value={maxUploadMb}
                onChange={(e) => setMaxUploadMb(Number(e.target.value))}
              />
            </div>
          </div>
          <label className="mt-3 flex items-center gap-2 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={hardBlockRest}
              onChange={(e) => setHardBlockRest(e.target.checked)}
            />
            Enforce minimum rest-period violation as hard assignment conflict
          </label>
          <div className="mt-4 flex justify-end">
            <Button onClick={() => saveRulesMutation.mutate()} disabled={saveRulesMutation.isPending}>
              {t('settings.saveSettings')}
            </Button>
          </div>
        </Card>
      )}

      {/* RPF Posts Configuration */}
      {canManagePosts && (
        <Card className="p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">{t('posts.title')}</h2>
            <Button size="sm" onClick={() => setPostModalOpen(true)}>
              <Plus className="h-3.5 w-3.5" />
              {t('posts.addPost')}
            </Button>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600">
                <tr>
                  <th className="px-3 py-2">{t('posts.code')}</th>
                  <th className="px-3 py-2">{t('posts.name')}</th>
                  <th className="px-3 py-2">{t('posts.sanctionedStrength')}</th>
                  <th className="px-3 py-2">{t('app.status')}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {posts.map((p) => (
                  <tr key={p.id}>
                    <td className="px-3 py-2 font-mono font-semibold text-[#0F2942]">{p.code}</td>
                    <td className="px-3 py-2 font-medium">{p.name}</td>
                    <td className="px-3 py-2">{p.sanctioned_strength}</td>
                    <td className="px-3 py-2">
                      <StatusBadge status={p.is_active ? 'active' : 'inactive'} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Modal
        open={postModalOpen}
        title={t('posts.addPost')}
        onClose={() => setPostModalOpen(false)}
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">{t('posts.code')}</label>
            <Input value={postCode} onChange={(e) => setPostCode(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">{t('posts.name')}</label>
            <Input value={postName} onChange={(e) => setPostName(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {t('posts.sanctionedStrength')}
            </label>
            <Input
              type="number"
              min={0}
              value={postStrength}
              onChange={(e) => setPostStrength(Number(e.target.value))}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setPostModalOpen(false)}>
              {t('app.cancel')}
            </Button>
            <Button onClick={() => createPostMutation.mutate()} disabled={createPostMutation.isPending}>
              {t('app.create')}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
