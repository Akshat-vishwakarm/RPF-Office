import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  FileSpreadsheet,
  FileText,
  History,
  Pencil,
  Plus,
  Printer,
  RotateCcw,
  Send,
  ShieldAlert,
  Trash2,
} from 'lucide-react'

import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { ApiError, apiRequest, buildApiUrl } from '../services/api'
import type {
  AssignmentCheckResult,
  AssignmentItem,
  DutyLocationItem,
  RosterDetail,
  ShiftItem,
  StaffAvailabilityItem,
} from '../types/api'
import { formatLocaleDate, formatLocaleDateTime } from '../utils/date'
import { SearchableStaffSelect } from '../components/SearchableStaffSelect'
import { StatusBadge } from '../components/StatusBadge'
import {
  Button,
  Card,
  ConfirmDialog,
  ErrorBanner,
  Modal,
  Select,
  TableSkeleton,
  Textarea,
} from '../components/ui/Primitives'

export function RosterEditorPage() {
  const { rosterId } = useParams<{ rosterId: string }>()
  const { t, i18n } = useTranslation()
  const { hasPermission } = useAuth()
  const { showToast } = useToast()
  const qc = useQueryClient()

  const canEdit = hasPermission('rosters:edit')
  const canSubmit = hasPermission('rosters:submit')
  const canApprove = hasPermission('rosters:approve')
  const canPublish = hasPermission('rosters:publish')
  const canRevise = hasPermission('rosters:revise')
  const canExport = hasPermission('reports:export')

  const [notesDraft, setNotesDraft] = useState('')
  const [assignModalOpen, setAssignModalOpen] = useState(false)
  const [editingAsn, setEditingAsn] = useState<AssignmentItem | null>(null)
  const [selectedLocId, setSelectedLocId] = useState('')
  const [selectedShiftId, setSelectedShiftId] = useState('')
  const [selectedStaffId, setSelectedStaffId] = useState('')
  const [asnNotes, setAsnNotes] = useState('')
  const [ackWarnings, setAckWarnings] = useState(false)
  const [liveCheck, setLiveCheck] = useState<AssignmentCheckResult | null>(null)

  const [removingAsn, setRemovingAsn] = useState<AssignmentItem | null>(null)
  const [workflowAction, setWorkflowAction] = useState<
    null | 'submit' | 'return' | 'approve' | 'publish' | 'archive'
  >(null)
  const [workflowRemarks, setWorkflowRemarks] = useState('')
  const [reviseOpen, setReviseOpen] = useState(false)
  const [reviseReason, setReviseReason] = useState('')

  const {
    data: roster,
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: ['roster-detail', rosterId],
    queryFn: () => apiRequest<RosterDetail>(`/rosters/${rosterId}`),
    enabled: !!rosterId,
  })

  useEffect(() => {
    if (roster) {
      setNotesDraft(roster.notes || '')
    }
  }, [roster])

  const { data: locations = [] } = useQuery({
    queryKey: ['locations-active', roster?.post_id],
    queryFn: () =>
      apiRequest<DutyLocationItem[]>(`/duty-locations?post_id=${roster!.post_id}`),
    enabled: !!roster?.post_id,
  })

  const { data: shifts = [] } = useQuery({
    queryKey: ['shifts-active', roster?.post_id],
    queryFn: () => apiRequest<ShiftItem[]>(`/shifts?post_id=${roster!.post_id}`),
    enabled: !!roster?.post_id,
  })

  const { data: staffAvailability = [] } = useQuery({
    queryKey: ['roster-availability', rosterId, selectedShiftId],
    queryFn: () => {
      const qs = selectedShiftId ? `?shift_id=${selectedShiftId}` : ''
      return apiRequest<StaffAvailabilityItem[]>(`/rosters/${rosterId}/availability${qs}`)
    },
    enabled: !!rosterId && assignModalOpen,
  })

  // Real-time conflict check whenever user manually selects staff, shift, or location
  useEffect(() => {
    if (!assignModalOpen || !rosterId || !selectedLocId || !selectedShiftId || !selectedStaffId) {
      setLiveCheck(null)
      return
    }
    let cancelled = false
    apiRequest<AssignmentCheckResult>('/assignments/check', {
      method: 'POST',
      body: JSON.stringify({
        roster_id: rosterId,
        duty_location_id: selectedLocId,
        shift_id: selectedShiftId,
        staff_id: selectedStaffId,
        exclude_assignment_id: editingAsn?.id || null,
      }),
    })
      .then((res) => {
        if (!cancelled) setLiveCheck(res)
      })
      .catch(() => {
        if (!cancelled) setLiveCheck(null)
      })
    return () => {
      cancelled = true
    }
  }, [assignModalOpen, rosterId, selectedLocId, selectedShiftId, selectedStaffId, editingAsn?.id])

  const refreshRoster = () => {
    void qc.invalidateQueries({ queryKey: ['roster-detail', rosterId] })
    void qc.invalidateQueries({ queryKey: ['rosters'] })
    void qc.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const saveNotesMutation = useMutation({
    mutationFn: () =>
      apiRequest<RosterDetail>(`/rosters/${rosterId}`, {
        method: 'PUT',
        body: JSON.stringify({
          notes: notesDraft,
          expected_version: roster!.version,
        }),
      }),
    onSuccess: () => {
      showToast(t('app.save'))
      refreshRoster()
    },
    onError: (err: Error) => {
      showToast(err.message, 'error')
      void refetch()
    },
  })

  const saveAssignmentMutation = useMutation({
    mutationFn: () => {
      if (editingAsn) {
        return apiRequest(`/assignments/${editingAsn.id}`, {
          method: 'PUT',
          body: JSON.stringify({
            duty_location_id: selectedLocId,
            shift_id: selectedShiftId,
            staff_id: selectedStaffId,
            notes: asnNotes || null,
            expected_roster_version: roster!.version,
            acknowledge_warnings: ackWarnings,
          }),
        })
      }
      return apiRequest('/assignments', {
        method: 'POST',
        body: JSON.stringify({
          roster_id: roster!.id,
          duty_location_id: selectedLocId,
          shift_id: selectedShiftId,
          staff_id: selectedStaffId,
          notes: asnNotes || null,
          expected_roster_version: roster!.version,
          acknowledge_warnings: ackWarnings,
        }),
      })
    },
    onSuccess: () => {
      showToast(t('rosters.assignedToast'))
      setAssignModalOpen(false)
      refreshRoster()
    },
    onError: (err: unknown) => {
      if (err instanceof ApiError) {
        showToast(err.message, 'error')
        if (err.status === 409 && !err.conflicts?.length && !err.warnings?.length) {
          void refetch()
        }
      }
    },
  })

  const removeMutation = useMutation({
    mutationFn: (asn: AssignmentItem) =>
      apiRequest(`/assignments/${asn.id}?expected_roster_version=${roster!.version}`, {
        method: 'DELETE',
      }),
    onSuccess: () => {
      showToast(t('rosters.removedToast'))
      setRemovingAsn(null)
      refreshRoster()
    },
    onError: (err: Error) => {
      showToast(err.message, 'error')
      void refetch()
    },
  })

  const workflowMutation = useMutation({
    mutationFn: ({ action, remarks }: { action: string; remarks: string }) =>
      apiRequest<RosterDetail>(`/rosters/${rosterId}/${action}`, {
        method: 'POST',
        body: JSON.stringify({
          expected_version: roster!.version,
          remarks: remarks || null,
        }),
      }),
    onSuccess: (updated) => {
      showToast(t('rosters.transitionToast', { status: updated.status }))
      setWorkflowAction(null)
      setWorkflowRemarks('')
      refreshRoster()
    },
    onError: (err: Error) => {
      showToast(err.message, 'error')
      void refetch()
    },
  })

  const reviseMutation = useMutation({
    mutationFn: () =>
      apiRequest<RosterDetail>(`/rosters/${rosterId}/revise`, {
        method: 'POST',
        body: JSON.stringify({
          expected_version: roster!.version,
          reason: reviseReason,
        }),
      }),
    onSuccess: () => {
      showToast(t('rosters.transitionToast', { status: 'draft' }))
      setReviseOpen(false)
      setReviseReason('')
      refreshRoster()
    },
    onError: (err: Error) => {
      showToast(err.message, 'error')
      void refetch()
    },
  })

  const matrix = useMemo(() => {
    const map = new Map<string, AssignmentItem[]>()
    if (!roster) return map
    for (const a of roster.assignments) {
      const key = `${a.duty_location_id}:${a.shift_id}`
      const existing = map.get(key) || []
      existing.push(a)
      map.set(key, existing)
    }
    return map
  }, [roster])

  if (isLoading) {
    return (
      <Card>
        <TableSkeleton rows={6} cols={4} />
      </Card>
    )
  }

  if (error || !roster) {
    return <ErrorBanner message={(error as Error)?.message || t('app.noData')} />
  }

  const isEditableState = canEdit && (roster.status === 'draft' || roster.status === 'returned')
  const lang = i18n.language.slice(0, 2)

  const openAssignForCell = (locId: string, shiftId: string) => {
    setEditingAsn(null)
    setSelectedLocId(locId)
    setSelectedShiftId(shiftId)
    setSelectedStaffId('')
    setAsnNotes('')
    setAckWarnings(false)
    setLiveCheck(null)
    setAssignModalOpen(true)
  }

  const openEditAssignment = (asn: AssignmentItem) => {
    setEditingAsn(asn)
    setSelectedLocId(asn.duty_location_id)
    setSelectedShiftId(asn.shift_id)
    setSelectedStaffId(asn.staff_id)
    setAsnNotes(asn.notes || '')
    setAckWarnings(false)
    setLiveCheck(null)
    setAssignModalOpen(true)
  }

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link
            to="/rosters"
            className="no-print inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            {t('app.back')}
          </Link>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-xl font-bold text-slate-900">
                {roster.post_code} — {formatLocaleDate(roster.roster_date, i18n.language)}
              </h1>
              <StatusBadge status={roster.status} />
              <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
                {t('rosters.versionBadge', {
                  version: roster.version,
                  rev: roster.current_revision_no,
                })}
              </span>
            </div>
            <p className="text-xs text-slate-600">{roster.post_name}</p>
          </div>
        </div>

        {/* Actions */}
        <div className="no-print flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => window.print()}>
            <Printer className="h-3.5 w-3.5" />
            {t('app.print')}
          </Button>
          {canExport && (
            <>
              <a
                href={buildApiUrl(`/reports/roster/${roster.id}/pdf?lang=${lang}`)}
                className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <FileText className="h-3.5 w-3.5 text-red-700" />
                {t('app.exportPdf')}
              </a>
              <a
                href={buildApiUrl(`/reports/roster/${roster.id}/excel?lang=${lang}`)}
                className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <FileSpreadsheet className="h-3.5 w-3.5 text-emerald-700" />
                {t('app.exportExcel')}
              </a>
            </>
          )}

          {canSubmit && (roster.status === 'draft' || roster.status === 'returned') && (
            <Button size="sm" onClick={() => setWorkflowAction('submit')}>
              <Send className="h-3.5 w-3.5" />
              {t('rosters.submitRoster')}
            </Button>
          )}
          {canApprove && roster.status === 'submitted' && (
            <>
              <Button variant="outline" size="sm" onClick={() => setWorkflowAction('return')}>
                <RotateCcw className="h-3.5 w-3.5" />
                {t('rosters.returnRoster')}
              </Button>
              <Button size="sm" onClick={() => setWorkflowAction('approve')}>
                <CheckCircle2 className="h-3.5 w-3.5" />
                {t('rosters.approveRoster')}
              </Button>
            </>
          )}
          {canPublish && roster.status === 'approved' && (
            <Button size="sm" onClick={() => setWorkflowAction('publish')}>
              {t('rosters.publishRoster')}
            </Button>
          )}
          {canRevise && roster.status === 'published' && (
            <Button variant="secondary" size="sm" onClick={() => setReviseOpen(true)}>
              <History className="h-3.5 w-3.5" />
              {t('rosters.reviseRoster')}
            </Button>
          )}
          {canPublish && roster.status === 'published' && (
            <Button variant="outline" size="sm" onClick={() => setWorkflowAction('archive')}>
              {t('rosters.archiveRoster')}
            </Button>
          )}
        </div>
      </div>

      {/* Manual Policy Notice */}
      <div className="no-print rounded-md border border-blue-200 bg-blue-50 px-4 py-2.5 text-xs text-[#0F2942]">
        <strong>{t('rosters.manualNotice')}</strong> {t('rosters.incompleteDraftInfo')}
      </div>

      {/* Duty Assignment Matrix Table */}
      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-[#0F2942] text-left text-xs font-semibold uppercase tracking-wide text-white">
              <tr>
                <th className="w-60 px-4 py-3">{t('rosters.dutyLocationCol')}</th>
                {shifts.map((sh) => (
                  <th key={sh.id} className="min-w-56 px-4 py-3">
                    <div>{sh.name}</div>
                    <div className="text-[11px] font-normal text-blue-200">
                      {sh.start_time.slice(0, 5)} – {sh.end_time.slice(0, 5)}
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white">
              {locations.map((loc) => (
                <tr key={loc.id} className="align-top hover:bg-slate-50/50">
                  <td className="border-r border-slate-100 px-4 py-3">
                    <div className="font-semibold text-slate-900">{loc.name}</div>
                    {loc.description && (
                      <div className="mt-0.5 text-xs text-slate-500">{loc.description}</div>
                    )}
                  </td>
                  {shifts.map((sh) => {
                    const cellAsns = matrix.get(`${loc.id}:${sh.id}`) || []
                    return (
                      <td key={sh.id} className="border-r border-slate-100 px-3 py-2.5">
                        <div className="space-y-2">
                          {cellAsns.map((asn) => (
                            <div
                              key={asn.id}
                              className="rounded-md border border-slate-200 bg-slate-50 p-2 text-xs"
                            >
                              <div className="flex items-start justify-between gap-2">
                                <div>
                                  <span className="mr-1 inline-block rounded bg-[#0F2942] px-1.5 py-0.5 text-[10px] font-semibold text-white">
                                    {asn.rank_code}
                                  </span>
                                  <span className="font-semibold text-slate-900">
                                    {asn.staff_name}
                                  </span>
                                  <div className="mt-0.5 font-mono text-[11px] text-slate-500">
                                    {asn.staff_code}
                                  </div>
                                  {asn.notes && (
                                    <div className="mt-1 italic text-slate-600">{asn.notes}</div>
                                  )}
                                </div>
                                {isEditableState && (
                                  <div className="no-print flex shrink-0 items-center gap-1">
                                    <button
                                      type="button"
                                      onClick={() => openEditAssignment(asn)}
                                      className="rounded p-1 text-slate-500 hover:bg-white hover:text-[#0F2942] cursor-pointer"
                                      title={t('rosters.editAssignment')}
                                    >
                                      <Pencil className="h-3.5 w-3.5" />
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => setRemovingAsn(asn)}
                                      className="rounded p-1 text-red-600 hover:bg-red-50 cursor-pointer"
                                      title={t('rosters.removeAssignment')}
                                    >
                                      <Trash2 className="h-3.5 w-3.5" />
                                    </button>
                                  </div>
                                )}
                              </div>
                            </div>
                          ))}

                          {isEditableState && (
                            <button
                              type="button"
                              onClick={() => openAssignForCell(loc.id, sh.id)}
                              className="no-print flex w-full items-center justify-center gap-1 rounded border border-dashed border-slate-300 py-1.5 text-xs font-medium text-slate-600 hover:border-[#0F2942] hover:bg-blue-50/50 hover:text-[#0F2942] cursor-pointer"
                            >
                              <Plus className="h-3.5 w-3.5" />
                              {t('rosters.assignStaff')}
                            </button>
                          )}
                        </div>
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Roster Notes */}
      <Card className="p-4">
        <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
          {t('app.notes')}
        </label>
        <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
          <Textarea
            rows={2}
            value={notesDraft}
            disabled={!isEditableState}
            onChange={(e) => setNotesDraft(e.target.value)}
            className="flex-1"
          />
          {isEditableState && (
            <Button
              variant="outline"
              onClick={() => saveNotesMutation.mutate()}
              disabled={saveNotesMutation.isPending}
              className="no-print"
            >
              {t('rosters.saveNotes')}
            </Button>
          )}
        </div>
      </Card>

      {/* Approval & Revision Histories */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="mb-3 text-sm font-semibold text-slate-900">
            {t('rosters.approvalHistory')}
          </h2>
          {roster.approvals.length === 0 ? (
            <p className="text-xs text-slate-500">{t('app.noData')}</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-xs">
              {roster.approvals.map((ap) => (
                <li key={ap.id} className="py-2.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">
                      {ap.actor_name} · {ap.from_status} → {ap.to_status}
                    </span>
                    <span className="text-slate-500">
                      {formatLocaleDateTime(ap.created_at, i18n.language)}
                    </span>
                  </div>
                  {ap.remarks && <p className="mt-1 text-slate-600">{ap.remarks}</p>}
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="mb-3 text-sm font-semibold text-slate-900">
            {t('rosters.revisionsHistory')}
          </h2>
          {roster.revisions.length === 0 ? (
            <p className="text-xs text-slate-500">{t('app.noData')}</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-xs">
              {roster.revisions.map((rv) => (
                <li key={rv.id} className="py-2.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#0F2942]">
                      Rev #{rv.revision_no} · {rv.changed_by_name}
                    </span>
                    <span className="text-slate-500">
                      {formatLocaleDateTime(rv.created_at, i18n.language)}
                    </span>
                  </div>
                  <p className="mt-1 text-slate-700">{rv.reason}</p>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {/* Assign / Edit Staff Modal */}
      <Modal
        open={assignModalOpen}
        title={editingAsn ? t('rosters.editAssignment') : t('rosters.assignStaff')}
        onClose={() => setAssignModalOpen(false)}
      >
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('rosters.dutyLocationCol')}
              </label>
              <Select value={selectedLocId} onChange={(e) => setSelectedLocId(e.target.value)}>
                {locations.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                {t('shifts.name')}
              </label>
              <Select value={selectedShiftId} onChange={(e) => setSelectedShiftId(e.target.value)}>
                {shifts.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.start_time.slice(0, 5)}–{s.end_time.slice(0, 5)})
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {t('rosters.assignStaff')} *
            </label>
            <SearchableStaffSelect
              staffList={staffAvailability}
              value={selectedStaffId}
              onChange={(id) => {
                setSelectedStaffId(id)
                setAckWarnings(false)
              }}
            />
          </div>

          {/* Conflict / Warning Display */}
          {liveCheck && liveCheck.conflicts.length > 0 && (
            <div className="rounded-md border border-red-300 bg-red-50 p-3 text-xs text-red-900">
              <div className="flex items-center gap-1.5 font-semibold">
                <ShieldAlert className="h-4 w-4 text-red-700" />
                {t('rosters.conflictTitle')}
              </div>
              <ul className="mt-1.5 list-disc space-y-1 pl-5">
                {liveCheck.conflicts.map((c, idx) => (
                  <li key={idx}>{c.message}</li>
                ))}
              </ul>
            </div>
          )}

          {liveCheck && liveCheck.warnings.length > 0 && (
            <div className="rounded-md border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
              <div className="flex items-center gap-1.5 font-semibold">
                <AlertTriangle className="h-4 w-4 text-amber-700" />
                {t('rosters.warningTitle')}
              </div>
              <ul className="mt-1.5 list-disc space-y-1 pl-5">
                {liveCheck.warnings.map((w, idx) => (
                  <li key={idx}>{w.message}</li>
                ))}
              </ul>
              <label className="mt-2 flex items-center gap-2 font-medium">
                <input
                  type="checkbox"
                  checked={ackWarnings}
                  onChange={(e) => setAckWarnings(e.target.checked)}
                />
                {t('rosters.acknowledgeWarning')}
              </label>
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">{t('app.notes')}</label>
            <Textarea
              rows={2}
              value={asnNotes}
              onChange={(e) => setAsnNotes(e.target.value)}
              placeholder={t('rosters.dutyNotesPlaceholder')}
            />
          </div>

          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setAssignModalOpen(false)}>
              {t('app.cancel')}
            </Button>
            <Button
              onClick={() => saveAssignmentMutation.mutate()}
              disabled={
                !selectedStaffId ||
                saveAssignmentMutation.isPending ||
                Boolean(liveCheck?.has_conflicts) ||
                Boolean(liveCheck?.has_warnings && !ackWarnings)
              }
            >
              {t('app.save')}
            </Button>
          </div>
        </div>
      </Modal>

      {/* Remove Confirmation */}
      <ConfirmDialog
        open={!!removingAsn}
        title={t('rosters.removeAssignment')}
        message={t('rosters.removeConfirm', {
          name: removingAsn?.staff_name || '',
          location: removingAsn?.duty_location_name || '',
          shift: removingAsn?.shift_name || '',
        })}
        confirmLabel={t('app.delete')}
        danger
        isSubmitting={removeMutation.isPending}
        onCancel={() => setRemovingAsn(null)}
        onConfirm={() => removingAsn && removeMutation.mutate(removingAsn)}
      />

      {/* Workflow Remarks Modal */}
      <Modal
        open={!!workflowAction}
        title={
          workflowAction === 'submit'
            ? t('rosters.submitRoster')
            : workflowAction === 'return'
              ? t('rosters.returnRoster')
              : workflowAction === 'approve'
                ? t('rosters.approveRoster')
                : workflowAction === 'publish'
                  ? t('rosters.publishRoster')
                  : t('rosters.archiveRoster')
        }
        onClose={() => setWorkflowAction(null)}
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {t('rosters.workflowRemarks')}
            </label>
            <Textarea
              rows={3}
              value={workflowRemarks}
              onChange={(e) => setWorkflowRemarks(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setWorkflowAction(null)}>
              {t('app.cancel')}
            </Button>
            <Button
              onClick={() =>
                workflowAction &&
                workflowMutation.mutate({ action: workflowAction, remarks: workflowRemarks })
              }
              disabled={workflowMutation.isPending}
            >
              {t('app.confirm')}
            </Button>
          </div>
        </div>
      </Modal>

      {/* Revision Reason Modal */}
      <Modal
        open={reviseOpen}
        title={t('rosters.reviseRoster')}
        onClose={() => setReviseOpen(false)}
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {t('rosters.reviseReasonLabel')}
            </label>
            <Textarea
              rows={3}
              value={reviseReason}
              onChange={(e) => setReviseReason(e.target.value)}
              placeholder={t('rosters.reviseReasonPlaceholder')}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setReviseOpen(false)}>
              {t('app.cancel')}
            </Button>
            <Button
              onClick={() => reviseMutation.mutate()}
              disabled={reviseReason.trim().length < 5 || reviseMutation.isPending}
            >
              {t('rosters.reviseRoster')}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
