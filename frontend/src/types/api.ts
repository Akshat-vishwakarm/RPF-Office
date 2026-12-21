export type SupportedLang = 'en' | 'hi' | 'mr'

export interface UserPreference {
  language: SupportedLang
  default_post_id: string | null
  sidebar_collapsed: boolean
  date_format: string
}

export interface PostSummary {
  id: string
  code: string
  name: string
  is_active: boolean
}

export interface AuthUser {
  id: string
  username: string
  email: string
  full_name: string
  is_active: boolean
  can_access_all_posts: boolean
  primary_post_id: string | null
  roles: string[]
  permissions: string[]
  posts: PostSummary[]
  preference: UserPreference | null
  csrf_token?: string | null
}

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface PostItem {
  id: string
  code: string
  name: string
  division: string | null
  sanctioned_strength: number
  address: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface RankItem {
  id: string
  code: string
  name: string
  hierarchy_order: number
  is_active: boolean
}

export interface StaffItem {
  id: string
  employee_code: string
  full_name: string
  rank_id: string
  rank_code: string
  rank_name: string
  post_id: string
  post_code: string
  post_name: string
  status: 'active' | 'inactive' | 'suspended' | 'transferred'
  phone: string | null
  email: string | null
  emergency_contact: string | null
  joining_date: string | null
  deactivated_at: string | null
  notes: string | null
  created_at: string
  updated_at: string
}

export interface StaffDutyHistoryItem {
  assignment_id: string
  roster_id: string
  roster_date: string
  roster_status: string
  post_code: string
  location_name: string
  shift_name: string
  shift_start: string
  shift_end: string
  notes: string | null
}

export interface StaffLeaveHistoryItem {
  id: string
  category: string
  custom_category_label: string | null
  start_date: string
  end_date: string
  status: string
  reason: string | null
  created_at: string
}

export interface StaffDetail extends StaffItem {
  duty_history: StaffDutyHistoryItem[]
  leave_history: StaffLeaveHistoryItem[]
  outstation_history: Array<{
    id: string
    assignment_type: string
    destination: string
    start_date: string
    end_date: string
    status: string
    reference_no: string | null
    remarks: string | null
  }>
}

export interface DutyLocationItem {
  id: string
  post_id: string
  code: string | null
  name: string
  description: string | null
  default_required_staff: number
  sort_order: number
  is_active: boolean
}

export interface ShiftItem {
  id: string
  post_id: string
  code: string
  name: string
  start_time: string
  end_time: string
  crosses_midnight: boolean
  duration_minutes: number
  min_rest_hours: number
  sort_order: number
  is_active: boolean
}

export interface ConflictIssue {
  code: string
  severity: 'error' | 'warning'
  message: string
  details: Record<string, unknown>
}

export interface AssignmentCheckResult {
  has_conflicts: boolean
  has_warnings: boolean
  conflicts: ConflictIssue[]
  warnings: ConflictIssue[]
}

export interface AssignmentItem {
  id: string
  roster_id: string
  post_id: string
  roster_date: string
  duty_location_id: string
  duty_location_name: string
  shift_id: string
  shift_code: string
  shift_name: string
  shift_start: string
  shift_end: string
  crosses_midnight: boolean
  staff_id: string
  staff_code: string
  staff_name: string
  rank_code: string
  slot_index: number
  notes: string | null
  source_type: 'manual' | 'ocr_verified'
  created_at: string
  updated_at: string
}

export interface RosterApprovalItem {
  id: string
  action: string
  from_status: string
  to_status: string
  actor_id: string
  actor_name: string
  remarks: string | null
  created_at: string
}

export interface RosterRevisionItem {
  id: string
  revision_no: number
  reason: string
  changed_by: string
  changed_by_name: string
  snapshot_json: Record<string, unknown>
  created_at: string
}

export interface RosterItem {
  id: string
  post_id: string
  post_code: string
  post_name: string
  roster_date: string
  status: 'draft' | 'submitted' | 'returned' | 'approved' | 'published' | 'archived'
  version: number
  current_revision_no: number
  notes: string | null
  assignment_count: number
  created_at: string
  updated_at: string
}

export interface RosterDetail extends RosterItem {
  assignments: AssignmentItem[]
  approvals: RosterApprovalItem[]
  revisions: RosterRevisionItem[]
}

export interface StaffAvailabilityItem {
  id: string
  employee_code: string
  full_name: string
  rank_code: string
  status: string
  availability_status:
    | 'available'
    | 'assigned'
    | 'leave'
    | 'rest'
    | 'sick'
    | 'overstay'
    | 'outstation'
    | 'inactive'
  availability_detail: string | null
}

export interface LeaveRecordItem {
  id: string
  post_id: string
  post_code: string
  staff_id: string
  staff_code: string
  staff_name: string
  rank_code: string
  category: 'R' | 'CR' | 'CL' | 'EL' | 'ML' | 'SICK' | 'OVERSTAY' | 'OTHER'
  custom_category_label: string | null
  start_date: string
  end_date: string
  reason: string | null
  status: 'pending' | 'approved' | 'rejected' | 'cancelled'
  created_at: string
}

export interface ExternalDeploymentItem {
  id: string
  post_id: string
  post_code: string
  staff_id: string
  staff_code: string
  staff_name: string
  rank_code: string
  assignment_type: 'training' | 'security_aid' | 'special_assignment' | 'official_travel' | 'other'
  destination: string
  start_date: string
  end_date: string
  reference_no: string | null
  status: 'scheduled' | 'active' | 'completed' | 'cancelled'
  remarks: string | null
  created_at: string
}

export interface ImportRowItem {
  id: string
  row_index: number
  section_type: 'assignment' | 'leave' | 'rest' | 'sick' | 'outstation'
  raw_line: string
  detected_location: string | null
  matched_location_id: string | null
  detected_shift: string | null
  matched_shift_id: string | null
  detected_rank: string | null
  detected_staff_name: string | null
  matched_staff_id: string | null
  detected_category: string | null
  confidence_score: number
  is_uncertain: boolean
  uncertain_fields: string[]
  is_verified: boolean
  verified_notes: string | null
}

export interface ImportJobItem {
  id: string
  post_id: string
  original_filename: string
  mime_type: string
  file_size_bytes: number
  ocr_languages: string
  status: 'uploaded' | 'processed' | 'verified' | 'committed' | 'failed'
  detected_date: string | null
  raw_text: string | null
  confidence_avg: number | null
  error_message: string | null
  retention_expires_at: string
  created_roster_id: string | null
  created_at: string
  rows: ImportRowItem[]
}

export interface DashboardData {
  summary_date: string
  post_id: string | null
  cards: {
    total_sanctioned_staff: number
    total_active_employees: number
    present_staff: number
    staff_on_leave: number
    staff_on_rest: number
    sick_staff: number
    staff_on_outstation: number
    unassigned_duty_positions: number
    deployment_completion_pct: number
  }
  shift_summaries: Array<{
    shift_id: string
    shift_code: string
    shift_name: string
    start_time: string
    end_time: string
    assigned_count: number
    required_positions: number
  }>
  upcoming_leave: Array<{
    id: string
    staff_name: string
    staff_code: string
    rank_code: string
    post_code: string
    category: string
    start_date: string
    end_date: string
    status: string
  }>
  pending_roster_approvals: Array<{
    id: string
    post_code: string
    post_name: string
    roster_date: string
    status: string
    version: number
  }>
  recent_activity: Array<{
    id: string
    action: string
    entity_type: string
    actor_name: string
    created_at: string
  }>
  strength_by_rank: Array<{
    rank_code: string
    rank_name: string
    count: number
  }>
}

export interface UserItem {
  id: string
  username: string
  email: string
  full_name: string
  is_active: boolean
  can_access_all_posts: boolean
  primary_post_id: string | null
  last_login_at: string | null
  created_at: string
  roles: Array<{ id: string; code: string; name: string }>
  posts: PostSummary[]
}

export interface RoleDetailItem {
  id: string
  code: string
  name: string
  description: string | null
  is_system: boolean
  permissions: Array<{ id: string; code: string; module: string; description: string | null }>
}

export interface AuditLogItem {
  id: string
  user_id: string | null
  username: string | null
  user_full_name: string | null
  post_id: string | null
  post_code: string | null
  action: string
  entity_type: string
  entity_id: string | null
  metadata_json: Record<string, unknown>
  ip_address: string | null
  created_at: string
}

export interface SystemSettingItem {
  key: string
  value_json: Record<string, unknown>
  description: string | null
  updated_at: string
}

export interface ReportDataOut {
  report_type: string
  title: string
  from_date: string
  to_date: string
  headers: string[]
  rows: Array<Array<string | number>>
  total_rows: number
}
