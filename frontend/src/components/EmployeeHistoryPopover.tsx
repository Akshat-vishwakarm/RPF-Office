import { useLayoutEffect, useState, type RefObject } from 'react';
import { createPortal } from 'react-dom';
import { useTranslation } from 'react-i18next';
import { Clock, Moon, Search, UserCheck, X } from 'lucide-react';
import type { StaffDutyHistory, StaffSuggestion } from '../types/api';

interface EmployeeHistoryPopoverProps {
  anchorEl: HTMLElement | null;
  suggestions: StaffSuggestion[];
  highlightIdx: number;
  showSuggestions: boolean;
  lastSearchedQuery: string;
  history: StaffDutyHistory | null;
  historyLoading: boolean;
  showHistory: boolean;
  suggestionPanelRef: RefObject<HTMLDivElement | null>;
  historyPanelRef: RefObject<HTMLDivElement | null>;
  onSelectSuggestion: (s: StaffSuggestion) => void;
  onCheckManualName: (name: string) => void;
  onCloseHistory: () => void;
}

function formatShortDate(iso: string, lang: string): string {
  const parts = iso.split('-');
  if (parts.length !== 3) return iso;
  const d = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
  try {
    return d.toLocaleDateString(lang === 'hi' ? 'hi-IN' : lang === 'mr' ? 'mr-IN' : 'en-GB', {
      day: '2-digit',
      month: 'short',
    });
  } catch {
    return `${parts[2]}/${parts[1]}`;
  }
}

export function EmployeeHistoryPopover({
  anchorEl,
  suggestions,
  highlightIdx,
  showSuggestions,
  lastSearchedQuery,
  history,
  historyLoading,
  showHistory,
  suggestionPanelRef,
  historyPanelRef,
  onSelectSuggestion,
  onCheckManualName,
  onCloseHistory,
}: EmployeeHistoryPopoverProps) {
  const { t, i18n } = useTranslation();
  const lang = (i18n.language || 'en').slice(0, 2);

  const [coords, setCoords] = useState<{
    suggTop: number;
    suggLeft: number;
    histTop: number;
    histLeft: number;
  }>({ suggTop: 0, suggLeft: 0, histTop: 0, histLeft: 0 });

  useLayoutEffect(() => {
    if (!anchorEl) return;
    const updatePosition = () => {
      const rect = anchorEl.getBoundingClientRect();
      const vw = window.innerWidth;
      const vh = window.innerHeight;

      // Suggestion dropdown sits just below (or above if close to bottom) without covering the input cell
      const suggHeightEst = Math.min(220, Math.max(suggestions.length * 36 + 32, 72));
      const suggTop =
        rect.bottom + suggHeightEst + 12 <= vh
          ? rect.bottom + 4
          : Math.max(8, rect.top - suggHeightEst - 4);
      const suggLeft = Math.max(8, Math.min(rect.left, vw - 270));

      // Floating History Popup appears cleanly beside the active cell (right, else left, else above/below)
      const histWidth = 390;
      const histHeightEst = 420;
      let histLeft = rect.right + 12;
      let histTop = Math.max(8, Math.min(rect.top - 12, vh - histHeightEst - 8));

      if (histLeft + histWidth > vw - 8) {
        if (rect.left - histWidth - 12 >= 8) {
          histLeft = rect.left - histWidth - 12;
        } else {
          histLeft = Math.max(8, vw - histWidth - 12);
          histTop =
            rect.top - histHeightEst - 10 >= 8
              ? rect.top - histHeightEst - 10
              : Math.min(vh - histHeightEst - 8, rect.bottom + 10);
        }
      }

      setCoords({ suggTop, suggLeft, histTop, histLeft });
    };

    updatePosition();
    window.addEventListener('scroll', updatePosition, true);
    window.addEventListener('resize', updatePosition);
    return () => {
      window.removeEventListener('scroll', updatePosition, true);
      window.removeEventListener('resize', updatePosition);
    };
  }, [anchorEl, suggestions.length, showSuggestions, showHistory]);

  if (!anchorEl || (!showSuggestions && !showHistory)) {
    return null;
  }

  return createPortal(
    <>
      {showSuggestions && (
        <div
          ref={suggestionPanelRef}
          data-rpf-popover="true"
          data-testid="staff-suggestions-panel"
          style={{ top: coords.suggTop, left: coords.suggLeft }}
          className="no-print fixed z-50 w-[260px] bg-white border border-slate-400 rounded shadow-lg text-xs overflow-hidden"
        >
          <div className="px-2.5 py-1 bg-slate-100 border-b border-slate-200 flex items-center justify-between text-[10px] font-bold text-slate-700 uppercase">
            <span>{t('history.matchesFound')}</span>
            <span>{suggestions.length}</span>
          </div>

          {suggestions.length > 0 ? (
            <ul className="max-h-48 overflow-y-auto divide-y divide-slate-100">
              {suggestions.map((s, idx) => (
                <li key={s.id}>
                  <button
                    type="button"
                    data-testid={`staff-suggestion-${idx}`}
                    onMouseDown={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      e.nativeEvent.stopImmediatePropagation();
                      onSelectSuggestion(s);
                    }}
                    className={`w-full text-left px-2.5 py-1.5 flex items-center justify-between gap-2 cursor-pointer ${
                      idx === highlightIdx
                        ? 'bg-[#EAF2FA] text-[#123B66] font-semibold'
                        : 'hover:bg-slate-50 text-slate-900'
                    }`}
                  >
                    <span className="truncate">
                      {idx + 1}. {s.full_name}
                    </span>
                    <span className="shrink-0 flex items-center gap-1">
                      <span className="px-1 py-0.2 bg-slate-200 text-slate-800 rounded text-[10px] font-bold">
                        {s.rank}
                      </span>
                      {s.employee_code && (
                        <span className="text-[9.5px] text-slate-500 font-mono">{s.employee_code}</span>
                      )}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <div className="p-2 text-[11px] text-slate-600 space-y-1.5">
              <div>{t('history.noHistory')}</div>
              {lastSearchedQuery && (
                <button
                  type="button"
                  data-testid="check-manual-history-btn"
                  onMouseDown={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    e.nativeEvent.stopImmediatePropagation();
                    onCheckManualName(lastSearchedQuery);
                  }}
                  className="inline-flex items-center gap-1 px-2 py-1 border border-slate-300 rounded bg-slate-50 hover:bg-slate-100 text-[10.5px] font-medium text-[#123B66] cursor-pointer"
                >
                  <Search className="w-3 h-3" />
                  <span>{lastSearchedQuery}</span>
                </button>
              )}
            </div>
          )}
        </div>
      )}

      {showHistory && (
        <div
          ref={historyPanelRef}
          data-rpf-popover="true"
          data-testid="employee-history-popup"
          role="dialog"
          aria-label={t('history.title')}
          style={{ top: coords.histTop, left: coords.histLeft }}
          className="no-print fixed z-50 w-[390px] max-w-[94vw] max-h-[440px] flex flex-col bg-white border border-slate-400 rounded shadow-xl text-black overflow-hidden"
        >
          {/* Header */}
          <div className="px-3 py-1.5 bg-[#123B66] text-white flex items-center justify-between gap-2 shrink-0">
            <div className="flex items-center gap-1.5 text-[11px] font-bold tracking-wide uppercase">
              <UserCheck className="w-3.5 h-3.5" />
              <span>{t('history.title')}</span>
              {history?.is_demo_data && (
                <span className="px-1 py-0.2 bg-amber-300 text-slate-900 rounded text-[9px] font-bold">
                  {t('history.demoData')}
                </span>
              )}
            </div>
            <button
              type="button"
              data-testid="close-history-popup"
              aria-label={t('history.close')}
              onMouseDown={(e) => {
                e.preventDefault();
                e.stopPropagation();
                e.nativeEvent.stopImmediatePropagation();
                onCloseHistory();
              }}
              className="p-0.5 rounded hover:bg-white/20 text-white cursor-pointer"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>

          {historyLoading ? (
            <div className="p-6 text-center text-[11px] text-slate-600">{t('history.loading')}</div>
          ) : !history ? (
            <div className="p-4 text-center text-[11px] text-slate-600">{t('history.noHistory')}</div>
          ) : (
            <>
              {/* Pinned Employee Identity Header */}
              <div className="px-3 py-2 border-b border-slate-200 flex flex-wrap items-baseline justify-between gap-1 shrink-0 bg-white">
                <div>
                  <div className="text-[13px] font-bold text-slate-950" data-testid="history-employee-name">
                    {history.employee_name}
                  </div>
                  <div className="text-[11px] text-slate-700 flex items-center gap-2">
                    {history.rank && (
                      <span>
                        {t('history.rank')}: <strong>{history.rank}</strong>
                      </span>
                    )}
                    {history.employee_code && (
                      <span>
                        {t('history.employeeId')}: <span className="font-mono">{history.employee_code}</span>
                      </span>
                    )}
                  </div>
                </div>
                <div className="text-[10px] font-semibold text-slate-600">
                  {t('history.last7Days')} ({formatShortDate(history.window_start, lang)} –{' '}
                  {formatShortDate(history.window_end, lang)})
                </div>
              </div>

              {/* Scrollable Middle Table or Empty State */}
              <div className="flex-1 min-h-0 overflow-y-auto px-3 py-1.5 text-[11px]">
                {!history.has_history ? (
                  <div
                    data-testid="history-empty-msg"
                    className="py-4 px-2 text-center bg-slate-50 border border-slate-200 rounded text-slate-700 font-medium"
                  >
                    {t('history.noHistory')}
                  </div>
                ) : (
                  <table className="w-full border-collapse text-[10.5px]">
                    <thead>
                      <tr className="bg-slate-100 text-slate-800 border-b border-slate-300 sticky top-0">
                        <th className="py-1 px-1.5 text-left font-bold">{t('history.date')}</th>
                        <th className="py-1 px-1.5 text-left font-bold">{t('history.shift')}</th>
                        <th className="py-1 px-1.5 text-left font-bold">{t('history.duty')}</th>
                        <th className="py-1 px-1.5 text-left font-bold">{t('history.status')}</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200">
                      {history.records.map((rec, idx) => (
                        <tr key={`${rec.duty_date}-${idx}`} className="hover:bg-slate-50">
                          <td className="py-1 px-1.5 whitespace-nowrap font-semibold">
                            <div>{formatShortDate(rec.duty_date, lang)}</div>
                            <div className="text-[9.5px] font-normal text-slate-500">
                              {t(`register.weekdays.${rec.day_name}`, rec.day_name)}
                            </div>
                          </td>
                          <td className="py-1 px-1.5 whitespace-nowrap">
                            <span className="inline-flex items-center gap-0.5 font-medium">
                              {rec.crosses_midnight && <Moon className="w-2.5 h-2.5 text-[#123B66]" />}
                              <span>{t(`history.shifts.${rec.shift_category}`, rec.shift_label)}</span>
                            </span>
                          </td>
                          <td className="py-1 px-1.5 leading-tight">
                            {rec.duty_location === '-'
                              ? '-'
                              : t(`register.beats.${rec.duty_location}`, {
                                  defaultValue: rec.duty_location,
                                })}
                          </td>
                          <td className="py-1 px-1.5 whitespace-nowrap">
                            <span
                              className={`px-1 py-0.5 rounded text-[9.5px] font-semibold ${
                                rec.status_key === 'assigned'
                                  ? 'bg-emerald-50 text-emerald-900'
                                  : rec.status_key === 'rest'
                                    ? 'bg-blue-50 text-blue-900'
                                    : rec.status_key === 'leave'
                                      ? 'bg-amber-50 text-amber-900'
                                      : rec.status_key === 'outstation'
                                        ? 'bg-indigo-50 text-indigo-900'
                                        : 'bg-red-50 text-red-900'
                              }`}
                            >
                              {t(`history.statuses.${rec.status_key}`, rec.status_key)}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>

              {/* Pinned Bottom Summary Section */}
              {history.has_history && (
                <div
                  data-testid="history-summary-box"
                  className="px-3 py-2 border-t border-slate-300 bg-slate-50 shrink-0 grid grid-cols-2 gap-x-3 gap-y-1 text-[10.5px] text-slate-900"
                >
                  <div className="flex items-center justify-between">
                    <span>{t('history.totalDutyDays')}:</span>
                    <strong data-testid="summary-duty-days">{history.summary.total_duty_days}</strong>
                  </div>
                  <div className="flex items-center justify-between">
                    <span>{t('history.restDays')}:</span>
                    <strong data-testid="summary-rest-days">{history.summary.rest_days}</strong>
                  </div>
                  <div className="flex items-center justify-between">
                    <span>{t('history.leaveDays')}:</span>
                    <strong data-testid="summary-leave-days">{history.summary.leave_days}</strong>
                  </div>
                  {(history.summary.night_shifts > 0 ||
                    history.summary.morning_shifts > 0 ||
                    history.summary.evening_shifts > 0) && (
                    <div className="flex items-center gap-1 text-[9.5px] text-slate-700">
                      <Clock className="w-3 h-3 shrink-0" />
                      <span>
                        {t('history.nightShifts')}: <b>{history.summary.night_shifts}</b> •{' '}
                        {t('history.morningShifts')}: <b>{history.summary.morning_shifts}</b> •{' '}
                        {t('history.eveningShifts')}: <b>{history.summary.evening_shifts}</b>
                      </span>
                    </div>
                  )}
                  {history.summary.sick_days > 0 && (
                    <div className="flex items-center justify-between">
                      <span>{t('history.sickDays')}:</span>
                      <strong>{history.summary.sick_days}</strong>
                    </div>
                  )}
                  {history.summary.outstation_days > 0 && (
                    <div className="flex items-center justify-between">
                      <span>{t('history.outstationDays')}:</span>
                      <strong>{history.summary.outstation_days}</strong>
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      )}
    </>,
    document.body,
  );
}
