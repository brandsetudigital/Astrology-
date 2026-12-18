import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Compass,
  CreditCard,
  RefreshCw,
  Send,
  UserPlus,
  Wand2,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAuth } from "../context/AuthContext";
import { analyticsApi, casesApi, customersApi, dashboardApi, followUpsApi, integrationsApi } from "../api/endpoints";
import { ApiError } from "../api/client";
import type {
  AnalyticsSummary,
  AstrologerDashboard,
  CaseItem,
  Customer,
  FollowUp,
  TelecallerDashboard,
} from "../types/api";
import { ErrorBanner, StatusBadge } from "../components/StatusBadge";

const CHART_COLORS = ["#d4af37", "#321b69", "#172554", "#15803d", "#b91c1c", "#64748b"];

export function DashboardPage() {
  const { user } = useAuth();
  const [teleDash, setTeleDash] = useState<TelecallerDashboard | null>(null);
  const [astroDash, setAstroDash] = useState<AstrologerDashboard | null>(null);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [custTotal, setCustTotal] = useState(0);
  const [cases, setCases] = useState<CaseItem[]>([]);
  const [caseTotal, setCaseTotal] = useState(0);
  const [followUps, setFollowUps] = useState<FollowUp[]>([]);
  const [usageSummary, setUsageSummary] = useState<Array<{ provider: string; total_calls: number }>>([]);
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);

  async function loadAll() {
    if (!user) return;
    setLoading(true);
    setErr(null);
    try {
      const isTeleRole = user.role === "telecaller";
      const [custRes, caseRes, fuRes, usageRes, roleDash, analyticsRes] = await Promise.all([
        customersApi.list("", 1, 8),
        casesApi.list({ page: 1, page_size: 20 }),
        followUpsApi.list({ status: "scheduled", page: 1, page_size: 8 }),
        isTeleRole ? Promise.resolve({ summary_by_provider: [] }) : integrationsApi.usage(20).catch(() => ({ summary_by_provider: [] })),
        isTeleRole ? dashboardApi.telecaller() : dashboardApi.astrologer(),
        isTeleRole ? Promise.resolve(null) : analyticsApi.summary().catch(() => null),
      ]);
      setCustomers(custRes.items);
      setCustTotal(custRes.total);
      setCases(caseRes.items);
      setCaseTotal(caseRes.total);
      setFollowUps(fuRes.items);
      setUsageSummary(usageRes.summary_by_provider || []);
      setAnalytics(analyticsRes);
      if (user.role === "telecaller") {
        setTeleDash(roleDash as TelecallerDashboard);
      } else {
        setAstroDash(roleDash as AstrologerDashboard);
      }
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load dashboard data from backend.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadAll();
  }, [user?.id, user?.role]);

  if (!user) return null;
  const isTele = user.role === "telecaller";

  const statusMap = isTele ? teleDash?.cases_by_status || {} : astroDash?.cases_by_status || {};
  const statusChartData = Object.entries(statusMap).map(([name, value]) => ({
    name: name.replace(/_/g, " "),
    value,
  }));

  const priorityCounts = cases.reduce<Record<string, number>>((acc, c) => {
    acc[c.priority] = (acc[c.priority] || 0) + 1;
    return acc;
  }, {});
  const priorityChartData = Object.entries(priorityCounts).map(([name, count]) => ({ name, count }));

  const todayStr = new Date().toISOString().slice(0, 10);
  const todaysCustomers = customers.filter((c) => c.created_at.slice(0, 10) === todayStr).length;
  const completedReports = (statusMap["remedies_approved"] || 0) + (statusMap["consultation_completed"] || 0);
  const pendingReports = Math.max(0, caseTotal - completedReports);

  return (
    <div className="grid" style={{ gap: "1.2rem" }}>
      {/* Cosmic Hero Header + Quick Actions */}
      <div className="cosmic-hero">
        <div className="between">
          <div>
            <div style={{ fontSize: "0.75rem", color: "#d4af37", fontWeight: 700, letterSpacing: "0.08em", textTransform: "uppercase" }}>
              ideologyby_osho • {isTele ? "Sales & Telecaller Workspace" : "Astrologer & eBook Production Desk"}
            </div>
            <h1 style={{ marginTop: "0.2rem", marginBottom: "0.25rem" }}>
              Welcome back, {user.full_name}
            </h1>
            <p style={{ margin: 0, color: "#cbd5e1", fontSize: "0.86rem" }}>
              Real-time backend analytics from PostgreSQL/SQLite. Zero fake revenue or synthetic numbers.
            </p>
          </div>
          <button type="button" className="btn btn-secondary" onClick={loadAll} disabled={loading}>
            <RefreshCw size={15} /> {loading ? "Syncing..." : "Sync Live Data"}
          </button>
        </div>

        <div className="row" style={{ marginTop: "1rem" }}>
          <Link to="/customers" className="btn btn-gold btn-sm">
            <UserPlus size={14} /> Add New Customer
          </Link>
          {!isTele && (
            <>
              <Link to="/kundali/generate" className="btn btn-secondary btn-sm">
                <Compass size={14} /> Generate Kundali
              </Link>
              <Link to="/ebooks/generate" className="btn btn-secondary btn-sm">
                <Wand2 size={14} /> Generate eBook
              </Link>
            </>
          )}
          <Link to="/orders" className="btn btn-secondary btn-sm">
            <CreditCard size={14} /> {isTele ? "Create Order / Payment" : "Orders"}
          </Link>
          <Link to="/delivery/whatsapp" className="btn btn-secondary btn-sm">
            <Send size={14} /> Send Report
          </Link>
        </div>
      </div>

      <ErrorBanner error={err} onClose={() => setErr(null)} />

      {/* Live Backend KPI Cards + Explicit Commerce Pending Cards */}
      <div className="grid-4">
        <div className="stat-card">
          <div className="stat-label">Accessible Customers</div>
          <div className="stat-value">{custTotal}</div>
          <div className="muted">Today in page: {todaysCustomers}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">{isTele ? "Total Cases" : "Assigned Cases"}</div>
          <div className="stat-value">{isTele ? teleDash?.total_cases ?? caseTotal : astroDash?.total_assigned_cases ?? caseTotal}</div>
          <div className="muted">Approved / Done: {completedReports}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Pending Analysis / Review</div>
          <div className="stat-value">{isTele ? pendingReports : astroDash?.pending_review_count ?? pendingReports}</div>
          <div className="muted">Follow-ups due today: {isTele ? teleDash?.due_today_follow_ups ?? 0 : astroDash?.due_today_follow_ups ?? 0}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">{isTele ? "Calls Logged" : "Provider API Calls"}</div>
          <div className="stat-value">
            {isTele ? teleDash?.calls_logged ?? 0 : usageSummary.reduce((s, x) => s + x.total_calls, 0)}
          </div>
          <div className="muted">Live telemetry from DB</div>
        </div>
      </div>

      {!isTele && (
        <div className="grid-4">
          <div className="stat-card" style={{ borderTopColor: "#d4af37" }}>
            <div className="stat-label">Total Revenue (INR)</div>
            <div className="stat-value">
              ₹{(analytics?.total_revenue_inr ?? 0).toLocaleString("en-IN")}
            </div>
            <div className="muted">
              Monthly: ₹{(analytics?.monthly_revenue_inr ?? 0).toLocaleString("en-IN")} • Today: ₹{(analytics?.todays_revenue_inr ?? 0).toLocaleString("en-IN")}
            </div>
          </div>
          <div className="stat-card" style={{ borderTopColor: "#321b69" }}>
            <div className="stat-label">Paid vs Pending eBooks</div>
            <div className="stat-value">
              {analytics?.paid_ebooks ?? 0} / {analytics?.pending_payments ?? 0}
            </div>
            <div className="muted">
              Total eBooks generated: {analytics?.total_ebooks ?? 0} ({analytics?.sandbox_modes.razorpay ?? "sandbox"})
            </div>
          </div>
          <div className="stat-card" style={{ borderTopColor: "#15803d" }}>
            <div className="stat-label">WhatsApp / Email Deliveries</div>
            <div className="stat-value">{analytics?.successful_deliveries ?? 0}</div>
            <div className="muted">
              Failed: {analytics?.failed_deliveries ?? 0} • Mode: {analytics?.sandbox_modes.whatsapp ?? "sandbox"}
            </div>
          </div>
          <div className="stat-card" style={{ borderTopColor: "#172554" }}>
            <div className="stat-label">Scheduled Follow-Ups</div>
            <div className="stat-value">{astroDash?.scheduled_follow_ups ?? 0}</div>
            <div className="muted">Live CRM follow-up queue</div>
          </div>
        </div>
      )}

      {/* Live Backend Charts (Recharts) */}
      <div className={isTele ? "grid-2" : "grid-3"}>
        <div className="card">
          <h3>Report &amp; Case Pipeline</h3>
          {statusChartData.length === 0 ? (
            <div className="muted" style={{ padding: "2rem 0" }}>No case status records yet.</div>
          ) : (
            <div style={{ width: "100%", height: 220 }}>
              <ResponsiveContainer>
                <PieChart>
                  <Pie data={statusChartData} dataKey="value" nameKey="name" outerRadius={78} label>
                    {statusChartData.map((_, i) => (
                      <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="card">
          <h3>Cases by Priority</h3>
          {priorityChartData.length === 0 ? (
            <div className="muted" style={{ padding: "2rem 0" }}>No active case priorities yet.</div>
          ) : (
            <div style={{ width: "100%", height: 220 }}>
              <ResponsiveContainer>
                <BarChart data={priorityChartData}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                  <XAxis dataKey="name" />
                  <YAxis allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#d4af37" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {!isTele && (
          <div className="card">
            <h3>Astrology Provider API Calls</h3>
            {usageSummary.length === 0 ? (
              <div className="muted" style={{ padding: "2rem 0" }}>No provider call telemetry logged yet.</div>
            ) : (
              <div style={{ width: "100%", height: 220 }}>
                <ResponsiveContainer>
                  <BarChart data={usageSummary}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                    <XAxis dataKey="provider" />
                    <YAxis allowDecimals={false} />
                    <Tooltip />
                    <Bar dataKey="total_calls" fill="#321b69" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Recent Customers & Recent Cases */}
      <div className="grid-2">
        <div className="card">
          <div className="between" style={{ marginBottom: "0.7rem" }}>
            <h3>Recent Customers</h3>
            <Link to="/customers" className="btn btn-sm btn-secondary">All Customers</Link>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Code</th><th>Name</th><th>Birth Place</th><th>Action</th></tr>
              </thead>
              <tbody>
                {customers.slice(0, 6).map((c) => (
                  <tr key={c.id}>
                    <td><code>{c.customer_code}</code></td>
                    <td><strong>{c.full_name}</strong><div className="muted">{c.date_of_birth || "-"}</div></td>
                    <td>{c.birth_place || "-"}</td>
                    <td><Link to={`/customers/${c.id}`} className="btn btn-sm btn-primary">Profile</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <div className="between" style={{ marginBottom: "0.7rem" }}>
            <h3>Recent Consultation &amp; Report Activities</h3>
            <Link to="/cases" className="btn btn-sm btn-secondary">All Cases</Link>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Case #</th><th>Type</th><th>Status</th><th>Action</th></tr>
              </thead>
              <tbody>
                {cases.slice(0, 6).map((c) => (
                  <tr key={c.id}>
                    <td><strong>{c.case_number}</strong><div className="muted">{c.consultation_language.toUpperCase()}</div></td>
                    <td>{c.case_type.replace(/_/g, " ")}</td>
                    <td><StatusBadge value={c.case_status} /></td>
                    <td><Link to={`/cases/${c.id}`} className="btn btn-sm btn-gold">Open</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {followUps.length > 0 && (
        <div className="card">
          <h3>Upcoming Scheduled Follow-Ups</h3>
          <div className="table-wrap" style={{ marginTop: "0.6rem" }}>
            <table>
              <thead><tr><th>Date</th><th>Reason</th><th>Status</th></tr></thead>
              <tbody>
                {followUps.map((f) => (
                  <tr key={f.id}>
                    <td><strong>{f.follow_up_date}</strong> {f.follow_up_time || ""}</td>
                    <td>{f.reason}</td>
                    <td><StatusBadge value={f.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
