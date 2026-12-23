import type {
  AuditLogItem,
  DailySheet,
  DailySheetSummary,
  LoginResponse,
  PostBrief,
  ReconciliationReport,
  RoleBrief,
  SheetLookupResult,
  StaffDutyHistory,
  StaffStrengthEntry,
  StaffSuggestion,
  UserAdmin,
  UserProfile,
} from '../types/api';

let cachedCsrfToken = '';

export function setCsrfToken(token: string): void {
  cachedCsrfToken = token;
}

function readCookie(name: string): string {
  const prefix = `${name}=`;
  const parts = document.cookie.split(';');
  for (const part of parts) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return '';
}

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(status: number, detail: unknown, message?: string) {
    super(message || (typeof detail === 'string' ? detail : `Request failed (${status})`));
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = (options.method || 'GET').toUpperCase();
  const headers = new Headers(options.headers || {});
  if (!headers.has('Content-Type') && options.body && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json');
  }

  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    const token = readCookie('rpf_csrf') || cachedCsrfToken;
    if (token) {
      headers.set('X-CSRF-Token', token);
    }
  }

  const response = await fetch(`/api/v1${path}`, {
    ...options,
    method,
    headers,
    credentials: 'include',
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get('content-type') || '';
  const data = contentType.includes('application/json') ? await response.json() : await response.text();

  if (!response.ok) {
    const detail = typeof data === 'object' && data && 'detail' in data ? (data as { detail: unknown }).detail : data;
    throw new ApiError(response.status, detail);
  }

  return data as T;
}

export interface SheetSavePayload {
  version: number;
  header_title: string;
  office_designation: string;
  night_shift_label: string;
  night_shift_date_label: string;
  morning_shift_label: string;
  evening_shift_label: string;
  duty_entries: DailySheet['duty_entries'];
  rest_entries: DailySheet['rest_entries'];
  leave_entries: DailySheet['leave_entries'];
  sick_entries: DailySheet['sick_entries'];
  strength_entries: DailySheet['strength_entries'];
}

export const api = {
  login: async (username: string, password: string): Promise<LoginResponse> => {
    const res = await request<LoginResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    });
    setCsrfToken(res.csrf_token);
    return res;
  },
  logout: async (): Promise<void> => {
    await request<void>('/auth/logout', { method: 'POST' });
    setCsrfToken('');
  },
  me: async (): Promise<LoginResponse> => {
    const res = await request<LoginResponse>('/auth/me');
    setCsrfToken(res.csrf_token);
    return res;
  },
  getSession: async (): Promise<{ authenticated: boolean; user: UserProfile | null; csrf_token: string | null }> => {
    const res = await request<{ authenticated: boolean; user: UserProfile | null; csrf_token: string | null }>(
      '/auth/session',
    );
    if (res.csrf_token) {
      setCsrfToken(res.csrf_token);
    }
    return res;
  },
  updateLanguage: (preferred_language: 'en' | 'hi' | 'mr'): Promise<UserProfile> =>
    request<UserProfile>('/auth/language', {
      method: 'PATCH',
      body: JSON.stringify({ preferred_language }),
    }),

  listPosts: (activeOnly = false): Promise<PostBrief[]> =>
    request<PostBrief[]>(`/posts?active_only=${activeOnly ? 'true' : 'false'}`),
  createPost: (payload: { code: string; name: string; office_designation: string; is_active: boolean }): Promise<PostBrief> =>
    request<PostBrief>('/posts', { method: 'POST', body: JSON.stringify(payload) }),
  updatePost: (
    postId: string,
    payload: { name?: string; office_designation?: string; is_active?: boolean },
  ): Promise<PostBrief> =>
    request<PostBrief>(`/posts/${postId}`, { method: 'PATCH', body: JSON.stringify(payload) }),

  lookupSheet: (postId: string, dutyDate: string): Promise<SheetLookupResult> =>
    request<SheetLookupResult>(`/sheets/lookup?post_id=${encodeURIComponent(postId)}&duty_date=${encodeURIComponent(dutyDate)}`),
  listSheets: (params: Record<string, string | number | undefined> = {}): Promise<DailySheetSummary[]> => {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== '') {
        q.set(k, String(v));
      }
    }
    const qs = q.toString();
    return request<DailySheetSummary[]>(`/sheets${qs ? `?${qs}` : ''}`);
  },
  createSheet: (postId: string, dutyDate: string): Promise<DailySheet> =>
    request<DailySheet>('/sheets', {
      method: 'POST',
      body: JSON.stringify({ post_id: postId, duty_date: dutyDate }),
    }),
  getSheet: (sheetId: string): Promise<DailySheet> => request<DailySheet>(`/sheets/${sheetId}`),
  saveDraft: (sheetId: string, payload: SheetSavePayload): Promise<DailySheet> =>
    request<DailySheet>(`/sheets/${sheetId}/draft`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  calculateStrength: (
    sheetId: string,
    strengthEntries: StaffStrengthEntry[],
  ): Promise<{ strength_entries: StaffStrengthEntry[]; reconciliation: ReconciliationReport }> =>
    request(`/sheets/${sheetId}/calculate-strength`, {
      method: 'POST',
      body: JSON.stringify({ strength_entries: strengthEntries }),
    }),
  submitSheet: (sheetId: string, lang: 'en' | 'hi' | 'mr', sheetData: SheetSavePayload): Promise<DailySheet> =>
    request<DailySheet>(`/sheets/${sheetId}/submit`, {
      method: 'POST',
      body: JSON.stringify({ lang, sheet_data: sheetData }),
    }),
  retryExcel: (sheetId: string, lang: 'en' | 'hi' | 'mr'): Promise<DailySheet> =>
    request<DailySheet>(`/sheets/${sheetId}/retry-excel?lang=${lang}`, { method: 'POST' }),
  reviseSheet: (
    sheetId: string,
    reason: string,
    lang: 'en' | 'hi' | 'mr',
    sheetData: SheetSavePayload,
  ): Promise<DailySheet> =>
    request<DailySheet>(`/sheets/${sheetId}/revise`, {
      method: 'POST',
      body: JSON.stringify({ reason, lang, sheet_data: sheetData }),
    }),

  excelDownloadUrl: (sheetId: string, lang: string): string =>
    `/api/v1/sheets/${sheetId}/excel?lang=${encodeURIComponent(lang)}`,
  pdfDownloadUrl: (sheetId: string, lang: string): string =>
    `/api/v1/sheets/${sheetId}/pdf?lang=${encodeURIComponent(lang)}`,

  listRoles: (): Promise<RoleBrief[]> => request<RoleBrief[]>('/roles'),
  listUsers: (): Promise<UserAdmin[]> => request<UserAdmin[]>('/users'),
  createUser: (payload: {
    username: string;
    email: string;
    full_name: string;
    password: string;
    can_access_all_posts: boolean;
    role_codes: string[];
    post_ids: string[];
  }): Promise<UserAdmin> => request<UserAdmin>('/users', { method: 'POST', body: JSON.stringify(payload) }),
  updateUser: (
    userId: string,
    payload: {
      full_name?: string;
      email?: string;
      password?: string;
      is_active?: boolean;
      can_access_all_posts?: boolean;
      role_codes?: string[];
      post_ids?: string[];
    },
  ): Promise<UserAdmin> => request<UserAdmin>(`/users/${userId}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  listAuditLogs: (action = ''): Promise<AuditLogItem[]> =>
    request<AuditLogItem[]>(`/audit-logs${action ? `?action=${encodeURIComponent(action)}` : ''}`),

  searchStaff: (query: string, postId?: string): Promise<StaffSuggestion[]> => {
    const q = new URLSearchParams({ q: query });
    if (postId) q.set('post_id', postId);
    return request<StaffSuggestion[]>(`/staff/search?${q.toString()}`);
  },
  getStaffDutyHistory: (
    employeeId: string,
    referenceDate: string,
    days = 7,
  ): Promise<StaffDutyHistory> =>
    request<StaffDutyHistory>(
      `/staff/${encodeURIComponent(employeeId)}/duty-history?reference_date=${encodeURIComponent(
        referenceDate,
      )}&days=${days}`,
    ),
  getDutyHistoryByName: (
    name: string,
    referenceDate: string,
    postId?: string,
    days = 7,
  ): Promise<StaffDutyHistory> => {
    const q = new URLSearchParams({
      name,
      reference_date: referenceDate,
      days: String(days),
    });
    if (postId) q.set('post_id', postId);
    return request<StaffDutyHistory>(`/staff/duty-history/by-name?${q.toString()}`);
  },
};
