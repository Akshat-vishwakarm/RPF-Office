import { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Eye,
  FileSpreadsheet,
  FileText,
  History,
  Printer,
  RefreshCw,
  Save,
  Send,
  ShieldAlert,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { api, ApiError, type SheetSavePayload } from '../services/api';
import type { DailySheet, PostBrief } from '../types/api';
import { evaluateClientReconciliation, RegisterSheetGrid } from '../components/RegisterSheetGrid';

function buildPayload(sheet: DailySheet): SheetSavePayload {
  return {
    version: sheet.version,
    header_title: sheet.header_title,
    office_designation: sheet.office_designation,
    night_shift_label: sheet.night_shift_label,
    night_shift_date_label: sheet.night_shift_date_label,
    morning_shift_label: sheet.morning_shift_label,
    evening_shift_label: sheet.evening_shift_label,
    duty_entries: sheet.duty_entries,
    rest_entries: sheet.rest_entries,
    leave_entries: sheet.leave_entries,
    sick_entries: sheet.sick_entries,
    strength_entries: sheet.strength_entries,
  };
}

export function SheetEditorPage() {
  const { sheetId } = useParams<{ sheetId: string }>();
  const navigate = useNavigate();
  const { t, i18n } = useTranslation();
  const { hasPermission } = useAuth();

  const [sheet, setSheet] = useState<DailySheet | null>(null);
  const [posts, setPosts] = useState<PostBrief[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [calculating, setCalculating] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [retryingExcel, setRetryingExcel] = useState(false);
  const [revising, setRevising] = useState(false);

  const [dirty, setDirty] = useState(false);
  const [bannerMsg, setBannerMsg] = useState<{ kind: 'success' | 'error'; text: string } | null>(null);

  const [showPreviewModal, setShowPreviewModal] = useState(false);
  const [showSubmitConfirm, setShowSubmitConfirm] = useState(false);
  const [showReviseModal, setShowReviseModal] = useState(false);
  const [showHistoryModal, setShowHistoryModal] = useState(false);
  const [revisionMode, setRevisionMode] = useState(false);
  const [reviseReason, setReviseReason] = useState('');

  const lang = (i18n.language || 'en').slice(0, 2) as 'en' | 'hi' | 'mr';

  useEffect(() => {
    api.listPosts(true).then(setPosts).catch(() => setPosts([]));
  }, []);

  useEffect(() => {
    if (!sheetId) return;
    let active = true;
    setLoading(true);
    setBannerMsg(null);
    setRevisionMode(false);
    setDirty(false);
    api
      .getSheet(sheetId)
      .then((data) => {
        if (active) setSheet(data);
      })
      .catch((err) => {
        if (active) {
          setBannerMsg({
            kind: 'error',
            text: err instanceof Error ? err.message : 'Unable to load duty register.',
          });
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [sheetId]);

  const liveReconciliation = useMemo(() => {
    if (!sheet) return { has_warning: false, warnings: [] };
    return evaluateClientReconciliation(sheet.strength_entries);
  }, [sheet]);

  const isDraftEditable =
    sheet?.status === 'draft' && hasPermission('sheets.edit_draft');
  const canEnterRevisionMode =
    sheet !== null && sheet.status !== 'draft' && hasPermission('sheets.revise');
  const gridEditable = Boolean(isDraftEditable || revisionMode);

  const handleChangeSheet = (updater: (prev: DailySheet) => DailySheet) => {
    setSheet((prev) => (prev ? updater(prev) : prev));
    setDirty(true);
  };

  const handleSwitchTarget = async (targetPostId: string, targetDate: string) => {
    try {
      const lk = await api.lookupSheet(targetPostId, targetDate);
      if (lk.exists && lk.sheet_id) {
        navigate(`/sheets/${lk.sheet_id}`);
        return;
      }
      if (hasPermission('sheets.create')) {
        const created = await api.createSheet(targetPostId, targetDate);
        navigate(`/sheets/${created.id}`);
      } else {
        navigate('/');
      }
    } catch (err) {
      setBannerMsg({ kind: 'error', text: err instanceof Error ? err.message : 'Switch failed' });
    }
  };

  const handleSaveDraft = async () => {
    if (!sheet) return;
    setSaving(true);
    setBannerMsg(null);
    try {
      const updated = await api.saveDraft(sheet.id, buildPayload(sheet));
      setSheet(updated);
      setDirty(false);
      setBannerMsg({ kind: 'success', text: t('editor.savedToast') });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setBannerMsg({ kind: 'error', text: t('editor.versionConflict') });
      } else {
        setBannerMsg({ kind: 'error', text: err instanceof Error ? err.message : 'Save failed' });
      }
    } finally {
      setSaving(false);
    }
  };

  const handleCalculateTotals = async () => {
    if (!sheet) return;
    setCalculating(true);
    try {
      const res = await api.calculateStrength(sheet.id, sheet.strength_entries);
      setSheet((prev) =>
        prev
          ? {
              ...prev,
              strength_entries: res.strength_entries,
              reconciliation: res.reconciliation,
              reconciliation_warning: res.reconciliation.has_warning,
            }
          : prev,
      );
      setDirty(true);
    } catch (err) {
      setBannerMsg({ kind: 'error', text: err instanceof Error ? err.message : 'Calculation failed' });
    } finally {
      setCalculating(false);
    }
  };

  const handleConfirmSubmit = async () => {
    if (!sheet) return;
    setSubmitting(true);
    setBannerMsg(null);
    try {
      const updated = await api.submitSheet(sheet.id, lang, buildPayload(sheet));
      setSheet(updated);
      setDirty(false);
      setShowSubmitConfirm(false);
      setBannerMsg({ kind: 'success', text: t('editor.submittedToast') });
    } catch (err) {
      setBannerMsg({ kind: 'error', text: err instanceof Error ? err.message : 'Submission failed' });
    } finally {
      setSubmitting(false);
    }
  };

  const handleRetryExcel = async () => {
    if (!sheet) return;
    setRetryingExcel(true);
    setBannerMsg(null);
    try {
      const updated = await api.retryExcel(sheet.id, lang);
      setSheet(updated);
    } catch (err) {
      setBannerMsg({ kind: 'error', text: err instanceof Error ? err.message : 'Retry failed' });
    } finally {
      setRetryingExcel(false);
    }
  };

  const handleCommitRevision = async () => {
    if (!sheet || reviseReason.trim().length < 5) return;
    setRevising(true);
    setBannerMsg(null);
    try {
      const updated = await api.reviseSheet(sheet.id, reviseReason.trim(), lang, buildPayload(sheet));
      setSheet(updated);
      setDirty(false);
      setRevisionMode(false);
      setShowReviseModal(false);
      setReviseReason('');
      setBannerMsg({ kind: 'success', text: t('editor.revisedToast') });
    } catch (err) {
      setBannerMsg({ kind: 'error', text: err instanceof Error ? err.message : 'Revision failed' });
    } finally {
      setRevising(false);
    }
  };

  if (loading) {
    return (
      <div className="p-8 text-center text-sm text-slate-600 bg-white border border-slate-300 rounded">
        Loading digital duty deployment register...
      </div>
    );
  }

  if (!sheet) {
    return (
      <div className="p-6 bg-white border border-red-300 rounded text-sm text-red-800">
        {bannerMsg?.text || 'Sheet not found'}
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {/* Top Toolbar Above Register (Hidden when Printing) */}
      <div className="no-print bg-white border border-slate-300 rounded p-2.5 shadow-xs space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => navigate('/')}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 border border-slate-300 rounded text-xs font-medium hover:bg-slate-100 cursor-pointer"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>{t('editor.backToSheets')}</span>
            </button>

            <select
              value={sheet.post_id}
              aria-label={t('daily.selectPost')}
              onChange={(e) => void handleSwitchTarget(e.target.value, sheet.duty_date)}
              className="px-2 py-1.5 border border-slate-400 rounded text-xs font-semibold bg-white"
            >
              {posts.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.code} — {p.name}
                </option>
              ))}
            </select>

            <input
              type="date"
              value={sheet.duty_date}
              aria-label={t('daily.selectDate')}
              onChange={(e) => {
                if (e.target.value) void handleSwitchTarget(sheet.post_id, e.target.value);
              }}
              className="px-2 py-1.5 border border-slate-400 rounded text-xs font-semibold bg-white"
            />

            <span
              data-testid="sheet-status-badge"
              className={`px-2 py-1 rounded text-[11px] font-bold uppercase ${
                sheet.status === 'submitted'
                  ? 'bg-emerald-100 text-emerald-900 border border-emerald-300'
                  : sheet.status === 'revised'
                    ? 'bg-amber-100 text-amber-900 border border-amber-300'
                    : 'bg-slate-200 text-slate-900 border border-slate-300'
              }`}
            >
              {t(`status.${sheet.status}`)} (v{sheet.version})
            </span>

            {dirty && (
              <span className="text-[11px] font-semibold text-amber-700">
                • {t('editor.unsavedWarning')}
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {isDraftEditable && (
              <button
                type="button"
                disabled={saving}
                data-testid="save-draft-btn"
                onClick={() => void handleSaveDraft()}
                className="inline-flex items-center gap-1 px-3 py-1.5 bg-[#123B66] hover:bg-[#0B1F36] text-white text-xs font-semibold rounded cursor-pointer disabled:opacity-60"
              >
                <Save className="w-3.5 h-3.5" />
                <span>{saving ? t('editor.saving') : t('editor.saveDraft')}</span>
              </button>
            )}

            <button
              type="button"
              data-testid="preview-sheet-btn"
              onClick={() => setShowPreviewModal(true)}
              className="inline-flex items-center gap-1 px-3 py-1.5 border border-slate-400 bg-white hover:bg-slate-50 text-slate-900 text-xs font-semibold rounded cursor-pointer"
            >
              <Eye className="w-3.5 h-3.5" />
              <span>{t('editor.preview')}</span>
            </button>

            {sheet.status === 'draft' && hasPermission('sheets.submit') && (
              <button
                type="button"
                data-testid="submit-sheet-btn"
                onClick={() => setShowSubmitConfirm(true)}
                className="inline-flex items-center gap-1 px-3 py-1.5 bg-[#C62828] hover:bg-[#9E1C1C] text-white text-xs font-semibold rounded cursor-pointer"
              >
                <Send className="w-3.5 h-3.5" />
                <span>{t('editor.submitSheet')}</span>
              </button>
            )}

            {canEnterRevisionMode && !revisionMode && (
              <button
                type="button"
                data-testid="enable-revise-btn"
                onClick={() => setRevisionMode(true)}
                className="inline-flex items-center gap-1 px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold rounded cursor-pointer"
              >
                <ShieldAlert className="w-3.5 h-3.5" />
                <span>{t('editor.reviseSheet')}</span>
              </button>
            )}

            {revisionMode && (
              <>
                <button
                  type="button"
                  data-testid="commit-revise-btn"
                  onClick={() => setShowReviseModal(true)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 bg-[#C62828] hover:bg-[#9E1C1C] text-white text-xs font-semibold rounded cursor-pointer"
                >
                  <Save className="w-3.5 h-3.5" />
                  <span>{t('editor.reviseSheet')}</span>
                </button>
                <button
                  type="button"
                  onClick={() => setRevisionMode(false)}
                  className="px-2.5 py-1.5 border border-slate-400 rounded text-xs font-medium bg-white hover:bg-slate-100 cursor-pointer"
                >
                  {t('editor.cancel')}
                </button>
              </>
            )}

            {hasPermission('sheets.export') && (
              <>
                <a
                  href={api.excelDownloadUrl(sheet.id, lang)}
                  data-testid="download-excel-btn"
                  className="inline-flex items-center gap-1 px-3 py-1.5 bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold rounded"
                >
                  <FileSpreadsheet className="w-3.5 h-3.5" />
                  <span>{t('editor.downloadExcel')}</span>
                </a>
                <a
                  href={api.pdfDownloadUrl(sheet.id, lang)}
                  data-testid="download-pdf-btn"
                  className="inline-flex items-center gap-1 px-3 py-1.5 border border-slate-500 bg-white hover:bg-slate-100 text-slate-900 text-xs font-semibold rounded"
                >
                  <FileText className="w-3.5 h-3.5" />
                  <span>{t('editor.downloadPdf')}</span>
                </a>
              </>
            )}

            <button
              type="button"
              onClick={() => window.print()}
              data-testid="print-sheet-btn"
              className="inline-flex items-center gap-1 px-3 py-1.5 border border-slate-500 bg-white hover:bg-slate-100 text-slate-900 text-xs font-semibold rounded cursor-pointer"
            >
              <Printer className="w-3.5 h-3.5" />
              <span>{t('editor.print')}</span>
            </button>

            <button
              type="button"
              onClick={() => setShowHistoryModal(true)}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 border border-slate-300 bg-slate-50 hover:bg-slate-100 text-slate-800 text-xs font-medium rounded cursor-pointer"
            >
              <History className="w-3.5 h-3.5" />
              <span>
                {t('editor.revisionHistory')} ({sheet.revisions.length})
              </span>
            </button>
          </div>
        </div>

        {sheet.status !== 'draft' && !revisionMode && (
          <div className="px-2.5 py-1.5 bg-blue-50 border border-blue-200 rounded text-xs text-blue-950">
            {t('editor.readOnlyBanner')}
          </div>
        )}

        {sheet.excel_status === 'failed' && (
          <div className="p-2.5 bg-red-50 border border-red-300 rounded text-xs text-red-900 flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className="font-bold">{t('editor.excelFailedBanner')}</span>{' '}
              <span>{sheet.excel_error}</span>
            </div>
            {hasPermission('sheets.submit') && (
              <button
                type="button"
                disabled={retryingExcel}
                onClick={() => void handleRetryExcel()}
                className="inline-flex items-center gap-1 px-3 py-1 bg-[#C62828] text-white rounded text-xs font-semibold cursor-pointer"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>{retryingExcel ? t('editor.retryingExcel') : t('editor.retryExcel')}</span>
              </button>
            )}
          </div>
        )}

        {bannerMsg && (
          <div
            data-testid="editor-banner"
            className={`px-3 py-2 rounded border text-xs flex items-center gap-2 ${
              bannerMsg.kind === 'success'
                ? 'bg-emerald-50 border-emerald-300 text-emerald-950'
                : 'bg-red-50 border-red-300 text-red-900'
            }`}
          >
            {bannerMsg.kind === 'success' ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-700 shrink-0" />
            ) : (
              <AlertCircle className="w-4 h-4 text-red-700 shrink-0" />
            )}
            <span>{bannerMsg.text}</span>
          </div>
        )}
      </div>

      {/* Main Editable Digital Register Replica */}
      <RegisterSheetGrid
        sheet={sheet}
        editable={gridEditable}
        reconciliation={liveReconciliation}
        calculating={calculating}
        onChangeSheet={handleChangeSheet}
        onCalculateTotals={handleCalculateTotals}
      />

      {/* Preview Modal */}
      {showPreviewModal && (
        <div className="no-print fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white border border-slate-400 rounded shadow-xl max-w-6xl w-full max-h-[90vh] flex flex-col">
            <div className="px-4 py-2.5 bg-[#123B66] text-white flex items-center justify-between">
              <h2 className="text-sm font-bold">{t('editor.previewModalTitle')}</h2>
              <button
                type="button"
                onClick={() => setShowPreviewModal(false)}
                className="text-xs px-2 py-1 bg-white/15 hover:bg-white/25 rounded cursor-pointer"
              >
                {t('editor.cancel')}
              </button>
            </div>
            <div className="p-4 overflow-auto">
              <RegisterSheetGrid
                sheet={sheet}
                editable={false}
                reconciliation={liveReconciliation}
                onChangeSheet={() => undefined}
              />
            </div>
            <div className="px-4 py-2.5 border-t border-slate-200 flex justify-end gap-2 bg-slate-50">
              <button
                type="button"
                onClick={() => setShowPreviewModal(false)}
                className="px-3 py-1.5 border border-slate-400 rounded text-xs font-medium bg-white cursor-pointer"
              >
                {t('editor.cancel')}
              </button>
              {sheet.status === 'draft' && hasPermission('sheets.submit') && (
                <button
                  type="button"
                  onClick={() => {
                    setShowPreviewModal(false);
                    setShowSubmitConfirm(true);
                  }}
                  className="px-4 py-1.5 bg-[#C62828] text-white rounded text-xs font-semibold cursor-pointer"
                >
                  {t('editor.submitSheet')}
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Submit Confirmation Modal */}
      {showSubmitConfirm && (
        <div className="no-print fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white border border-slate-400 rounded shadow-xl max-w-md w-full p-5 space-y-4">
            <h2 className="text-base font-bold text-[#123B66]">{t('editor.submitConfirmTitle')}</h2>
            <p className="text-xs text-slate-700 leading-relaxed">{t('editor.submitConfirmBody')}</p>
            {liveReconciliation.has_warning && (
              <div className="p-2.5 bg-amber-50 border border-amber-300 rounded text-xs text-amber-950">
                <div className="font-bold mb-1">{t('editor.reconciliationWarningTitle')}</div>
                <ul className="list-disc pl-4 space-y-0.5">
                  {liveReconciliation.warnings.map((w, i) => (
                    <li key={i}>{w}</li>
                  ))}
                </ul>
              </div>
            )}
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowSubmitConfirm(false)}
                className="px-3 py-1.5 border border-slate-400 rounded text-xs font-medium bg-white cursor-pointer"
              >
                {t('editor.cancel')}
              </button>
              <button
                type="button"
                disabled={submitting}
                data-testid="confirm-submit-btn"
                onClick={() => void handleConfirmSubmit()}
                className="px-4 py-1.5 bg-[#C62828] hover:bg-[#9E1C1C] text-white rounded text-xs font-semibold cursor-pointer disabled:opacity-60"
              >
                {submitting ? t('editor.submitting') : t('editor.confirmSubmit')}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Revise Confirmation Modal */}
      {showReviseModal && (
        <div className="no-print fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white border border-slate-400 rounded shadow-xl max-w-md w-full p-5 space-y-4">
            <h2 className="text-base font-bold text-[#123B66]">{t('editor.reviseModalTitle')}</h2>
            <p className="text-xs text-slate-700">{t('editor.reviseModalHint')}</p>
            <div>
              <label className="block text-xs font-semibold text-slate-800 mb-1">
                {t('editor.reviseReasonLabel')}
              </label>
              <textarea
                rows={3}
                value={reviseReason}
                onChange={(e) => setReviseReason(e.target.value)}
                placeholder={t('editor.reviseReasonPlaceholder')}
                className="w-full p-2 border border-slate-400 rounded text-xs focus:outline-none focus:border-[#123B66]"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowReviseModal(false)}
                className="px-3 py-1.5 border border-slate-400 rounded text-xs font-medium bg-white cursor-pointer"
              >
                {t('editor.cancel')}
              </button>
              <button
                type="button"
                disabled={revising || reviseReason.trim().length < 5}
                data-testid="confirm-revise-btn"
                onClick={() => void handleCommitRevision()}
                className="px-4 py-1.5 bg-[#C62828] text-white rounded text-xs font-semibold cursor-pointer disabled:opacity-50"
              >
                {revising ? t('editor.revising') : t('editor.reviseSheet')}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Submission & Revision History Modal */}
      {showHistoryModal && (
        <div className="no-print fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white border border-slate-400 rounded shadow-xl max-w-2xl w-full p-5 space-y-4 max-h-[85vh] overflow-auto">
            <div className="flex items-center justify-between border-b border-slate-200 pb-2">
              <h2 className="text-base font-bold text-[#123B66]">{t('editor.detailsModalTitle')}</h2>
              <button
                type="button"
                onClick={() => setShowHistoryModal(false)}
                className="text-xs px-2.5 py-1 border border-slate-300 rounded cursor-pointer"
              >
                {t('editor.cancel')}
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs bg-slate-50 p-3 rounded border border-slate-200">
              <div>
                <span className="font-semibold">{t('past.columns.post')}:</span> {sheet.post_code} ({sheet.post_name})
              </div>
              <div>
                <span className="font-semibold">{t('past.columns.date')}:</span> {sheet.duty_date}
              </div>
              <div>
                <span className="font-semibold">{t('past.columns.createdBy')}:</span> {sheet.created_by_name}
              </div>
              <div>
                <span className="font-semibold">{t('past.columns.submittedBy')}:</span>{' '}
                {sheet.submitted_by_name || '—'}
              </div>
              <div>
                <span className="font-semibold">{t('past.columns.submittedAt')}:</span>{' '}
                {sheet.submitted_at ? new Date(sheet.submitted_at).toLocaleString(lang) : '—'}
              </div>
              <div>
                <span className="font-semibold">{t('past.columns.excel')}:</span> {sheet.excel_filename || '—'} ({sheet.excel_status})
              </div>
            </div>
            <div>
              <h3 className="text-xs font-bold text-slate-800 uppercase mb-2">
                {t('editor.revisionHistory')}
              </h3>
              {sheet.revisions.length === 0 ? (
                <p className="text-xs text-slate-500">{t('editor.noRevisions')}</p>
              ) : (
                <div className="space-y-2">
                  {sheet.revisions.map((rev) => (
                    <div key={rev.id} className="p-2.5 border border-slate-300 rounded text-xs space-y-1">
                      <div className="flex justify-between font-bold text-[#123B66]">
                        <span>Revision #{rev.revision_no}</span>
                        <span>{new Date(rev.created_at).toLocaleString(lang)}</span>
                      </div>
                      <div>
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
