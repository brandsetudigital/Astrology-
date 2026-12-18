export type UserRole = "telecaller" | "astrologer" | "super_admin" | "customer";

export type CaseStatus =
  | "new"
  | "details_pending"
  | "details_completed"
  | "assigned"
  | "analysis_in_progress"
  | "analysis_completed"
  | "review_pending"
  | "remedies_approved"
  | "consultation_completed"
  | "follow_up_pending"
  | "closed"
  | "cancelled";

export type CasePriority = "low" | "medium" | "high" | "urgent";
export type BirthTimeAccuracy = "exact" | "estimated" | "unknown";
export type ReviewStatus = "draft" | "under_review" | "approved" | "rejected" | "superseded";
export type ModuleStatus =
  | "completed"
  | "partial"
  | "needs_input"
  | "not_applicable"
  | "unavailable"
  | "failed";

export interface StaffUser {
  id: string;
  employee_code: string;
  full_name: string;
  email: string;
  mobile: string;
  role: UserRole;
  is_active: boolean;
  last_login: string | null;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: StaffUser;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface TelecallerDashboard {
  total_customers: number;
  total_cases: number;
  cases_by_status: Record<string, number>;
  calls_logged: number;
  scheduled_follow_ups: number;
  due_today_follow_ups: number;
}

export interface AstrologerDashboard {
  total_assigned_cases: number;
  cases_by_status: Record<string, number>;
  pending_review_count: number;
  scheduled_follow_ups: number;
  due_today_follow_ups: number;
}

export interface Customer {
  id: string;
  customer_code: string;
  full_name: string;
  mobile_number: string;
  alternate_mobile_number?: string | null;
  email?: string | null;
  date_of_birth?: string | null;
  birth_time?: string | null;
  birth_time_accuracy: BirthTimeAccuracy;
  birth_time_precision?: string | null;
  birth_place?: string | null;
  village?: string | null;
  tehsil?: string | null;
  district?: string | null;
  city?: string | null;
  state?: string | null;
  country?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  iana_timezone?: string | null;
  utc_birth_datetime?: string | null;
  local_birth_datetime?: string | null;
  utc_offset_label?: string | null;
  current_location?: string | null;
  preferred_language: string;
  gender?: string | null;
  marital_status?: string | null;
  occupation?: string | null;
  education?: string | null;
  customer_notes?: string | null;
  created_by: string;
  assigned_astrologer_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface CustomerProblem {
  id: string;
  customer_id: string;
  case_id?: string | null;
  category: string;
  problem_title: string;
  detailed_description: string;
  problem_start_date?: string | null;
  customer_question: string;
  priority: CasePriority;
  status: string;
  created_at: string;
}

export interface CustomerConsent {
  id: string;
  customer_id: string;
  consent_type: string;
  granted: boolean;
  consent_text_version: string;
  notes?: string | null;
  granted_at: string;
  revoked_at?: string | null;
}

export interface CustomerDocument {
  id: string;
  customer_id: string;
  case_id?: string | null;
  document_type: string;
  dominant_hand?: string | null;
  file_name: string;
  content_type: string;
  file_size_bytes: number;
  created_at: string;
}

export interface BirthProfile {
  id: string;
  customer_id: string;
  version: number;
  date_of_birth?: string | null;
  birth_time?: string | null;
  birth_time_accuracy: BirthTimeAccuracy;
  birth_place?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  iana_timezone?: string | null;
  utc_birth_datetime?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface ProfileCorrection {
  id: string;
  field_name: string;
  old_value?: string | null;
  new_value?: string | null;
  reason?: string | null;
  created_at: string;
}

export interface CustomerHistory {
  customer: Customer;
  birth_profiles: BirthProfile[];
  consents: CustomerConsent[];
  problems: CustomerProblem[];
  documents: CustomerDocument[];
  profile_corrections: ProfileCorrection[];
  case_ids: string[];
  call_count: number;
  follow_up_count: number;
}

export interface CaseItem {
  id: string;
  case_number: string;
  customer_id: string;
  telecaller_id: string;
  assigned_astrologer_id?: string | null;
  case_type: string;
  priority: CasePriority;
  consultation_language: string;
  case_status: CaseStatus;
  problem_summary?: string | null;
  assigned_at?: string | null;
  analysis_started_at?: string | null;
  analysis_completed_at?: string | null;
  reviewed_at?: string | null;
  consultation_completed_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface CaseHistory {
  case_id: string;
  case_number: string;
  current_status: CaseStatus;
  status_history: Array<{
    id: string;
    from_status?: string | null;
    to_status: string;
    changed_by: string;
    reason?: string | null;
    created_at: string;
  }>;
  assignments: Array<{
    id: string;
    astrologer_id: string;
    assigned_by: string;
    assignment_reason?: string | null;
    is_active: boolean;
    assigned_at: string;
  }>;
}

export interface AstrologerSummary {
  id: string;
  employee_code: string;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  active_case_count: number;
}

export interface CallLog {
  id: string;
  customer_id: string;
  case_id?: string | null;
  employee_id: string;
  call_type: string;
  call_start_time: string;
  call_end_time?: string | null;
  duration?: number | null;
  call_status: string;
  call_summary: string;
  customer_response?: string | null;
  created_at: string;
}

export interface FollowUp {
  id: string;
  customer_id: string;
  case_id?: string | null;
  assigned_employee_id: string;
  follow_up_date: string;
  follow_up_time?: string | null;
  reason: string;
  notes?: string | null;
  status: string;
  outcome?: string | null;
  created_at: string;
}

export interface LocationCandidate {
  display_name?: string;
  name?: string;
  city?: string;
  state?: string;
  country?: string;
  latitude: number;
  longitude: number;
  iana_timezone: string;
}

export interface AstrologyModuleResult {
  system: string;
  status: ModuleStatus;
  engine_name: string;
  engine_version: string;
  data: Record<string, any>;
  missing_inputs: string[];
  source_references: string[];
  warnings?: string[];
}

export interface CustomerRemedy {
  id: string;
  case_id: string;
  remedy_code: string;
  remedy_name: string;
  remedy_type: string;
  astrology_system: string;
  related_planet_or_rule: string;
  reason_for_selection: string;
  traditional_purpose: string;
  instructions: string;
  mantra_text?: string | null;
  repetition_count?: string | null;
  estimated_cost?: string | null;
  verification_status?: string | null;
  materials?: string[] | null;
  day_and_time?: string | null;
  duration?: string | null;
  precautions: string;
  alternative_remedy?: string | null;
  source_reference: string;
  conflicts_detected: string[];
  approval_status: ReviewStatus;
  reviewed_by?: string | null;
  review_notes?: string | null;
  reviewed_at?: string | null;
}

export interface ConsultationScript {
  id: string;
  case_id: string;
  language: string;
  situation_summary: string;
  customer_friendly_script: string;
  follow_up_points: string[];
  review_status: ReviewStatus;
  approved_by?: string | null;
  approved_at?: string | null;
  created_at: string;
}

export interface ReportSummary {
  id: string;
  case_id: string;
  customer_id: string;
  combined_analysis_id?: string | null;
  life_analysis_run_id?: string | null;
  report_number: string;
  report_type: string;
  template_key?: string | null;
  version: number;
  language: string;
  file_name: string;
  file_size_bytes: number;
  sha256_checksum: string;
  is_approved_snapshot: boolean;
  download_url: string;
  created_at: string;
}

export interface EbookMonthlyChapter {
  starts_on: string;
  ends_on: string;
  sampled_at_utc: string;
  mahadasha: string | null;
  antardasha: string | null;
  transits: { planet: string; sign: string; house_from_moon: number; retrograde: boolean }[];
}

export interface EbookMonthlyPreview {
  starts_on: string;
  ends_on: string;
  engine_name: string;
  engine_version: string;
  rule_version: string;
  warnings: string[];
  chapters: EbookMonthlyChapter[];
}

export interface PackageItem {
  id: string;
  code: string;
  name: string;
  description?: string | null;
  duration_months: number;
  price_inr: number;
  discount_percent: number;
  included_sections: string[];
  default_template_key: string;
  target_pages: string;
  sort_order: number;
  is_active: boolean;
  created_at: string;
}

export interface EbookTemplateItem {
  id: string;
  template_key: string;
  name: string;
  description?: string | null;
  theme_key: string;
  primary_color: string;
  accent_color: string;
  font_family: string;
  logo_url?: string | null;
  header_text: string;
  footer_text: string;
  sections_config: string[];
  is_default: boolean;
  is_active: boolean;
  created_at: string;
}

export interface MonthlyChapterItem {
  id: string;
  ebook_id: string;
  month_index: number;
  month_label: string;
  start_date: string;
  end_date: string;
  active_mahadasha: string;
  active_antardasha: string;
  transit_highlights: Array<Record<string, any>>;
  overview_text: string;
  career_text: string;
  finance_text: string;
  relationships_text: string;
  family_text: string;
  wellness_text: string;
  remedies_text: string;
  action_plan_text: string;
  significant_dates: Array<Record<string, any>>;
  is_edited: boolean;
}

export interface EbookBookItem {
  id: string;
  ebook_code: string;
  customer_id: string;
  case_id?: string | null;
  title: string;
  language: string;
  duration_months: number;
  start_date: string;
  end_date: string;
  design_theme: string;
  selected_topics: string[];
  astrologer_name: string;
  status: string;
  progress_percent: number;
  final_pdf_size_bytes?: number | null;
  created_at: string;
}

export interface OrderItem {
  id: string;
  order_number: string;
  customer_id: string;
  package_id?: string | null;
  ebook_id?: string | null;
  case_id?: string | null;
  duration_months: number;
  amount_inr: number;
  discount_inr: number;
  net_amount_inr: number;
  currency: string;
  order_status: string;
  payment_status: string;
  delivery_status: string;
  payment_method?: string | null;
  created_at: string;
}

export interface PaymentRecordItem {
  id: string;
  order_id: string;
  provider: string;
  razorpay_order_id: string;
  razorpay_payment_id?: string | null;
  payment_link_url?: string | null;
  amount_paise: number;
  currency: string;
  status: string;
  signature_verified: boolean;
  created_at: string;
}

export interface InvoiceItem {
  id: string;
  invoice_number: string;
  order_id: string;
  payment_id?: string | null;
  customer_id: string;
  subtotal_inr: number;
  tax_inr: number;
  total_inr: number;
  issued_at: string;
}

export interface DeliveryLogItem {
  id: string;
  order_id?: string | null;
  ebook_id: string;
  customer_id: string;
  channel: string;
  recipient: string;
  message_body: string;
  signed_url?: string | null;
  status: string;
  retry_count: number;
  created_at: string;
}

export interface AnalyticsSummary {
  total_customers: number;
  todays_customers: number;
  total_ebooks: number;
  paid_ebooks: number;
  pending_payments: number;
  total_revenue_inr: number;
  monthly_revenue_inr: number;
  todays_revenue_inr: number;
  successful_deliveries: number;
  failed_deliveries: number;
  package_sales: Array<{ package_months: number; orders: number; revenue_inr: number }>;
  sandbox_modes: { razorpay: string; whatsapp: string; email: string };
}
