import { useMemo, useState } from 'react'
import { ChevronDown, Search, X } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import type { StaffAvailabilityItem } from '../types/api'
import { StatusBadge } from './StatusBadge'

interface SearchableStaffSelectProps {
  staffList: StaffAvailabilityItem[]
  value: string
  onChange: (staffId: string) => void
  disabled?: boolean
}

export function SearchableStaffSelect({
  staffList,
  value,
  onChange,
  disabled = false,
}: SearchableStaffSelectProps) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')

  const selected = useMemo(
    () => staffList.find((s) => s.id === value) || null,
    [staffList, value],
  )

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return staffList
    return staffList.filter(
      (s) =>
        s.full_name.toLowerCase().includes(q) ||
        s.employee_code.toLowerCase().includes(q) ||
        s.rank_code.toLowerCase().includes(q),
    )
  }, [staffList, query])

  return (
    <div className="relative">
      <button
        type="button"
        disabled={disabled}
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between rounded-md border border-slate-300 bg-white px-3 py-2 text-left text-sm text-slate-900 hover:bg-slate-50 focus:border-[#0F2942] focus:outline-none disabled:bg-slate-100 cursor-pointer"
      >
        {selected ? (
          <div className="flex min-w-0 flex-1 items-center justify-between gap-2">
            <span className="truncate font-medium">
              {selected.rank_code} {selected.full_name}{' '}
              <span className="text-xs font-normal text-slate-500">({selected.employee_code})</span>
            </span>
            <StatusBadge status={selected.availability_status} />
          </div>
        ) : (
          <span className="text-slate-400">{t('rosters.addStaffPlaceholder')}</span>
        )}
        <ChevronDown className="ml-2 h-4 w-4 shrink-0 text-slate-400" />
      </button>

      {open && (
        <div className="absolute z-40 mt-1 w-full rounded-md border border-slate-200 bg-white shadow-lg">
          <div className="flex items-center gap-2 border-b border-slate-200 px-3 py-2">
            <Search className="h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t('rosters.searchStaffPlaceholder')}
              className="w-full text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none"
              autoFocus
            />
            {query && (
              <button
                type="button"
                onClick={() => setQuery('')}
                className="text-slate-400 hover:text-slate-700"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
          <ul className="max-h-64 overflow-y-auto divide-y divide-slate-100">
            {filtered.length === 0 ? (
              <li className="px-3 py-4 text-center text-xs text-slate-500">{t('app.noData')}</li>
            ) : (
              filtered.map((s) => (
                <li key={s.id}>
                  <button
                    type="button"
                    onClick={() => {
                      onChange(s.id)
                      setOpen(false)
                      setQuery('')
                    }}
                    className={`flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm hover:bg-blue-50 cursor-pointer ${
                      s.id === value ? 'bg-blue-50/70' : ''
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="truncate font-medium text-slate-900">
                        <span className="mr-1.5 inline-block rounded bg-slate-100 px-1.5 py-0.5 text-xs font-semibold text-[#0F2942]">
                          {s.rank_code}
                        </span>
                        {s.full_name}
                      </div>
                      <div className="truncate text-xs text-slate-500">
                        {s.employee_code}
                        {s.availability_detail ? ` · ${s.availability_detail}` : ''}
                      </div>
                    </div>
                    <StatusBadge status={s.availability_status} />
                  </button>
                </li>
              ))
            )}
          </ul>
        </div>
      )}
    </div>
  )
}
