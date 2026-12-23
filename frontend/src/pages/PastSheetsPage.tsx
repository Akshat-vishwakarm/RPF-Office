import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { Eye, FileSpreadsheet, FileText, Info, RotateCcw, Search } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';
import type { DailySheet, DailySheetSummary, PostBrief } from '../types/api';

export function PastSheetsPage() {
  const { t, i18n } = useTranslation();
  const { hasPermission } = useAuth();
  const navigate = useNavigate();

  const [sheets, setSheets] = useState<DailySheetSummary[]>([]);
  const [posts, setPosts] = useState<PostBrief[]>([]);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState('');
  const [postId, setPostId] = useState('');
  const [status, setStatus] = useState('');
  const [month, setMonth] = useState('');
  const [year, setYear] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const [detailSheet, setDetailSheet] = useState<DailySheet | null>(null);
  const lang = (i18n.language || 'en').slice(0, 2);

  useEffect(() => {
    api.listPosts(false).then(setPosts).catch(() => setPosts([]));
  }, []);

  const loadSheets = () => {
    setLoading(true);
    api
      .listSheets({
        search: search.trim() || undefined,
        post_id: postId || undefined,
        status: status || undefined,
        month: month || undefined,
        year: year || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      })
      .then(setSheets)
      .catch(() => setSheets([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadSheets();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [postId, status, month, year, dateFrom, dateTo]);

  const handleReset = () => {
    setSearch('');
    setPostId('');
    setStatus('');
    setMonth('');
    setYear('');
    setDateFrom('');
    setDateTo('');
  };

  const openDetails = async (sheetId: string) => {
    try {
      const full = await api.getSheet(sheetId);
      setDetailSheet(full);
    } catch {
      setDetailSheet(null);
    }
  };

  return (
    <div className="max-w-[1440px] mx-auto space-y-4">
      <div className="bg-white border border-slate-300 rounded p-4 shadow-xs space-y-3">
        <div>
          <h1 className="text-lg font-bold text-[#123B66]">{t('past.title')}</h1>
          <p className="text-xs text-slate-600">{t('past.subtitle')}</p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-2 items-end">
          <div className="lg:col-span-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-2.5" />
              <input
                type="text"
                value={search}
                placeholder={t('past.searchPlaceholder')}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') loadSheets();
                }}
                className="w-full pl-8 pr-2.5 py-1.5 border border-slate-400 rounded text-xs"
              />
            </div>
          </div>

          <div>
            <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">
              {t('past.filterPost')}
            </label>
            <select
              value={postId}
              onChange={(e) => setPostId(e.target.value)}
              className="w-full px-2 py-1.5 border border-slate-400 rounded text-xs bg-white"
            >
              <option value="">{t('past.allPosts')}</option>
              {posts.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.code} — {p.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">
              {t('past.filterStatus')}
            </label>
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="w-full px-2 py-1.5 border border-slate-400 rounded text-xs bg-white"
            >
              <option value="">{t('past.allStatuses')}</option>
              <option value="draft">{t('status.draft')}</option>
              <option value="submitted">{t('status.submitted')}</option>
              <option value="revised">{t('status.revised')}</option>
            </select>
          </div>

          <div>
            <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">
              {t('past.filterMonth')}
            </label>
            <select
              value={month}
              onChange={(e) => setMonth(e.target.value)}
              className="w-full px-2 py-1.5 border border-slate-400 rounded text-xs bg-white"
            >
              <option value="">{t('past.allMonths')}</option>
              {Array.from({ length: 12 }).map((_, i) => (
                <option key={i + 1} value={String(i + 1)}>
                  {String(i + 1).padStart(2, '0')}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[10px] font-semibold text-slate-600 mb-0.5">
              {t('past.filterYear')}
            </label>
            <input
              type="number"
              min={2020}
              max={2040}
              value={year}
              placeholder="2026"
              onChange={(e) => setYear(e.target.value)}
              className="w-full px-2 py-1.5 border border-slate-400 rounded text-xs"
            />
          </div>

          <div className="flex gap-1">
            <button
              type="button"
              onClick={loadSheets}
              className="flex-1 px-2.5 py-1.5 bg-[#123B66] text-white rounded text-xs font-semibold cursor-pointer"
            >
              <Search className="w-3.5 h-3.5 inline" />
            </button>
            <button
              type="button"
              onClick={handleReset}
              title={t('past.resetFilters')}
              className="px-2.5 py-1.5 border border-slate-400 rounded text-xs hover:bg-slate-100 cursor-pointer"
            >
              <RotateCcw className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 items-center text-xs">
          <label className="text-[11px] font-semibold text-slate-700">{t('past.dateFrom')}:</label>
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="px-2 py-1 border border-slate-400 rounded text-xs"
          />
          <label className="text-[11px] font-semibold text-slate-700">{t('past.dateTo')}:</label>
          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="px-2 py-1 border border-slate-400 rounded text-xs"
          />
        </div>
      </div>

      <div className="bg-white border border-slate-300 rounded shadow-xs overflow-x-auto">
        <table className="w-full text-xs border-collapse">
          <thead>
            <tr className="bg-[#123B66] text-white">
              <th className="border border-slate-300 px-2.5 py-2 text-left">{t('past.columns.date')}</th>
              <th className="border border-slate-300 px-2.5 py-2 text-left">{t('past.columns.day')}</th>
              <th className="border border-slate-300 px-2.5 py-2 text-left">{t('past.columns.post')}</th>
              <th className="border border-slate-300 px-2.5 py-2 text-left">{t('past.columns.createdBy')}</th>
              <th className="border border-slate-300 px-2.5 py-2 text-left">{t('past.columns.submittedBy')}</th>
              <th className="border border-slate-300 px-2.5 py-2 text-left">{t('past.columns.submittedAt')}</th>
              <th className="border border-slate-300 px-2.5 py-2 text-center">{t('past.columns.status')}</th>
              <th className="border border-slate-300 px-2.5 py-2 text-center">{t('past.columns.excel')}</th>
              <th className="border border-slate-300 px-2.5 py-2 text-center">{t('past.columns.actions')}</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={9} className="p-6 text-center text-slate-500">
                  Loading...
                </td>
              </tr>
            ) : sheets.length === 0 ? (
              <tr>
                <td colSpan={9} className="p-6 text-center text-slate-500">
                  {t('daily.noSheets')}
                </td>
              </tr>
            ) : (
              sheets.map((s) => (
                <tr key={s.id} className="hover:bg-slate-50">
                  <td className="border border-slate-300 px-2.5 py-1.5 font-semibold">{s.duty_date}</td>
                  <td className="border border-slate-300 px-2.5 py-1.5">
                    {t(`register.weekdays.${s.day_name}`, s.day_name)}
                  </td>
                  <td className="border border-slate-300 px-2.5 py-1.5 font-medium">
                    <span>
                      {s.post_code} — {s.post_name}
                    </span>
                    {s.is_demo_data && (
                      <span className="ml-1.5 px-1.5 py-0.5 rounded bg-amber-100 border border-amber-300 text-amber-900 font-bold text-[9.5px] uppercase">
                        {t('history.demoData')}
                      </span>
                    )}
                  </td>
                  <td className="border border-slate-300 px-2.5 py-1.5">{s.created_by_name}</td>
                  <td className="border border-slate-300 px-2.5 py-1.5">{s.submitted_by_name || '—'}</td>
                  <td className="border border-slate-300 px-2.5 py-1.5">
                    {s.submitted_at ? new Date(s.submitted_at).toLocaleString(lang) : '—'}
                  </td>
                  <td className="border border-slate-300 px-2.5 py-1.5 text-center">
                    <span
                      className={`px-2 py-0.5 rounded font-bold uppercase text-[10px] ${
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
                  <td className="border border-slate-300 px-2.5 py-1.5 text-center">
                    {s.excel_status === 'generated' ? (
                      <span className="text-emerald-800 font-semibold">{t('past.excelReady')}</span>
                    ) : s.excel_status === 'failed' ? (
                      <span className="text-red-700 font-semibold">{t('past.excelFailed')}</span>
                    ) : (
                      <span className="text-slate-500">{t('past.excelNone')}</span>
                    )}
                  </td>
                  <td className="border border-slate-300 px-2 py-1.5">
                    <div className="flex flex-wrap items-center justify-center gap-1">
                      <button
                        type="button"
                        onClick={() => navigate(`/sheets/${s.id}`)}
                        className="inline-flex items-center gap-1 px-2 py-1 bg-[#123B66] text-white rounded text-[11px] cursor-pointer"
                      >
                        <Eye className="w-3 h-3" />
                        <span>{t('past.viewSheet')}</span>
                      </button>
                      {hasPermission('sheets.export') && (
                        <>
                          <a
                            href={api.excelDownloadUrl(s.id, lang)}
                            className="inline-flex items-center gap-1 px-2 py-1 bg-emerald-700 text-white rounded text-[11px]"
                          >
                            <FileSpreadsheet className="w-3 h-3" />
                            <span>{t('past.downloadExcel')}</span>
                          </a>
                          <a
                            href={api.pdfDownloadUrl(s.id, lang)}
                            className="inline-flex items-center gap-1 px-2 py-1 border border-slate-400 bg-white text-slate-800 rounded text-[11px]"
                          >
                            <FileText className="w-3 h-3" />
                            <span>{t('past.downloadPdf')}</span>
                          </a>
                        </>
                      )}
                      <button
                        type="button"
                        onClick={() => void openDetails(s.id)}
                        className="inline-flex items-center gap-1 px-2 py-1 border border-slate-300 bg-slate-50 hover:bg-slate-100 rounded text-[11px] cursor-pointer"
                      >
                        <Info className="w-3 h-3" />
                        <span>{t('past.submissionDetails')}</span>
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {detailSheet && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white border border-slate-400 rounded shadow-xl max-w-2xl w-full p-5 space-y-4 max-h-[85vh] overflow-auto">
            <div className="flex items-center justify-between border-b border-slate-200 pb-2">
              <h2 className="text-base font-bold text-[#123B66]">{t('editor.detailsModalTitle')}</h2>
              <button
                type="button"
                onClick={() => setDetailSheet(null)}
                className="text-xs px-2.5 py-1 border border-slate-300 rounded cursor-pointer"
              >
                {t('editor.cancel')}
              </button>
            </div>
            <div className="grid grid-cols-2 gap-2 text-xs bg-slate-50 p-3 rounded border border-slate-200">
              <div>
                <span className="font-semibold">{t('past.columns.post')}:</span> {detailSheet.post_code} ({detailSheet.post_name})
              </div>
              <div>
                <span className="font-semibold">{t('past.columns.date')}:</span> {detailSheet.duty_date}
              </div>
              <div>
                <span className="font-semibold">{t('past.columns.createdBy')}:</span> {detailSheet.created_by_name}
              </div>
              <div>
                <span className="font-semibold">{t('past.columns.submittedBy')}:</span>{' '}
                {detailSheet.submitted_by_name || '—'}
              </div>
              <div>
                <span className="font-semibold">{t('past.columns.submittedAt')}:</span>{' '}
                {detailSheet.submitted_at ? new Date(detailSheet.submitted_at).toLocaleString(lang) : '—'}
              </div>
              <div>
                <span className="font-semibold">{t('past.columns.excel')}:</span>{' '}
                {detailSheet.excel_filename || '—'} ({detailSheet.excel_status})
              </div>
            </div>
            <div>
              <h3 className="text-xs font-bold uppercase text-slate-800 mb-2">
                {t('editor.revisionHistory')}
              </h3>
              {detailSheet.revisions.length === 0 ? (
                <p className="text-xs text-slate-500">{t('editor.noRevisions')}</p>
              ) : (
                <div className="space-y-2">
                  {detailSheet.revisions.map((rev) => (
                    <div key={rev.id} className="p-2.5 border border-slate-300 rounded text-xs">
                      <div className="flex justify-between font-bold text-[#123B66]">
                        <span>Revision #{rev.revision_no}</span>
                        <span>{new Date(rev.created_at).toLocaleString(lang)}</span>
                      </div>
                      <div className="mt-0.5">
                        <span className="font-semibold">Actor:</span> {rev.actor_username}
                      </div>
                      <div>
                        <span className="font-semibold">Reason:</span> {rev.reason}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
