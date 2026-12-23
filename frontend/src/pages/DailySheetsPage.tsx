import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { Calendar, FilePlus2, FolderOpen, Building2 } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { api, ApiError } from '../services/api';
import type { DailySheetSummary, PostBrief, SheetLookupResult } from '../types/api';

function todayIso(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function DailySheetsPage() {
  const { t } = useTranslation();
  const { hasPermission } = useAuth();
  const navigate = useNavigate();

  const [posts, setPosts] = useState<PostBrief[]>([]);
  const [selectedPostId, setSelectedPostId] = useState('');
  const [selectedDate, setSelectedDate] = useState(todayIso());
  const [lookup, setLookup] = useState<SheetLookupResult | null>(null);
  const [checking, setChecking] = useState(false);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState('');
  const [recentSheets, setRecentSheets] = useState<DailySheetSummary[]>([]);

  useEffect(() => {
    api
      .listPosts(true)
      .then((list) => {
        setPosts(list);
        if (list.length > 0) {
          setSelectedPostId(list[0].id);
        }
      })
      .catch(() => setPosts([]));
  }, []);

  useEffect(() => {
    if (!selectedPostId || !selectedDate) return;
    let active = true;
    setChecking(true);
    setError('');
    Promise.all([
      api.lookupSheet(selectedPostId, selectedDate),
      api.listSheets({ post_id: selectedPostId, limit: 15 }),
    ])
      .then(([lk, recent]) => {
        if (!active) return;
        setLookup(lk);
        setRecentSheets(recent);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Failed to check sheet status');
      })
      .finally(() => {
        if (active) setChecking(false);
      });
    return () => {
      active = false;
    };
  }, [selectedPostId, selectedDate]);

  const handleCreateSheet = async () => {
    if (!selectedPostId || !selectedDate) return;
    setCreating(true);
    setError('');
    try {
      const sheet = await api.createSheet(selectedPostId, selectedDate);
      navigate(`/sheets/${sheet.id}`);
    } catch (err) {
      if (
        err instanceof ApiError &&
        err.status === 409 &&
        typeof err.detail === 'object' &&
        err.detail !== null &&
        'existing_sheet_id' in err.detail
      ) {
        const existingId = String((err.detail as { existing_sheet_id: string }).existing_sheet_id);
        navigate(`/sheets/${existingId}`);
        return;
      }
      setError(err instanceof Error ? err.message : 'Unable to create sheet');
    } finally {
      setCreating(false);
    }
  };

  const canCreate = hasPermission('sheets.create');

  return (
    <div className="max-w-5xl mx-auto space-y-5">
      <div className="bg-white border border-slate-300 rounded p-5 shadow-xs space-y-4">
        <div>
          <h1 className="text-lg font-bold text-[#123B66]">{t('daily.title')}</h1>
          <p className="text-xs text-slate-600 mt-0.5">{t('daily.subtitle')}</p>
        </div>

        {error && (
          <div className="p-2.5 bg-red-50 border border-red-300 rounded text-xs text-red-800">
            {error}
          </div>
        )}

        {posts.length === 0 ? (
          <div className="p-4 bg-amber-50 border border-amber-300 rounded text-xs text-amber-900">
            {t('daily.noPostAssigned')}
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
            <div>
              <label className="flex items-center gap-1.5 text-xs font-semibold text-slate-800 mb-1">
                <Building2 className="w-3.5 h-3.5 text-[#123B66]" />
                <span>{t('daily.selectPost')}</span>
              </label>
              <select
                value={selectedPostId}
                onChange={(e) => setSelectedPostId(e.target.value)}
                data-testid="daily-post-select"
                className="w-full px-3 py-2 border border-slate-400 rounded text-sm bg-white focus:outline-none focus:border-[#123B66]"
              >
                {posts.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.code} — {p.name} ({p.office_designation})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="flex items-center gap-1.5 text-xs font-semibold text-slate-800 mb-1">
                <Calendar className="w-3.5 h-3.5 text-[#123B66]" />
                <span>{t('daily.selectDate')}</span>
              </label>
              <input
                type="date"
                value={selectedDate}
                onChange={(e) => setSelectedDate(e.target.value)}
                data-testid="daily-date-input"
                className="w-full px-3 py-2 border border-slate-400 rounded text-sm bg-white focus:outline-none focus:border-[#123B66]"
              />
            </div>

            <div>
              <div className="text-xs font-semibold text-slate-800 mb-1">{t('daily.computedDay')}</div>
              <div
                data-testid="daily-computed-day"
                className="px-3 py-2 border border-slate-300 bg-slate-50 rounded text-sm font-bold text-[#123B66]"
              >
                {lookup ? t(`register.weekdays.${lookup.day_name}`, lookup.day_name) : '—'}
              </div>
            </div>
          </div>
        )}

        {posts.length > 0 && (
          <div className="pt-2 border-t border-slate-200 flex flex-wrap items-center justify-between gap-3">
            {checking ? (
              <span className="text-xs text-slate-600">{t('daily.checkSheet')}</span>
            ) : lookup?.exists && lookup.sheet_id ? (
              <>
                <div className="flex items-center gap-2 text-xs">
                  <span className="font-semibold text-slate-800">{t('daily.existingFound')}</span>
                  <span className="px-2 py-0.5 rounded bg-blue-100 text-blue-900 font-bold uppercase text-[11px]">
                    {t(`status.${lookup.status || 'draft'}`)}
                  </span>
                </div>
                <button
                  type="button"
                  data-testid="open-existing-sheet-btn"
                  onClick={() => navigate(`/sheets/${lookup.sheet_id}`)}
                  className="inline-flex items-center gap-1.5 px-4 py-2 bg-[#123B66] hover:bg-[#0B1F36] text-white text-xs font-semibold rounded cursor-pointer"
                >
                  <FolderOpen className="w-4 h-4" />
                  <span>{t('daily.openExisting')}</span>
                </button>
              </>
            ) : (
              <>
                <div className="text-xs text-slate-600">
                  {selectedDate} • {lookup ? t(`register.weekdays.${lookup.day_name}`, lookup.day_name) : ''}
                </div>
                {canCreate && (
                  <button
                    type="button"
                    disabled={creating || !selectedPostId || !selectedDate}
                    data-testid="create-new-sheet-btn"
                    onClick={() => void handleCreateSheet()}
                    className="inline-flex items-center gap-1.5 px-4 py-2 bg-[#C62828] hover:bg-[#9E1C1C] text-white text-xs font-semibold rounded cursor-pointer disabled:opacity-60"
                  >
                    <FilePlus2 className="w-4 h-4" />
                    <span>{creating ? t('daily.creating') : t('daily.createNew')}</span>
                  </button>
                )}
              </>
            )}
          </div>
        )}
      </div>

      <div className="bg-white border border-slate-300 rounded p-5 shadow-xs space-y-3">
        <h2 className="text-sm font-bold text-[#123B66]">{t('daily.recentSheetsTitle')}</h2>
        {recentSheets.length === 0 ? (
          <p className="text-xs text-slate-500">{t('daily.noSheets')}</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse border border-slate-300">
              <thead>
                <tr className="bg-slate-100 text-slate-800">
                  <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('past.columns.date')}</th>
                  <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('past.columns.day')}</th>
                  <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('past.columns.post')}</th>
                  <th className="border border-slate-300 px-2.5 py-1.5 text-center">{t('past.columns.status')}</th>
                  <th className="border border-slate-300 px-2.5 py-1.5 text-left">{t('past.columns.createdBy')}</th>
                  <th className="border border-slate-300 px-2.5 py-1.5 text-center">{t('past.columns.actions')}</th>
                </tr>
              </thead>
              <tbody>
                {recentSheets.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50">
                    <td className="border border-slate-300 px-2.5 py-1.5 font-semibold">{s.duty_date}</td>
                    <td className="border border-slate-300 px-2.5 py-1.5">
                      {t(`register.weekdays.${s.day_name}`, s.day_name)}
                    </td>
                    <td className="border border-slate-300 px-2.5 py-1.5">
                      <span>
                        {s.post_code} — {s.post_name}
                      </span>
                      {s.is_demo_data && (
                        <span className="ml-1.5 px-1.5 py-0.5 rounded bg-amber-100 border border-amber-300 text-amber-900 font-bold text-[9.5px] uppercase">
                          {t('history.demoData')}
                        </span>
                      )}
                    </td>
                    <td className="border border-slate-300 px-2.5 py-1.5 text-center">
                      <span
                        className={`px-2 py-0.5 rounded font-semibold uppercase text-[10px] ${
                          s.status === 'submitted'
                            ? 'bg-emerald-100 text-emerald-900'
                            : s.status === 'revised'
                              ? 'bg-amber-100 text-amber-900'
                              : 'bg-slate-200 text-slate-800'
                        }`}
                      >
                        {t(`status.${s.status}`)}
                      </span>
                    </td>
                    <td className="border border-slate-300 px-2.5 py-1.5">{s.created_by_name}</td>
                    <td className="border border-slate-300 px-2.5 py-1.5 text-center">
                      <button
                        type="button"
                        onClick={() => navigate(`/sheets/${s.id}`)}
                        className="px-2.5 py-1 bg-[#123B66] hover:bg-[#0B1F36] text-white rounded text-[11px] font-medium cursor-pointer"
                      >
                        {t('past.viewSheet')}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
