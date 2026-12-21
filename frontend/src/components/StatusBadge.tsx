import { useTranslation } from 'react-i18next'

const STATUS_STYLE_MAP: Record<string, string> = {
  // Green: Approved / Published / Active / Available / Verified
  approved: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  published: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  active: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  available: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  verified: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  completed: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  committed: 'bg-emerald-50 text-emerald-800 border-emerald-200',

  // Orange: Pending / Submitted / Returned / Scheduled / Leave / Rest / Assigned
  pending: 'bg-amber-50 text-amber-800 border-amber-200',
  submitted: 'bg-amber-50 text-amber-800 border-amber-200',
  returned: 'bg-amber-50 text-amber-800 border-amber-200',
  scheduled: 'bg-amber-50 text-amber-800 border-amber-200',
  assigned: 'bg-blue-50 text-blue-800 border-blue-200',
  leave: 'bg-amber-50 text-amber-800 border-amber-200',
  rest: 'bg-amber-50 text-amber-800 border-amber-200',
  outstation: 'bg-amber-50 text-amber-800 border-amber-200',
  processed: 'bg-amber-50 text-amber-800 border-amber-200',

  // Red: Conflict / Rejected / Sick / Overstay / Suspended / Failed
  rejected: 'bg-red-50 text-red-800 border-red-200',
  sick: 'bg-red-50 text-red-800 border-red-200',
  overstay: 'bg-red-50 text-red-800 border-red-200',
  suspended: 'bg-red-50 text-red-800 border-red-200',
  failed: 'bg-red-50 text-red-800 border-red-200',

  // Grey: Draft / Inactive / Archived / Cancelled / Transferred
  draft: 'bg-slate-100 text-slate-700 border-slate-300',
  inactive: 'bg-slate-100 text-slate-600 border-slate-300',
  archived: 'bg-slate-100 text-slate-600 border-slate-300',
  cancelled: 'bg-slate-100 text-slate-600 border-slate-300',
  transferred: 'bg-slate-100 text-slate-700 border-slate-300',
}

export function StatusBadge({
  status,
  label,
}: {
  status: string
  label?: string
}) {
  const { t } = useTranslation()
  const key = status.toLowerCase()
  const cls = STATUS_STYLE_MAP[key] || 'bg-slate-100 text-slate-700 border-slate-300'
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${cls}`}
    >
      {label || t(`status.${key}`, { defaultValue: status })}
    </span>
  )
}
