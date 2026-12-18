import { apiRequest } from "./client";
import type {
  AnalyticsSummary,
  AstrologerDashboard,
  AstrologerSummary,
  AstrologyModuleResult,
  CallLog,
  CaseHistory,
  CaseItem,
  ConsultationScript,
  Customer,
  CustomerConsent,
  CustomerDocument,
  CustomerHistory,
  CustomerProblem,
  CustomerRemedy,
  DeliveryLogItem,
  EbookBookItem,
  EbookTemplateItem,
  FollowUp,
  InvoiceItem,
  LocationCandidate,
  MonthlyChapterItem,
  OrderItem,
  PackageItem,
  PaginatedResponse,
  PaymentRecordItem,
  ReportSummary,
  StaffUser,
  TelecallerDashboard,
  TokenResponse,
} from "../types/api";

export const authApi = {
  login: (email: string, password: string) =>
    apiRequest<TokenResponse>("/auth/login", { method: "POST", body: { email, password }, auth: false }),
  me: () => apiRequest<StaffUser>("/auth/me"),
  logout: (refresh_token?: string | null) =>
    apiRequest<{ success: boolean; message: string }>("/auth/logout", {
      method: "POST",
      body: refresh_token ? { refresh_token } : undefined,
    }),
  changePassword: (current_password: string, new_password: string) =>
    apiRequest<{ success: boolean; message: string }>("/auth/change-password", {
      method: "POST",
      body: { current_password, new_password },
    }),
};

export const dashboardApi = {
  telecaller: () => apiRequest<TelecallerDashboard>("/telecaller/dashboard"),
  astrologer: () => apiRequest<AstrologerDashboard>("/astrologer/dashboard"),
  assignedCases: (params?: { case_status?: string; priority?: string; page?: number; page_size?: number }) => {
    const qs = new URLSearchParams();
    if (params?.case_status) qs.set("case_status", params.case_status);
    if (params?.priority) qs.set("priority", params.priority);
    if (params?.page) qs.set("page", String(params.page));
    if (params?.page_size) qs.set("page_size", String(params.page_size));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiRequest<PaginatedResponse<CaseItem>>(`/astrologer/assigned-cases${suffix}`);
  },
};

export const customersApi = {
  list: (search = "", page = 1, page_size = 20) => {
    const qs = new URLSearchParams({ page: String(page), page_size: String(page_size) });
    if (search.trim()) qs.set("search", search.trim());
    return apiRequest<PaginatedResponse<Customer>>(`/customers?${qs.toString()}`);
  },
  get: (id: string) => apiRequest<Customer>(`/customers/${id}`),
  history: (id: string) => apiRequest<CustomerHistory>(`/customers/${id}/history`),
  create: (payload: Record<string, any>) => apiRequest<Customer>("/customers", { method: "POST", body: payload }),
  update: (id: string, payload: Record<string, any>) =>
    apiRequest<Customer>(`/customers/${id}`, { method: "PATCH", body: payload }),
  addBirthProfile: (customerId: string, payload: Record<string, any>) =>
    apiRequest(`/customers/${customerId}/birth-profile`, { method: "POST", body: payload }),
  addProblem: (customerId: string, payload: Record<string, any>) =>
    apiRequest<CustomerProblem>(`/customers/${customerId}/problems`, { method: "POST", body: payload }),
  recordConsent: (customerId: string, payload: Record<string, any>) =>
    apiRequest<CustomerConsent>(`/customers/${customerId}/consents`, { method: "POST", body: payload }),
  uploadDocument: (customerId: string, formData: FormData) =>
    apiRequest<CustomerDocument>(`/customers/${customerId}/documents`, { method: "POST", formData }),
};

export const casesApi = {
  list: (params?: { case_status?: string; priority?: string; customer_id?: string; search?: string; page?: number; page_size?: number }) => {
    const qs = new URLSearchParams();
    if (params?.case_status) qs.set("case_status", params.case_status);
    if (params?.priority) qs.set("priority", params.priority);
    if (params?.customer_id) qs.set("customer_id", params.customer_id);
    if (params?.search) qs.set("search", params.search);
    qs.set("page", String(params?.page ?? 1));
    qs.set("page_size", String(params?.page_size ?? 25));
    return apiRequest<PaginatedResponse<CaseItem>>(`/cases?${qs.toString()}`);
  },
  get: (caseId: string) => apiRequest<CaseItem>(`/cases/${caseId}`),
  history: (caseId: string) => apiRequest<CaseHistory>(`/cases/${caseId}/history`),
  create: (payload: Record<string, any>) => apiRequest<CaseItem>("/cases", { method: "POST", body: payload }),
  assign: (caseId: string, astrologer_id: string, assignment_reason?: string) =>
    apiRequest<CaseItem>(`/cases/${caseId}/assign`, { method: "POST", body: { astrologer_id, assignment_reason } }),
  reassign: (caseId: string, astrologer_id: string, assignment_reason?: string) =>
    apiRequest<CaseItem>(`/cases/${caseId}/reassign`, { method: "POST", body: { astrologer_id, assignment_reason } }),
  updateStatus: (caseId: string, case_status: string, reason?: string) =>
    apiRequest<CaseItem>(`/cases/${caseId}/status`, { method: "PATCH", body: { case_status, reason } }),
  listAstrologers: () => apiRequest<AstrologerSummary[]>("/astrologers"),
};

export const callsApi = {
  list: (params?: { customer_id?: string; case_id?: string; page?: number; page_size?: number }) => {
    const qs = new URLSearchParams({
      page: String(params?.page ?? 1),
      page_size: String(params?.page_size ?? 25),
    });
    if (params?.customer_id) qs.set("customer_id", params.customer_id);
    if (params?.case_id) qs.set("case_id", params.case_id);
    return apiRequest<PaginatedResponse<CallLog>>(`/calls?${qs.toString()}`);
  },
  create: (payload: Record<string, any>) => apiRequest<CallLog>("/calls", { method: "POST", body: payload }),
};

export const followUpsApi = {
  list: (params?: { customer_id?: string; case_id?: string; status?: string; page?: number; page_size?: number }) => {
    const qs = new URLSearchParams({
      page: String(params?.page ?? 1),
      page_size: String(params?.page_size ?? 25),
    });
    if (params?.customer_id) qs.set("customer_id", params.customer_id);
    if (params?.case_id) qs.set("case_id", params.case_id);
    if (params?.status) qs.set("status", params.status);
    return apiRequest<PaginatedResponse<FollowUp>>(`/follow-ups?${qs.toString()}`);
  },
  create: (payload: Record<string, any>) => apiRequest<FollowUp>("/follow-ups", { method: "POST", body: payload }),
  update: (id: string, payload: Record<string, any>) =>
    apiRequest<FollowUp>(`/follow-ups/${id}`, { method: "PATCH", body: payload }),
};

export const locationsApi = {
  search: (q: string, limit = 6, autocomplete = false) =>
    apiRequest<{ query: string; count: number; results: LocationCandidate[] }>(
      `/locations/search?q=${encodeURIComponent(q)}&limit=${limit}${autocomplete ? "&autocomplete=true" : ""}`
    ),
  resolve: (place: string) =>
    apiRequest<LocationCandidate>("/locations/resolve", { method: "POST", body: { place } }),
  timezone: (payload: Record<string, any>) =>
    apiRequest<Record<string, any>>("/locations/timezone", { method: "POST", body: payload }),
};

export const astrologyApi = {
  modules: () => apiRequest<Array<Record<string, any>>>("/astrology/modules"),
  runCaseKundli: (caseId: string) => apiRequest<Record<string, any>>(`/cases/${caseId}/generate-kundli`, { method: "POST" }),
  runCaseAllAstrology: (caseId: string, includeOuterPlanets = false) =>
    apiRequest<Record<string, any>>(`/cases/${caseId}/generate-all-astrology`, {
      method: "POST", body: { include_outer_planets: includeOuterPlanets },
    }),
  getCaseResults: (caseId: string) => apiRequest<Record<string, any>>(`/cases/${caseId}/results`),
  getCaseSystemResult: (caseId: string, system: string) =>
    apiRequest<AstrologyModuleResult>(`/cases/${caseId}/results/${system}`),
  getCaseOverview: (caseId: string) => apiRequest<Record<string, any>>(`/cases/${caseId}/astrology/overview`),
  validateCaseKundli: (caseId: string) =>
    apiRequest<Record<string, any>>(`/cases/${caseId}/astrology/validate`, { method: "POST" }),
  getCaseSection: (caseId: string, section: string) =>
    apiRequest<Record<string, any>>(`/cases/${caseId}/astrology/${section}`),
  panditReading: (payload: Record<string, any>) =>
    apiRequest<Record<string, any>>("/astrology/pandit-reading", { method: "POST", body: payload }),
  runDirectEndpoint: (endpoint: string, payload: Record<string, any>) =>
    apiRequest<Record<string, any>>(endpoint, { method: "POST", body: payload }),
  runDirectForm: (endpoint: string, formData: FormData) =>
    apiRequest<Record<string, any>>(endpoint, { method: "POST", formData }),
};

export const lifeAnalysisApi = {
  generate: (caseId: string, payload?: { language?: string; question?: string; analysis_mode?: string }) =>
    apiRequest<Record<string, any>>(`/cases/${caseId}/life-analysis/generate`, { method: "POST", body: payload ?? {} }),
  getLatest: (caseId: string) => apiRequest<Record<string, any>>(`/cases/${caseId}/life-analysis`),
  past: (caseId: string) => apiRequest<Record<string, any>>(`/cases/${caseId}/life-analysis/past`),
  present: (caseId: string) => apiRequest<Record<string, any>>(`/cases/${caseId}/life-analysis/present`),
  future: (caseId: string) => apiRequest<Record<string, any>>(`/cases/${caseId}/life-analysis/future`),
  timeline: (caseId: string) => apiRequest<Record<string, any>>(`/cases/${caseId}/life-analysis/timeline`),
  history: (caseId: string) => apiRequest<Record<string, any>>(`/cases/${caseId}/life-analysis/history`),
  analyzeProblems: (caseId: string, language?: string) =>
    apiRequest<Record<string, any>>(`/cases/${caseId}/problems/analyze`, { method: "POST", body: { language } }),
  getProblemsAnalysis: (caseId: string) => apiRequest<Record<string, any>>(`/cases/${caseId}/problems/analysis`),
  analyzeQuestions: (caseId: string, questions: string[], language?: string) =>
    apiRequest<Record<string, any>>(`/cases/${caseId}/questions/analyze`, {
      method: "POST",
      body: { questions, language },
    }),
  getQuestionsResults: (caseId: string) => apiRequest<Record<string, any>>(`/cases/${caseId}/questions/results`),
  successGuidance: (caseId: string) => apiRequest<Record<string, any>>(`/cases/${caseId}/success-guidance`),
  review: (caseId: string, payload: Record<string, any>) =>
    apiRequest<Record<string, any>>(`/cases/${caseId}/life-analysis/review`, { method: "POST", body: payload }),
  approve: (
    caseId: string,
    payload?: { life_analysis_run_id?: string; approve_draft_remedies?: boolean; review_notes?: string }
  ) =>
    apiRequest<Record<string, any>>(`/cases/${caseId}/life-analysis/approve`, { method: "POST", body: payload ?? {} }),
  askAi: (caseId: string, question: string, language = "hi") =>
    apiRequest<Record<string, any>>(`/cases/${caseId}/ai/ask`, { method: "POST", body: { question, language } }),
  aiHistory: (caseId: string) => apiRequest<Record<string, any>>(`/cases/${caseId}/ai/history`),
};

export const remediesApi = {
  list: (caseId: string) => apiRequest<{ case_id: string; remedies: CustomerRemedy[] }>(`/cases/${caseId}/remedies`),
  generate: (caseId: string, language?: string, limit = 6) =>
    apiRequest<{ case_id: string; count: number; remedies: CustomerRemedy[] }>(`/cases/${caseId}/remedies/generate`, {
      method: "POST",
      body: { language, limit },
    }),
  approve: (caseId: string, remedyId: string, review_notes?: string) =>
    apiRequest<CustomerRemedy>(`/cases/${caseId}/remedies/${remedyId}/approve`, {
      method: "POST",
      body: { review_notes },
    }),
  reject: (caseId: string, remedyId: string, review_notes?: string) =>
    apiRequest<CustomerRemedy>(`/cases/${caseId}/remedies/${remedyId}/reject`, {
      method: "POST",
      body: { review_notes },
    }),
  patch: (caseId: string, remedyId: string, payload: Record<string, any>) =>
    apiRequest<CustomerRemedy>(`/cases/${caseId}/remedies/${remedyId}`, { method: "PATCH", body: payload }),
};

export const consultationApi = {
  generateScript: (caseId: string, language?: string) =>
    apiRequest<ConsultationScript>(`/cases/${caseId}/consultation-script/generate`, {
      method: "POST",
      body: { language },
    }),
  getScript: (caseId: string) => apiRequest<ConsultationScript>(`/cases/${caseId}/consultation-script`),
  patchScript: (caseId: string, payload: Record<string, any>) =>
    apiRequest<ConsultationScript>(`/cases/${caseId}/consultation-script`, { method: "PATCH", body: payload }),
  recordNote: (caseId: string, payload: Record<string, any>) =>
    apiRequest<Record<string, any>>(`/cases/${caseId}/consultation`, { method: "POST", body: payload }),
  completeCase: (caseId: string, completion_notes?: string) =>
    apiRequest<Record<string, any>>(`/cases/${caseId}/complete`, { method: "POST", body: { completion_notes } }),
};

export const reportsApi = {
  templates: () => apiRequest<Record<string, any>>("/reports/templates"),
  list: (caseId: string) => apiRequest<{ case_id: string; count: number; reports: ReportSummary[] }>(`/cases/${caseId}/reports`),
  generateKundli: (caseId: string, payload: { language?: string; draft_preview?: boolean }) =>
    apiRequest<ReportSummary>(`/cases/${caseId}/generate-kundli-report`, { method: "POST", body: payload }),
  generateLife: (caseId: string, payload: { language?: string; draft_preview?: boolean }) =>
    apiRequest<ReportSummary>(`/cases/${caseId}/generate-life-report`, { method: "POST", body: payload }),
  generateCustomerGuide: (caseId: string, payload: { start_date: string; duration_months: 3 | 6 | 12; analysis_id?: string; advanced?: boolean }) =>
    apiRequest<ReportSummary>(`/cases/${caseId}/books/generate`, { method: "POST", body: { ...payload, language: "hi" } }),
  regenerate: (reportId: string, payload: { language?: string; draft_preview?: boolean }) =>
    apiRequest<ReportSummary>(`/reports/${reportId}/regenerate`, { method: "POST", body: payload }),
  detail: (reportId: string) => apiRequest<Record<string, any>>(`/reports/${reportId}`),
};

export const integrationsApi = {
  providers: () => apiRequest<{ providers: Array<Record<string, any>> }>("/integrations/providers"),
  capabilities: () => apiRequest<Record<string, any>>("/integrations/capabilities"),
  usage: (limit = 30) => apiRequest<Record<string, any>>(`/integrations/usage?limit=${limit}`),
  knowledgeSources: () => apiRequest<Record<string, any>>("/knowledge/sources"),
  knowledgeSearch: (q: string) =>
    apiRequest<Record<string, any>>(`/knowledge/search?q=${encodeURIComponent(q)}`),
};

export const packagesApi = {
  list: () => apiRequest<PackageItem[]>("/packages"),
  create: (payload: Partial<PackageItem>) => apiRequest<PackageItem>("/packages", { method: "POST", body: payload }),
  patch: (id: string, payload: Partial<PackageItem>) =>
    apiRequest<PackageItem>(`/packages/${id}`, { method: "PATCH", body: payload }),
};

export const ebookTemplatesApi = {
  list: () => apiRequest<EbookTemplateItem[]>("/ebook-templates"),
  create: (payload: Partial<EbookTemplateItem>) =>
    apiRequest<EbookTemplateItem>("/ebook-templates", { method: "POST", body: payload }),
  patch: (id: string, payload: Partial<EbookTemplateItem>) =>
    apiRequest<EbookTemplateItem>(`/ebook-templates/${id}`, { method: "PATCH", body: payload }),
  duplicate: (id: string) =>
    apiRequest<EbookTemplateItem>(`/ebook-templates/${id}/duplicate`, { method: "POST" }),
};

export const ebooksApi = {
  list: () => apiRequest<{ count: number; ebooks: EbookBookItem[] }>("/ebooks"),
  get: (id: string) => apiRequest<{ ebook: EbookBookItem; chapters: MonthlyChapterItem[] }>(`/ebooks/${id}`),
  generate: (payload: Record<string, any>) =>
    apiRequest<{ ebook: EbookBookItem; chapters: MonthlyChapterItem[] }>("/ebooks/generate", {
      method: "POST",
      body: payload,
    }),
  patchChapter: (ebookId: string, chapterId: string, payload: Record<string, any>) =>
    apiRequest<MonthlyChapterItem>(`/ebooks/${ebookId}/chapters/${chapterId}`, {
      method: "PATCH",
      body: payload,
    }),
  regenerateChapter: (ebookId: string, chapterId: string) =>
    apiRequest<MonthlyChapterItem>(`/ebooks/${ebookId}/chapters/${chapterId}/regenerate`, {
      method: "POST",
    }),
  approve: (ebookId: string) => apiRequest<EbookBookItem>(`/ebooks/${ebookId}/approve`, { method: "POST" }),
};

export const ordersApi = {
  list: () => apiRequest<OrderItem[]>("/orders"),
  create: (payload: {
    customer_id: string;
    package_code?: string;
    ebook_id?: string | null;
    case_id?: string | null;
    discount_inr?: number;
  }) => apiRequest<OrderItem>("/orders", { method: "POST", body: payload }),
};

export const paymentsApi = {
  list: () => apiRequest<PaymentRecordItem[]>("/payments"),
  createOrder: (orderId: string) =>
    apiRequest<PaymentRecordItem>("/payments/create-order", { method: "POST", body: { order_id: orderId } }),
  verify: (payload: {
    order_id: string;
    razorpay_order_id: string;
    razorpay_payment_id: string;
    razorpay_signature: string;
    payment_method?: string;
  }) => apiRequest<Record<string, any>>("/payments/verify", { method: "POST", body: payload }),
  sandboxSimulate: (orderId: string) =>
    apiRequest<{ sandbox: boolean; order: OrderItem; payment: PaymentRecordItem; invoice: InvoiceItem }>(
      `/payments/${orderId}/sandbox-simulate`,
      { method: "POST" }
    ),
  refund: (orderId: string) => apiRequest<OrderItem>(`/payments/${orderId}/refund`, { method: "POST" }),
};

export const invoicesApi = {
  list: () => apiRequest<InvoiceItem[]>("/invoices"),
};

export const deliveryApi = {
  logs: () => apiRequest<DeliveryLogItem[]>("/delivery/logs"),
  send: (payload: {
    ebook_id: string;
    order_id?: string | null;
    channel: "whatsapp" | "email" | "signed_link";
    recipient?: string | null;
    custom_message?: string | null;
  }) => apiRequest<DeliveryLogItem>("/delivery/send", { method: "POST", body: payload }),
  retry: (logId: string) => apiRequest<DeliveryLogItem>(`/delivery/logs/${logId}/retry`, { method: "POST" }),
};

export const analyticsApi = {
  summary: () => apiRequest<AnalyticsSummary>("/analytics/summary"),
};

export const adminApi = {
  users: () =>
    apiRequest<
      Array<{
        id: string;
        employee_code: string;
        full_name: string;
        email: string;
        role: string;
        is_active: boolean;
        last_login?: string | null;
      }>
    >("/admin/users"),
};

export const settingsApi = {
  getAll: () =>
    apiRequest<{
      settings: Record<string, Record<string, any>>;
      modes: { razorpay: string; whatsapp: string; email: string };
    }>("/settings"),
  put: (setting_key: string, setting_value: Record<string, any>) =>
    apiRequest<Record<string, any>>("/settings", { method: "PUT", body: { setting_key, setting_value } }),
};

export const publicStoreApi = {
  packages: () => apiRequest<PackageItem[]>("/public/packages", { auth: false }),
  templates: () => apiRequest<EbookTemplateItem[]>("/public/templates", { auth: false }),
  kundliPreview: (payload: Record<string, any>) =>
    apiRequest<Record<string, any>>("/public/kundli-preview", { method: "POST", body: payload, auth: false }),
  checkout: (payload: Record<string, any>) =>
    apiRequest<{
      order: OrderItem;
      payment: PaymentRecordItem;
      ebook: EbookBookItem;
      preview_url: string;
    }>("/public/checkout", { method: "POST", body: payload, auth: false }),
  orderStatus: (orderNumber: string) => apiRequest<OrderItem>(`/public/orders/${orderNumber}`, { auth: false }),
};
