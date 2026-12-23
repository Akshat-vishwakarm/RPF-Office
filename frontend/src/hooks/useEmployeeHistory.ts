import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../services/api';
import type { StaffDutyHistory, StaffSuggestion } from '../types/api';

const RANK_PREFIX_RE = /^(?:ipf|si|asi|l\/ct|ct|hc)\b[\s.\-/:]*/i;

function extractLineAtCursor(text: string, selectionStart: number | null): {
  lineIndex: number;
  lineText: string;
  query: string;
  rankPrefix: string;
} {
  const lines = text.split('\n');
  let charCount = 0;
  let lineIndex = Math.max(0, lines.length - 1);
  if (selectionStart !== null) {
    for (let i = 0; i < lines.length; i++) {
      const end = charCount + lines[i].length;
      if (selectionStart <= end || i === lines.length - 1) {
        lineIndex = i;
        break;
      }
      charCount = end + 1;
    }
  }
  const lineText = lines[lineIndex] ?? '';
  const trimmed = lineText.trimStart();
  const rankMatch = trimmed.match(RANK_PREFIX_RE);
  const rankPrefix = rankMatch ? rankMatch[0].trim() : '';
  const query = trimmed.replace(RANK_PREFIX_RE, '').trim();
  return { lineIndex, lineText, query, rankPrefix };
}

function replaceActiveLineWithSuggestion(
  fullValue: string,
  selectionStart: number | null,
  suggestion: StaffSuggestion,
): string {
  const lines = fullValue.split('\n');
  const { lineIndex } = extractLineAtCursor(fullValue, selectionStart);
  const formatted = suggestion.rank
    ? `${suggestion.rank} ${suggestion.full_name}`
    : suggestion.full_name;
  lines[lineIndex] = formatted;
  return lines.join('\n');
}

export interface ActiveCellRef {
  key: string;
  el: HTMLTextAreaElement;
  value: string;
  applyValue: (nextVal: string) => void;
}

export function useEmployeeHistory(postId: string, dutyDate: string, editable: boolean) {
  const [activeCell, setActiveCell] = useState<ActiveCellRef | null>(null);
  const [suggestions, setSuggestions] = useState<StaffSuggestion[]>([]);
  const [highlightIdx, setHighlightIdx] = useState(0);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [lastSearchedQuery, setLastSearchedQuery] = useState('');

  const [history, setHistory] = useState<StaffDutyHistory | null>(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [showHistory, setShowHistory] = useState(false);

  const searchCacheRef = useRef<Map<string, StaffSuggestion[]>>(new Map());
  const historyCacheRef = useRef<Map<string, StaffDutyHistory>>(new Map());
  const selectedIdByCellRef = useRef<Map<string, string>>(new Map());
  const debounceTimerRef = useRef<number | null>(null);

  const suggestionPanelRef = useRef<HTMLDivElement | null>(null);
  const historyPanelRef = useRef<HTMLDivElement | null>(null);

  const clearDebounce = () => {
    if (debounceTimerRef.current !== null) {
      window.clearTimeout(debounceTimerRef.current);
      debounceTimerRef.current = null;
    }
  };

  const closeAll = useCallback(() => {
    clearDebounce();
    setShowSuggestions(false);
    setShowHistory(false);
  }, []);

  // Re-fetch open history automatically if dutyDate changes while a cell stays open
  useEffect(() => {
    if (!showHistory || !history) return;
    const empId = history.employee_id;
    const empName = history.employee_name;
    let active = true;
    const cacheKey = `${empId || `name:${empName.toLowerCase()}`}::${postId}::${dutyDate}`;
    const cached = historyCacheRef.current.get(cacheKey);
    if (cached) {
      setHistory(cached);
      return;
    }
    setHistoryLoading(true);
    const req = empId
      ? api.getStaffDutyHistory(empId, dutyDate, 7)
      : api.getDutyHistoryByName(empName, dutyDate, postId, 7);
    req
      .then((res) => {
        if (!active) return;
        historyCacheRef.current.set(cacheKey, res);
        setHistory(res);
      })
      .finally(() => {
        if (active) setHistoryLoading(false);
      });
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dutyDate, postId]);

  // Close on Escape globally or outside click
  useEffect(() => {
    const onMouseDown = (e: MouseEvent) => {
      const target = e.target as HTMLElement | null;
      if (!target) return;
      if (target.closest?.('[data-rpf-popover="true"]')) return;
      if (target.closest?.('[aria-label="Language switcher"]')) return;
      if (activeCell?.el && activeCell.el.contains(target)) return;
      if (suggestionPanelRef.current && suggestionPanelRef.current.contains(target)) return;
      if (historyPanelRef.current && historyPanelRef.current.contains(target)) return;
      closeAll();
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        closeAll();
      }
    };
    document.addEventListener('mousedown', onMouseDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('mousedown', onMouseDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [activeCell, closeAll]);

  const loadHistoryForEmployeeId = useCallback(
    async (empId: string) => {
      const cacheKey = `${empId}::${postId}::${dutyDate}`;
      const cached = historyCacheRef.current.get(cacheKey);
      if (cached) {
        setHistory(cached);
        setShowHistory(true);
        setHistoryLoading(false);
        return;
      }
      setHistoryLoading(true);
      setShowHistory(true);
      try {
        const res = await api.getStaffDutyHistory(empId, dutyDate, 7);
        historyCacheRef.current.set(cacheKey, res);
        setHistory(res);
      } catch {
        setHistory(null);
      } finally {
        setHistoryLoading(false);
      }
    },
    [dutyDate, postId],
  );

  const loadHistoryByName = useCallback(
    async (rawName: string) => {
      const normKey = `name:${rawName.trim().toLowerCase()}::${postId}::${dutyDate}`;
      const cached = historyCacheRef.current.get(normKey);
      if (cached) {
        setHistory(cached);
        setShowHistory(true);
        setHistoryLoading(false);
        return;
      }
      setHistoryLoading(true);
      setShowHistory(true);
      try {
        const res = await api.getDutyHistoryByName(rawName, dutyDate, postId, 7);
        historyCacheRef.current.set(normKey, res);
        setHistory(res);
      } catch {
        setHistory(null);
      } finally {
        setHistoryLoading(false);
      }
    },
    [dutyDate, postId],
  );

  const selectSuggestion = useCallback(
    (suggestion: StaffSuggestion) => {
      if (!activeCell) return;
      const nextVal = replaceActiveLineWithSuggestion(
        activeCell.value,
        activeCell.el.selectionStart,
        suggestion,
      );
      selectedIdByCellRef.current.set(activeCell.key, suggestion.id);
      activeCell.applyValue(nextVal);
      setActiveCell((prev) => (prev ? { ...prev, value: nextVal } : null));
      setShowSuggestions(false);
      void loadHistoryForEmployeeId(suggestion.id);
    },
    [activeCell, loadHistoryForEmployeeId],
  );

  const runDebouncedSearch = useCallback(
    (cellKey: string, nextValue: string, selectionStart: number | null) => {
      clearDebounce();
      const { query } = extractLineAtCursor(nextValue, selectionStart);
      if (query.length < 2) {
        setSuggestions([]);
        setShowSuggestions(false);
        setLastSearchedQuery('');
        return;
      }

      debounceTimerRef.current = window.setTimeout(async () => {
        const cacheKey = `${postId}::${query.toLowerCase()}`;
        let found = searchCacheRef.current.get(cacheKey);
        if (!found) {
          try {
            found = await api.searchStaff(query, postId);
            searchCacheRef.current.set(cacheKey, found);
          } catch {
            found = [];
          }
        }
        setLastSearchedQuery(query);
        setSuggestions(found);
        setHighlightIdx(0);
        setShowSuggestions(true);

        // If user already finished typing an unambiguous exact match, immediately surface floating history too
        const normQuery = query.toLowerCase();
        const exactMatches = found.filter((s) => s.full_name.toLowerCase() === normQuery);
        if (exactMatches.length === 1 && found.length === 1) {
          selectedIdByCellRef.current.set(cellKey, exactMatches[0].id);
          void loadHistoryForEmployeeId(exactMatches[0].id);
        }
      }, 180);
    },
    [loadHistoryForEmployeeId, postId],
  );

  const onCellFocus = useCallback(
    (key: string, el: HTMLTextAreaElement, value: string, applyValue: (v: string) => void) => {
      if (!editable) return;
      setActiveCell({ key, el, value, applyValue });
      setShowSuggestions(false);

      const { query, rankPrefix } = extractLineAtCursor(value, el.selectionStart);
      const rememberedId = selectedIdByCellRef.current.get(key);
      if (rememberedId && query.length >= 2) {
        void loadHistoryForEmployeeId(rememberedId);
        return;
      }

      if (query.length >= 2) {
        const cacheKey = `${postId}::${query.toLowerCase()}`;
        const cachedSuggestions = searchCacheRef.current.get(cacheKey);
        const resolveAndOpen = (list: StaffSuggestion[]) => {
          const normQuery = query.toLowerCase();
          const exact = list.filter((s) => {
            if (s.full_name.toLowerCase() !== normQuery) return false;
            if (rankPrefix && list.filter((x) => x.full_name.toLowerCase() === normQuery).length > 1) {
              return s.rank.toLowerCase() === rankPrefix.toLowerCase();
            }
            return true;
          });
          if (exact.length === 1) {
            selectedIdByCellRef.current.set(key, exact[0].id);
            void loadHistoryForEmployeeId(exact[0].id);
          }
        };

        if (cachedSuggestions) {
          resolveAndOpen(cachedSuggestions);
        } else {
          api
            .searchStaff(query, postId)
            .then((list) => {
              searchCacheRef.current.set(cacheKey, list);
              resolveAndOpen(list);
            })
            .catch(() => undefined);
        }
      } else {
        setShowHistory(false);
      }
    },
    [editable, loadHistoryForEmployeeId, postId],
  );

  const onCellChange = useCallback(
    (key: string, el: HTMLTextAreaElement, nextValue: string, applyValue: (v: string) => void) => {
      applyValue(nextValue);
      if (!editable) return;
      setActiveCell({ key, el, value: nextValue, applyValue });

      // Invalidate remembered ID if manually modified away from selection
      const { query } = extractLineAtCursor(nextValue, el.selectionStart);
      if (query.length < 2) {
        selectedIdByCellRef.current.delete(key);
        setShowHistory(false);
      }
      runDebouncedSearch(key, nextValue, el.selectionStart);
    },
    [editable, runDebouncedSearch],
  );

  const onCellKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === 'Escape') {
        if (showSuggestions || showHistory) {
          e.preventDefault();
          closeAll();
        }
        return;
      }

      if (showSuggestions && suggestions.length > 0) {
        if (e.key === 'ArrowDown') {
          e.preventDefault();
          setHighlightIdx((i) => (i + 1) % suggestions.length);
          return;
        }
        if (e.key === 'ArrowUp') {
          e.preventDefault();
          setHighlightIdx((i) => (i - 1 + suggestions.length) % suggestions.length);
          return;
        }
        if (e.key === 'Enter' && !e.shiftKey) {
          e.preventDefault();
          const chosen = suggestions[highlightIdx] || suggestions[0];
          if (chosen) {
            selectSuggestion(chosen);
          }
          return;
        }
      }

      if (e.key === 'Tab') {
        setShowSuggestions(false);
      }
    },
    [closeAll, highlightIdx, selectSuggestion, showHistory, showSuggestions, suggestions],
  );

  return {
    activeCell,
    suggestions,
    highlightIdx,
    showSuggestions,
    lastSearchedQuery,
    history,
    historyLoading,
    showHistory,
    suggestionPanelRef,
    historyPanelRef,
    onCellFocus,
    onCellChange,
    onCellKeyDown,
    selectSuggestion,
    loadHistoryByName,
    closeHistory: () => setShowHistory(false),
    closeSuggestions: () => setShowSuggestions(false),
  };
}
