export interface PostBrief {
  id: string;
  code: string;
  name: string;
  office_designation: string;
  is_active: boolean;
}

export interface RoleBrief {
  id: string;
  code: string;
  name: string;
  description?: string | null;
}

export interface UserProfile {
  id: string;
  username: string;
  email: string;
  full_name: string;
  is_active: boolean;
  can_access_all_posts: boolean;
  preferred_language: 'en' | 'hi' | 'mr';
  last_login_at?: string | null;
  roles: RoleBrief[];
  assigned_posts: PostBrief[];
  permissions: string[];
}

export interface LoginResponse {
  user: UserProfile;
  csrf_token: string;
}

export interface OutstationItem {
  serial: string;
  text: string;
}

export interface DutyEntry {
  id?: string | null;
  section: 'main' | 'additional';
  row_order: number;
  serial_label: string;
  beat_name: string;
  beat_subtext: string;
  is_merged_shifts: boolean;
  is_outstation_list: boolean;
  shift_1_text: string;
  shift_2_text: string;
  shift_3_text: string;
  merged_text: string;
  outstation_items: OutstationItem[];
}

export interface RestEntry {
  id?: string | null;
  row_order: number;
  serial_no: number;
  employee_name: string;
  type_period: string;
  from_to: string;
}

export interface LeaveEntry {
  id?: string | null;
  row_order: number;
  serial_no: number;
  employee_name: string;
  type_period: string;
  from_to: string;
}

export interface SickOverstayEntry {
  id?: string | null;
  row_order: number;
  serial_no: number;
  employee_name: string;
  status_period: string;
  from_to: string;
}

export interface StaffStrengthEntry {
  id?: string | null;
  row_order: number;
  particular_key: string;
  particular_label: string;
  ipf: number | null;
  si: number | null;
  asi: number | null;
  hc: number | null;
  ct: number | null;
  total: number | null;
}

export interface ReconciliationReport {
  has_warning: boolean;
  warnings: string[];
}

export interface SheetRevision {
  id: string;
  revision_no: number;
  reason: string;
  actor_id: string;
  actor_username?: string | null;
  snapshot_json: Record<string, unknown>;
  created_at: string;
}

export interface DailySheetSummary {
  id: string;
  post_id: string;
  post_code: string;
  post_name: string;
  duty_date: string;
  day_name: string;
  status: 'draft' | 'submitted' | 'revised';
  version: number;
  current_revision_no: number;
  reconciliation_warning: boolean;
  is_demo_data?: boolean;
  created_by: string;
  created_by_name: string;
  submitted_by?: string | null;
  submitted_by_name?: string | null;
  submitted_at?: string | null;
  excel_filename?: string | null;
  excel_status: 'none' | 'generated' | 'failed';
  excel_error?: string | null;
  excel_generated_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface DailySheet extends DailySheetSummary {
  header_title: string;
  office_designation: string;
  night_shift_label: string;
  night_shift_date_label: string;
  morning_shift_label: string;
  evening_shift_label: string;
  duty_entries: DutyEntry[];
  rest_entries: RestEntry[];
  leave_entries: LeaveEntry[];
  sick_entries: SickOverstayEntry[];
  strength_entries: StaffStrengthEntry[];
  revisions: SheetRevision[];
  reconciliation: ReconciliationReport;
}

export interface SheetLookupResult {
  exists: boolean;
  sheet_id?: string | null;
  status?: 'draft' | 'submitted' | 'revised' | null;
  day_name: string;
}

export interface UserAdmin {
  id: string;
  username: string;
  email: string;
  full_name: string;
  is_active: boolean;
  can_access_all_posts: boolean;
  preferred_language: string;
  last_login_at?: string | null;
  created_at: string;
  roles: RoleBrief[];
  assigned_posts: PostBrief[];
}

export interface AuditLogItem {
  id: string;
  user_id?: string | null;
  actor_username?: string | null;
  post_id?: string | null;
  post_code?: string | null;
  sheet_id?: string | null;
  action: string;
  details_json: Record<string, unknown>;
  ip_address?: string | null;
  created_at: string;
}

export interface StaffSuggestion {
  id: string;
  post_id: string;
  employee_code?: string | null;
  full_name: string;
  rank: string;
  is_demo_data: boolean;
}

export interface DutyHistoryRecord {
  duty_date: string;
  day_name: string;
  shift_category: string;
  shift_label: string;
  duty_location: string;
  status_key: string;
  detail_text: string;
  crosses_midnight: boolean;
}

export interface DutyHistorySummary {
  total_duty_days: number;
  night_shifts: number;
  morning_shifts: number;
  evening_shifts: number;
  rest_days: number;
  leave_days: number;
  sick_days: number;
  outstation_days: number;
}

export interface StaffDutyHistory {
  employee_id?: string | null;
  employee_code?: string | null;
  employee_name: string;
  rank?: string | null;
  reference_date: string;
  window_start: string;
  window_end: string;
  days: number;
  has_history: boolean;
  is_demo_data: boolean;
  summary: DutyHistorySummary;
  records: DutyHistoryRecord[];
}
