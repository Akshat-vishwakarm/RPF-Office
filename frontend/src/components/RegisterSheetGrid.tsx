import { useRef } from 'react';
import { AlertTriangle, Plus, Trash2 } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import type {
  DailySheet,
  DutyEntry,
  LeaveEntry,
  OutstationItem,
  ReconciliationReport,
  RestEntry,
  SickOverstayEntry,
  StaffStrengthEntry,
} from '../types/api';
import { useEmployeeHistory } from '../hooks/useEmployeeHistory';
import { AutoResizeTextarea } from './AutoResizeTextarea';
import { EmployeeHistoryPopover } from './EmployeeHistoryPopover';

interface RegisterSheetGridProps {
  sheet: DailySheet;
  editable: boolean;
  reconciliation: ReconciliationReport;
  calculating?: boolean;
  onChangeSheet: (updater: (prev: DailySheet) => DailySheet) => void;
  onCalculateTotals?: () => void;
}

type RightSlot =
  | { kind: 'rest'; entry: RestEntry }
  | { kind: 'leave-section' }
  | { kind: 'leave-subhdr' }
  | { kind: 'leave'; entry: LeaveEntry }
  | { kind: 'sick-section' }
  | { kind: 'sick-subhdr' }
  | { kind: 'sick'; entry: SickOverstayEntry };

function formatDisplayDate(isoDate: string): string {
  const parts = isoDate.split('-');
  if (parts.length !== 3) return isoDate;
  return `${parts[2]}/${parts[1]}/${parts[0]}`;
}

export function evaluateClientReconciliation(strengthEntries: StaffStrengthEntry[]): ReconciliationReport {
  const warnings: string[] = [];
  const byKey = new Map(strengthEntries.map((e) => [e.particular_key, e]));
  const ranks: Array<keyof Pick<StaffStrengthEntry, 'ipf' | 'si' | 'asi' | 'hc' | 'ct'>> = [
    'ipf',
    'si',
    'asi',
    'hc',
    'ct',
  ];

  for (const row of strengthEntries) {
    const vals = ranks.map((r) => row[r]);
    const hasAnyRank = vals.some((v) => v !== null && v !== undefined);
    if (hasAnyRank && row.total !== null && row.total !== undefined) {
      const sum = vals.reduce<number>((acc, v) => acc + (v ?? 0), 0);
      if (sum !== row.total) {
        warnings.push(`${row.particular_label}: rank sum (${sum}) != Total (${row.total})`);
      }
    }
  }

  const p = byKey.get('present');
  const r = byKey.get('rest_cr');
  const l = byKey.get('leave');
  const s = byKey.get('sick');
  const o = byKey.get('os_absent');
  const tp = byKey.get('total_present');
  if (p && r && l && s && o && tp) {
    for (const f of [...ranks, 'total' as const]) {
      const pv = p[f];
      const tpv = tp[f];
      if (pv !== null && pv !== undefined && tpv !== null && tpv !== undefined) {
        const ded = (r[f] ?? 0) + (l[f] ?? 0) + (s[f] ?? 0) + (o[f] ?? 0);
        const expected = pv - ded;
        if (tpv !== expected) {
          warnings.push(`${f.toUpperCase()}: Present (${pv}) - (${ded}) = ${expected}, entered ${tpv}`);
        }
      }
    }
  }
  return { has_warning: warnings.length > 0, warnings };
}

export function RegisterSheetGrid({
  sheet,
  editable,
  reconciliation,
  calculating = false,
  onChangeSheet,
  onCalculateTotals,
}: RegisterSheetGridProps) {
  const { t, i18n } = useTranslation();
  const cellRefs = useRef<Record<string, HTMLTextAreaElement | null>>({});

  const empHistory = useEmployeeHistory(sheet.post_id, sheet.duty_date, editable);

  const updateDutyEntry = (rowOrder: number, patch: Partial<DutyEntry>) => {
    onChangeSheet((prev) => ({
      ...prev,
      duty_entries: prev.duty_entries.map((d) => (d.row_order === rowOrder ? { ...d, ...patch } : d)),
    }));
  };

  const updateOutstationItems = (rowOrder: number, nextItems: OutstationItem[]) => {
    const normalized = nextItems.map((it, idx) => ({
      serial: String(idx + 1).padStart(2, '0'),
      text: it.text,
    }));
    updateDutyEntry(rowOrder, { outstation_items: normalized });
  };

  const updateRestEntry = (rowOrder: number, patch: Partial<RestEntry>) => {
    onChangeSheet((prev) => ({
      ...prev,
      rest_entries: prev.rest_entries.map((r) => (r.row_order === rowOrder ? { ...r, ...patch } : r)),
    }));
  };

  const updateLeaveEntry = (rowOrder: number, patch: Partial<LeaveEntry>) => {
    onChangeSheet((prev) => ({
      ...prev,
      leave_entries: prev.leave_entries.map((l) => (l.row_order === rowOrder ? { ...l, ...patch } : l)),
    }));
  };

  const updateSickEntry = (rowOrder: number, patch: Partial<SickOverstayEntry>) => {
    onChangeSheet((prev) => ({
      ...prev,
      sick_entries: prev.sick_entries.map((s) => (s.row_order === rowOrder ? { ...s, ...patch } : s)),
    }));
  };

  const appendRightRow = (kind: 'rest' | 'leave' | 'sick') => {
    onChangeSheet((prev) => {
      if (kind === 'rest') {
        const nextIdx = prev.rest_entries.length + 1;
        return {
          ...prev,
          rest_entries: [
            ...prev.rest_entries,
            { row_order: nextIdx, serial_no: nextIdx, employee_name: '', type_period: '', from_to: '' },
          ],
        };
      }
      if (kind === 'leave') {
        const nextIdx = prev.leave_entries.length + 1;
        return {
          ...prev,
          leave_entries: [
            ...prev.leave_entries,
            { row_order: nextIdx, serial_no: nextIdx, employee_name: '', type_period: '', from_to: '' },
          ],
        };
      }
      const nextIdx = prev.sick_entries.length + 1;
      return {
        ...prev,
        sick_entries: [
          ...prev.sick_entries,
          { row_order: nextIdx, serial_no: nextIdx, employee_name: '', status_period: '', from_to: '' },
        ],
      };
    });
  };

  const updateStrengthValue = (
    particularKey: string,
    field: 'ipf' | 'si' | 'asi' | 'hc' | 'ct' | 'total',
    raw: string,
  ) => {
    const trimmed = raw.trim();
    if (trimmed !== '' && !/^\d+$/.test(trimmed)) return;
    const parsed = trimmed === '' ? null : Number.parseInt(trimmed, 10);
    onChangeSheet((prev) => ({
      ...prev,
      strength_entries: prev.strength_entries.map((row) =>
        row.particular_key === particularKey ? { ...row, [field]: parsed } : row,
      ),
    }));
  };

  const sortedDuties = [...sheet.duty_entries].sort((a, b) => a.row_order - b.row_order);
  const nonOutstationDuties = sortedDuties.filter((d) => !d.is_outstation_list);
  const outstationDuty = sortedDuties.find((d) => d.is_outstation_list);

  const restEntries = [...sheet.rest_entries].sort((a, b) => a.row_order - b.row_order);
  const leaveEntries = [...sheet.leave_entries].sort((a, b) => a.row_order - b.row_order);
  const sickEntries = [...sheet.sick_entries].sort((a, b) => a.row_order - b.row_order);
  const strengthEntries = [...sheet.strength_entries].sort((a, b) => a.row_order - b.row_order);

  const rightSlots: RightSlot[] = [
    ...restEntries.map((entry): RightSlot => ({ kind: 'rest', entry })),
    { kind: 'leave-section' },
    { kind: 'leave-subhdr' },
    ...leaveEntries.map((entry): RightSlot => ({ kind: 'leave', entry })),
    { kind: 'sick-section' },
    { kind: 'sick-subhdr' },
    ...sickEntries.map((entry): RightSlot => ({ kind: 'sick', entry })),
  ];

  const outstationSpan = Math.max(5, rightSlots.length - nonOutstationDuties.length);
  const totalBodyRows = Math.max(rightSlots.length, nonOutstationDuties.length + outstationSpan);
  const translatedDay = t(`register.weekdays.${sheet.day_name}`, sheet.day_name);
  const formattedDate = formatDisplayDate(sheet.duty_date);

  const getBeatLabel = (beatName: string) =>
    t(`register.beats.${beatName}`, { defaultValue: beatName });

  const renderRightCells = (slot: RightSlot | undefined) => {
    if (!slot) {
      return (
        <>
          <td className="h-[22px]" />
          <td />
          <td />
          <td />
        </>
      );
    }
    if (slot.kind === 'leave-section') {
      return (
        <td colSpan={4} className="bg-[#f4f4f4]! text-center font-bold text-[11px] py-0.5 px-1">
          <div className="flex items-center justify-center gap-2">
            <span>{t('register.leaveHeading')}</span>
            {editable && (
              <button
                type="button"
                tabIndex={-1}
                onClick={() => appendRightRow('leave')}
                className="register-outstation-controls text-[10px] font-normal px-1 border border-slate-500 rounded bg-white hover:bg-slate-100 cursor-pointer"
              >
                {t('editor.addLeaveRow')}
              </button>
            )}
          </div>
        </td>
      );
    }
    if (slot.kind === 'leave-subhdr') {
      return (
        <>
          <th className="bg-[#f4f4f4]! text-[10.5px] font-bold py-0.5 px-1 text-center">{t('register.snDot')}</th>
          <th className="bg-[#f4f4f4]! text-[10.5px] font-bold py-0.5 px-1 text-center">{t('register.employeeName')}</th>
          <th className="bg-[#f4f4f4]! text-[10.5px] font-bold py-0.5 px-1 text-center">{t('register.typePeriod')}</th>
          <th className="bg-[#f4f4f4]! text-[10.5px] font-bold py-0.5 px-1 text-center">{t('register.fromTo')}</th>
        </>
      );
    }
    if (slot.kind === 'sick-section') {
      return (
        <td colSpan={4} className="bg-[#f4f4f4]! text-center font-bold text-[11px] py-0.5 px-1">
          <div className="flex items-center justify-center gap-2">
            <span>{t('register.sickOverstayHeading')}</span>
            {editable && (
              <button
                type="button"
                tabIndex={-1}
                onClick={() => appendRightRow('sick')}
                className="register-outstation-controls text-[10px] font-normal px-1 border border-slate-500 rounded bg-white hover:bg-slate-100 cursor-pointer"
              >
                {t('editor.addSickRow')}
              </button>
            )}
          </div>
        </td>
      );
    }
    if (slot.kind === 'sick-subhdr') {
      return (
        <>
          <th className="bg-[#f4f4f4]! text-[10.5px] font-bold py-0.5 px-1 text-center">{t('register.snDot')}</th>
          <th className="bg-[#f4f4f4]! text-[10.5px] font-bold py-0.5 px-1 text-center">{t('register.employeeName')}</th>
          <th className="bg-[#f4f4f4]! text-[10.5px] font-bold py-0.5 px-1 text-center">{t('register.statusPeriod')}</th>
          <th className="bg-[#f4f4f4]! text-[10.5px] font-bold py-0.5 px-1 text-center">{t('register.fromTo')}</th>
        </>
      );
    }
    if (slot.kind === 'rest') {
      const e = slot.entry;
      const cellKey = `rest-${e.row_order}-name`;
      return (
        <>
          <td className="text-center font-bold text-[11px] px-1">{e.serial_no}</td>
          <td>
            <AutoResizeTextarea
              value={e.employee_name}
              disabled={!editable}
              align="left"
              clearLabel={t('editor.clearCell')}
              ariaLabel={`Rest ${e.serial_no} Employee Name`}
              testId={`rest-${e.serial_no}-name`}
              onFocusElement={(el) => {
                cellRefs.current[cellKey] = el;
                empHistory.onCellFocus(cellKey, el, e.employee_name, (val) =>
                  updateRestEntry(e.row_order, { employee_name: val }),
                );
              }}
              onKeyDownCell={empHistory.onCellKeyDown}
              onChange={(val) => {
                const el = cellRefs.current[cellKey];
                if (el) {
                  empHistory.onCellChange(cellKey, el, val, (next) =>
                    updateRestEntry(e.row_order, { employee_name: next }),
                  );
                } else {
                  updateRestEntry(e.row_order, { employee_name: val });
                }
              }}
            />
          </td>
          <td>
            <AutoResizeTextarea
              value={e.type_period}
              disabled={!editable}
              clearLabel={t('editor.clearCell')}
              ariaLabel={`Rest ${e.serial_no} Type Period`}
              testId={`rest-${e.serial_no}-type`}
              onChange={(val) => updateRestEntry(e.row_order, { type_period: val })}
            />
          </td>
          <td>
            <AutoResizeTextarea
              value={e.from_to}
              disabled={!editable}
              clearLabel={t('editor.clearCell')}
              ariaLabel={`Rest ${e.serial_no} From-To`}
              testId={`rest-${e.serial_no}-fromto`}
              onChange={(val) => updateRestEntry(e.row_order, { from_to: val })}
            />
          </td>
        </>
      );
    }
    if (slot.kind === 'leave') {
      const e = slot.entry;
      const cellKey = `leave-${e.row_order}-name`;
      return (
        <>
          <td className="text-center font-bold text-[11px] px-1">{e.serial_no}</td>
          <td>
            <AutoResizeTextarea
              value={e.employee_name}
              disabled={!editable}
              align="left"
              clearLabel={t('editor.clearCell')}
              ariaLabel={`Leave ${e.serial_no} Employee Name`}
              testId={`leave-${e.serial_no}-name`}
              onFocusElement={(el) => {
                cellRefs.current[cellKey] = el;
                empHistory.onCellFocus(cellKey, el, e.employee_name, (val) =>
                  updateLeaveEntry(e.row_order, { employee_name: val }),
                );
              }}
              onKeyDownCell={empHistory.onCellKeyDown}
              onChange={(val) => {
                const el = cellRefs.current[cellKey];
                if (el) {
                  empHistory.onCellChange(cellKey, el, val, (next) =>
                    updateLeaveEntry(e.row_order, { employee_name: next }),
                  );
                } else {
                  updateLeaveEntry(e.row_order, { employee_name: val });
                }
              }}
            />
          </td>
          <td>
            <AutoResizeTextarea
              value={e.type_period}
              disabled={!editable}
              clearLabel={t('editor.clearCell')}
              ariaLabel={`Leave ${e.serial_no} Type Period`}
              testId={`leave-${e.serial_no}-type`}
              onChange={(val) => updateLeaveEntry(e.row_order, { type_period: val })}
            />
          </td>
          <td>
            <AutoResizeTextarea
              value={e.from_to}
              disabled={!editable}
              clearLabel={t('editor.clearCell')}
              ariaLabel={`Leave ${e.serial_no} From-To`}
              testId={`leave-${e.serial_no}-fromto`}
              onChange={(val) => updateLeaveEntry(e.row_order, { from_to: val })}
            />
          </td>
        </>
      );
    }
    const e = slot.entry;
    const cellKey = `sick-${e.row_order}-name`;
    return (
      <>
        <td className="text-center font-bold text-[11px] px-1">{e.serial_no}</td>
        <td>
          <AutoResizeTextarea
            value={e.employee_name}
            disabled={!editable}
            align="left"
            clearLabel={t('editor.clearCell')}
            ariaLabel={`Sick ${e.serial_no} Employee Name`}
            testId={`sick-${e.serial_no}-name`}
            onFocusElement={(el) => {
              cellRefs.current[cellKey] = el;
              empHistory.onCellFocus(cellKey, el, e.employee_name, (val) =>
                updateSickEntry(e.row_order, { employee_name: val }),
              );
            }}
            onKeyDownCell={empHistory.onCellKeyDown}
            onChange={(val) => {
              const el = cellRefs.current[cellKey];
              if (el) {
                empHistory.onCellChange(cellKey, el, val, (next) =>
                  updateSickEntry(e.row_order, { employee_name: next }),
                );
              } else {
                updateSickEntry(e.row_order, { employee_name: val });
              }
            }}
          />
        </td>
        <td>
          <AutoResizeTextarea
            value={e.status_period}
            disabled={!editable}
            clearLabel={t('editor.clearCell')}
            ariaLabel={`Sick ${e.serial_no} Status Period`}
            testId={`sick-${e.serial_no}-status`}
            onChange={(val) => updateSickEntry(e.row_order, { status_period: val })}
          />
        </td>
        <td>
          <AutoResizeTextarea
            value={e.from_to}
            disabled={!editable}
            clearLabel={t('editor.clearCell')}
            ariaLabel={`Sick ${e.serial_no} From-To`}
            testId={`sick-${e.serial_no}-fromto`}
            onChange={(val) => updateSickEntry(e.row_order, { from_to: val })}
          />
        </td>
      </>
    );
  };

  return (
    <div className="register-scroll-wrap w-full overflow-x-auto pb-2">
      <div className="register-paper min-w-[1160px] w-full max-w-[1440px] mx-auto shadow-sm">
        <table className="register-table" data-testid="register-sheet-table">
          <colgroup>
            <col style={{ width: '3.6%' }} />
            <col style={{ width: '21.4%' }} />
            <col style={{ width: '13.5%' }} />
            <col style={{ width: '13.5%' }} />
            <col style={{ width: '13.5%' }} />
            <col style={{ width: '4.2%' }} />
            <col style={{ width: '12.5%' }} />
            <col style={{ width: '8.9%' }} />
            <col style={{ width: '8.9%' }} />
          </colgroup>

          <thead>
            {/* Row 1: Main Title + Date + Day */}
            <tr>
              <th colSpan={9} className="py-1 px-2 text-center">
                <div className="flex flex-wrap items-center justify-center gap-2 text-[14px] font-bold tracking-wide">
                  {i18n.language !== 'en' && (
                    <span className="text-[12px] text-slate-800">
                      [{t('register.dutyDeploymentPrefix')} — {sheet.post_name}]
                    </span>
                  )}
                  <input
                    type="text"
                    value={sheet.header_title}
                    disabled={!editable}
                    aria-label="Register Header Title"
                    data-testid="sheet-header-title"
                    onChange={(e) =>
                      onChangeSheet((prev) => ({ ...prev, header_title: e.target.value }))
                    }
                    className="register-input text-center font-bold text-[14px]! w-auto min-w-[340px] max-w-[680px] inline-block"
                  />
                  <span>
                    {t('register.dtLabel')}-{formattedDate} ({translatedDay})
                  </span>
                </div>
              </th>
            </tr>

            {/* Row 2: Post / Office Designation */}
            <tr>
              <th colSpan={9} className="py-0.5 px-2 text-center">
                <input
                  type="text"
                  value={sheet.office_designation}
                  disabled={!editable}
                  aria-label="Office Designation"
                  data-testid="sheet-office-designation"
                  onChange={(e) =>
                    onChangeSheet((prev) => ({ ...prev, office_designation: e.target.value }))
                  }
                  className="register-input text-center font-bold text-[13px]! max-w-[420px] mx-auto"
                />
              </th>
            </tr>

            {/* Row 3: Section Group Headings */}
            <tr>
              <th colSpan={2} className="bg-[#f4f4f4]! text-center font-bold text-[11px] py-0.5">
                {t('register.beatLabel')}
              </th>
              <th rowSpan={2} className="bg-[#f4f4f4]! text-center font-bold px-1 py-0.5 align-middle">
                <input
                  type="text"
                  value={sheet.night_shift_label}
                  disabled={!editable}
                  aria-label="Night Shift Label"
                  onChange={(e) =>
                    onChangeSheet((prev) => ({ ...prev, night_shift_label: e.target.value }))
                  }
                  className="register-input text-center font-bold text-[11px]!"
                />
                <input
                  type="text"
                  value={sheet.night_shift_date_label}
                  disabled={!editable}
                  placeholder={editable ? '(DD&DD/MM/YYYY)' : ''}
                  aria-label="Night Shift Dates"
                  onChange={(e) =>
                    onChangeSheet((prev) => ({ ...prev, night_shift_date_label: e.target.value }))
                  }
                  className="register-input text-center font-semibold text-[10px]! py-0!"
                />
              </th>
              <th rowSpan={2} className="bg-[#f4f4f4]! text-center font-bold px-1 py-0.5 align-middle">
                <input
                  type="text"
                  value={sheet.morning_shift_label}
                  disabled={!editable}
                  aria-label="Morning Shift Label"
                  onChange={(e) =>
                    onChangeSheet((prev) => ({ ...prev, morning_shift_label: e.target.value }))
                  }
                  className="register-input text-center font-bold text-[11px]!"
                />
              </th>
              <th rowSpan={2} className="bg-[#f4f4f4]! text-center font-bold px-1 py-0.5 align-middle">
                <input
                  type="text"
                  value={sheet.evening_shift_label}
                  disabled={!editable}
                  aria-label="Evening Shift Label"
                  onChange={(e) =>
                    onChangeSheet((prev) => ({ ...prev, evening_shift_label: e.target.value }))
                  }
                  className="register-input text-center font-bold text-[11px]!"
                />
              </th>
              <th colSpan={4} className="bg-[#f4f4f4]! text-center font-bold text-[11px] py-0.5 px-1">
                <div className="flex items-center justify-center gap-2">
                  <span>{t('register.restCrGh')}</span>
                  {editable && (
                    <button
                      type="button"
                      tabIndex={-1}
                      onClick={() => appendRightRow('rest')}
                      className="register-outstation-controls text-[10px] font-normal px-1 border border-slate-500 rounded bg-white hover:bg-slate-100 cursor-pointer"
                    >
                      {t('editor.addRestRow')}
                    </button>
                  )}
                </div>
              </th>
            </tr>

            {/* Row 4: Column Labels */}
            <tr>
              <th className="bg-[#f4f4f4]! text-center font-bold text-[10.5px] py-0.5 px-0.5">
                {t('register.snShort')}
              </th>
              <th className="bg-[#f4f4f4]! text-center font-bold text-[10px] leading-tight py-0.5 px-1">
                <div>{t('register.dutyBeatName')}</div>
                <div>{t('register.subOrdOfficers')}</div>
              </th>
              <th className="bg-[#f4f4f4]! text-center font-bold text-[10.5px] py-0.5 px-0.5">
                {t('register.snDot')}
              </th>
              <th className="bg-[#f4f4f4]! text-center font-bold text-[10.5px] py-0.5 px-1">
                {t('register.employeeName')}
              </th>
              <th className="bg-[#f4f4f4]! text-center font-bold text-[10.5px] py-0.5 px-1">
                {t('register.typePeriod')}
              </th>
              <th className="bg-[#f4f4f4]! text-center font-bold text-[10.5px] py-0.5 px-1">
                {t('register.fromTo')}
              </th>
            </tr>
          </thead>

          <tbody>
            {Array.from({ length: totalBodyRows }).map((_, idx) => {
              const duty = idx < nonOutstationDuties.length ? nonOutstationDuties[idx] : undefined;
              const isOutstationStart = idx === nonOutstationDuties.length;
              const rightSlot = rightSlots[idx];

              return (
                <tr key={`body-row-${idx}`}>
                  {duty ? (
                    <>
                      <td className="text-center font-bold text-[11px] px-1">
                        {duty.serial_label}
                      </td>
                      <td className="px-1.5 py-0.5 font-bold text-[11px] leading-tight align-middle">
                        <div>{getBeatLabel(duty.beat_name)}</div>
                        {duty.beat_name === 'Local Divyang Coach T/E' && (
                          <input
                            type="text"
                            value={duty.beat_subtext}
                            disabled={!editable}
                            placeholder={editable ? t('register.subtextPlaceholder') : ''}
                            aria-label="Local Divyang Coach Reference"
                            onChange={(e) =>
                              updateDutyEntry(duty.row_order, { beat_subtext: e.target.value })
                            }
                            className="register-input text-left font-bold text-[10px]! px-0.5! py-0!"
                          />
                        )}
                      </td>
                      {duty.is_merged_shifts ? (
                        <td colSpan={3}>
                          <AutoResizeTextarea
                            value={duty.merged_text}
                            disabled={!editable}
                            align="left"
                            clearLabel={t('editor.clearCell')}
                            ariaLabel={`${duty.beat_name} Assignment`}
                            testId={`duty-${duty.row_order}-merged`}
                            onFocusElement={(el) => {
                              const k = `duty-${duty.row_order}-merged`;
                              cellRefs.current[k] = el;
                              empHistory.onCellFocus(k, el, duty.merged_text, (val) =>
                                updateDutyEntry(duty.row_order, { merged_text: val }),
                              );
                            }}
                            onKeyDownCell={empHistory.onCellKeyDown}
                            onChange={(val) => {
                              const k = `duty-${duty.row_order}-merged`;
                              const el = cellRefs.current[k];
                              if (el) {
                                empHistory.onCellChange(k, el, val, (next) =>
                                  updateDutyEntry(duty.row_order, { merged_text: next }),
                                );
                              } else {
                                updateDutyEntry(duty.row_order, { merged_text: val });
                              }
                            }}
                          />
                        </td>
                      ) : (
                        <>
                          <td>
                            <AutoResizeTextarea
                              value={duty.shift_1_text}
                              disabled={!editable}
                              clearLabel={t('editor.clearCell')}
                              ariaLabel={`${duty.beat_name} Shift 19:00-07:00`}
                              testId={`duty-${duty.row_order}-s1`}
                              onFocusElement={(el) => {
                                const k = `duty-${duty.row_order}-s1`;
                                cellRefs.current[k] = el;
                                empHistory.onCellFocus(k, el, duty.shift_1_text, (val) =>
                                  updateDutyEntry(duty.row_order, { shift_1_text: val }),
                                );
                              }}
                              onKeyDownCell={empHistory.onCellKeyDown}
                              onChange={(val) => {
                                const k = `duty-${duty.row_order}-s1`;
                                const el = cellRefs.current[k];
                                if (el) {
                                  empHistory.onCellChange(k, el, val, (next) =>
                                    updateDutyEntry(duty.row_order, { shift_1_text: next }),
                                  );
                                } else {
                                  updateDutyEntry(duty.row_order, { shift_1_text: val });
                                }
                              }}
                            />
                          </td>
                          <td>
                            <AutoResizeTextarea
                              value={duty.shift_2_text}
                              disabled={!editable}
                              clearLabel={t('editor.clearCell')}
                              ariaLabel={`${duty.beat_name} Shift 07:00-15:00`}
                              testId={`duty-${duty.row_order}-s2`}
                              onFocusElement={(el) => {
                                const k = `duty-${duty.row_order}-s2`;
                                cellRefs.current[k] = el;
                                empHistory.onCellFocus(k, el, duty.shift_2_text, (val) =>
                                  updateDutyEntry(duty.row_order, { shift_2_text: val }),
                                );
                              }}
                              onKeyDownCell={empHistory.onCellKeyDown}
                              onChange={(val) => {
                                const k = `duty-${duty.row_order}-s2`;
                                const el = cellRefs.current[k];
                                if (el) {
                                  empHistory.onCellChange(k, el, val, (next) =>
                                    updateDutyEntry(duty.row_order, { shift_2_text: next }),
                                  );
                                } else {
                                  updateDutyEntry(duty.row_order, { shift_2_text: val });
                                }
                              }}
                            />
                          </td>
                          <td>
                            <AutoResizeTextarea
                              value={duty.shift_3_text}
                              disabled={!editable}
                              clearLabel={t('editor.clearCell')}
                              ariaLabel={`${duty.beat_name} Shift 15:00-23:00`}
                              testId={`duty-${duty.row_order}-s3`}
                              onFocusElement={(el) => {
                                const k = `duty-${duty.row_order}-s3`;
                                cellRefs.current[k] = el;
                                empHistory.onCellFocus(k, el, duty.shift_3_text, (val) =>
                                  updateDutyEntry(duty.row_order, { shift_3_text: val }),
                                );
                              }}
                              onKeyDownCell={empHistory.onCellKeyDown}
                              onChange={(val) => {
                                const k = `duty-${duty.row_order}-s3`;
                                const el = cellRefs.current[k];
                                if (el) {
                                  empHistory.onCellChange(k, el, val, (next) =>
                                    updateDutyEntry(duty.row_order, { shift_3_text: next }),
                                  );
                                } else {
                                  updateDutyEntry(duty.row_order, { shift_3_text: val });
                                }
                              }}
                            />
                          </td>
                        </>
                      )}
                    </>
                  ) : isOutstationStart ? (
                    <>
                      <td rowSpan={outstationSpan} className="text-center font-bold text-[11px]" />
                      <td
                        rowSpan={outstationSpan}
                        className="px-1.5 py-1 font-bold text-[11px] align-top!"
                      >
                        {outstationDuty ? getBeatLabel(outstationDuty.beat_name) : 'Out Stn & Others Duties'}
                      </td>
                      <td colSpan={3} rowSpan={outstationSpan} className="align-top! p-1!">
                        {outstationDuty && (
                          <div className="space-y-0.5">
                            {outstationDuty.outstation_items.map((item, itemIdx) => (
                              <div key={`out-${itemIdx}`} className="flex items-start gap-1">
                                <span className="text-[11px] font-bold pt-0.5 shrink-0 w-6">
                                  {item.serial}.
                                </span>
                                <AutoResizeTextarea
                                  value={item.text}
                                  disabled={!editable}
                                  align="left"
                                  placeholder={editable ? t('register.outstationPlaceholder') : ''}
                                  clearLabel={t('editor.clearCell')}
                                  ariaLabel={`Outstation entry ${item.serial}`}
                                  testId={`outstation-${item.serial}`}
                                  onFocusElement={(el) => {
                                    const k = `outstation-${item.serial}`;
                                    cellRefs.current[k] = el;
                                    empHistory.onCellFocus(k, el, item.text, (nextText) => {
                                      const next = outstationDuty.outstation_items.map((orig, i) =>
                                        i === itemIdx ? { ...orig, text: nextText } : orig,
                                      );
                                      updateOutstationItems(outstationDuty.row_order, next);
                                    });
                                  }}
                                  onKeyDownCell={empHistory.onCellKeyDown}
                                  onChange={(val) => {
                                    const k = `outstation-${item.serial}`;
                                    const el = cellRefs.current[k];
                                    const applyFn = (nextText: string) => {
                                      const next = outstationDuty.outstation_items.map((orig, i) =>
                                        i === itemIdx ? { ...orig, text: nextText } : orig,
                                      );
                                      updateOutstationItems(outstationDuty.row_order, next);
                                    };
                                    if (el) {
                                      empHistory.onCellChange(k, el, val, applyFn);
                                    } else {
                                      applyFn(val);
                                    }
                                  }}
                                />
                                {editable && outstationDuty.outstation_items.length > 1 && (
                                  <button
                                    type="button"
                                    tabIndex={-1}
                                    title={t('editor.removeOutstation')}
                                    onClick={() => {
                                      const next = outstationDuty.outstation_items.filter(
                                        (_, i) => i !== itemIdx,
                                      );
                                      updateOutstationItems(outstationDuty.row_order, next);
                                    }}
                                    className="register-outstation-controls p-0.5 text-slate-400 hover:text-red-700 cursor-pointer"
                                  >
                                    <Trash2 className="w-3 h-3" />
                                  </button>
                                )}
                              </div>
                            ))}
                            {editable && (
                              <button
                                type="button"
                                tabIndex={-1}
                                data-testid="add-outstation-btn"
                                onClick={() =>
                                  updateOutstationItems(outstationDuty.row_order, [
                                    ...outstationDuty.outstation_items,
                                    {
                                      serial: String(outstationDuty.outstation_items.length + 1).padStart(2, '0'),
                                      text: '',
                                    },
                                  ])
                                }
                                className="register-outstation-controls mt-1 inline-flex items-center gap-1 text-[10px] font-medium px-1.5 py-0.5 border border-slate-400 rounded bg-slate-50 hover:bg-slate-100 cursor-pointer"
                              >
                                <Plus className="w-3 h-3" />
                                <span>{t('editor.addOutstation')}</span>
                              </button>
                            )}
                          </div>
                        )}
                      </td>
                    </>
                  ) : null}

                  {renderRightCells(rightSlot)}
                </tr>
              );
            })}

            {/* Spacer row separating deployment/rest tables from Staff Strength Summary */}
            <tr>
              <td colSpan={9} className="h-2.5 bg-white!" />
            </tr>

            {/* Section F: Staff Strength Summary */}
            <tr>
              <th colSpan={2} className="bg-[#f4f4f4]! text-left font-bold text-[11px] px-2 py-0.5">
                {t('register.particulars')}
              </th>
              <th className="bg-[#f4f4f4]! text-center font-bold text-[11px] py-0.5">{t('register.ipf')}</th>
              <th className="bg-[#f4f4f4]! text-center font-bold text-[11px] py-0.5">{t('register.si')}</th>
              <th className="bg-[#f4f4f4]! text-center font-bold text-[11px] py-0.5">{t('register.asi')}</th>
              <th className="bg-[#f4f4f4]! text-center font-bold text-[11px] py-0.5">{t('register.hc')}</th>
              <th className="bg-[#f4f4f4]! text-center font-bold text-[11px] py-0.5">{t('register.ct')}</th>
              <th className="bg-[#f4f4f4]! text-center font-bold text-[11px] py-0.5">{t('register.total')}</th>
              <th className="bg-[#f4f4f4]! text-center py-0.5 px-1">
                {editable && onCalculateTotals && (
                  <button
                    type="button"
                    tabIndex={-1}
                    disabled={calculating}
                    onClick={onCalculateTotals}
                    data-testid="calculate-totals-btn"
                    className="no-print px-2 py-0.5 bg-[#123B66] hover:bg-[#0B1F36] text-white text-[10px] font-semibold rounded cursor-pointer disabled:opacity-60"
                  >
                    {calculating ? t('editor.calculating') : t('editor.calculateTotals')}
                  </button>
                )}
              </th>
            </tr>

            {strengthEntries.map((row) => {
              const emphasize = ['sanctioned', 'present', 'total_present'].includes(row.particular_key);
              const fields: Array<'ipf' | 'si' | 'asi' | 'hc' | 'ct' | 'total'> = [
                'ipf',
                'si',
                'asi',
                'hc',
                'ct',
                'total',
              ];
              return (
                <tr key={row.particular_key}>
                  <td
                    colSpan={2}
                    className={`px-2 py-0.5 text-[11px] ${emphasize ? 'font-bold' : 'font-medium'}`}
                  >
                    {t(`register.strengthRows.${row.particular_key}`, {
                      defaultValue: row.particular_label,
                    })}
                  </td>
                  {fields.map((field) => {
                    const val = row[field];
                    return (
                      <td key={`${row.particular_key}-${field}`}>
                        <input
                          type="text"
                          inputMode="numeric"
                          disabled={!editable}
                          value={val === null || val === undefined ? '' : String(val)}
                          aria-label={`${row.particular_label} ${field.toUpperCase()}`}
                          data-testid={`strength-${row.particular_key}-${field}`}
                          onChange={(e) => updateStrengthValue(row.particular_key, field, e.target.value)}
                          className={`register-input text-center ${
                            emphasize || field === 'total' ? 'font-bold' : 'font-normal'
                          }`}
                        />
                      </td>
                    );
                  })}
                  <td />
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {reconciliation.has_warning && (
        <div
          data-testid="reconciliation-warning"
          className="no-print max-w-[1440px] mx-auto mt-2 p-2.5 bg-amber-50 border border-amber-400 rounded text-amber-950 text-xs flex items-start gap-2"
        >
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-700" />
          <div>
            <div className="font-bold">{t('editor.reconciliationWarningTitle')}</div>
            <ul className="list-disc pl-4 mt-0.5 space-y-0.5">
              {reconciliation.warnings.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
      <EmployeeHistoryPopover
        anchorEl={empHistory.activeCell?.el ?? null}
        suggestions={empHistory.suggestions}
        highlightIdx={empHistory.highlightIdx}
        showSuggestions={empHistory.showSuggestions}
        lastSearchedQuery={empHistory.lastSearchedQuery}
        history={empHistory.history}
        historyLoading={empHistory.historyLoading}
        showHistory={empHistory.showHistory}
        suggestionPanelRef={empHistory.suggestionPanelRef}
        historyPanelRef={empHistory.historyPanelRef}
        onSelectSuggestion={empHistory.selectSuggestion}
        onCheckManualName={(name) => void empHistory.loadHistoryByName(name)}
        onCloseHistory={empHistory.closeHistory}
      />
    </div>
  );
}
