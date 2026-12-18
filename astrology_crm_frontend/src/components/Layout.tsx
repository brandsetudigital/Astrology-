import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  BookOpen,
  Briefcase,
  Calculator,
  Clock,
  Compass,
  CreditCard,
  FileCheck,
  FileText,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Mail,
  MessageCircle,
  Moon,
  Orbit,
  Package,
  Palette,
  PanelLeftClose,
  PanelLeftOpen,
  PhoneCall,
  Receipt,
  Settings,
  ShoppingBag,
  Sparkles,
  Sun,
  UserCog,
  Users,
  Wand2,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { authApi } from "../api/endpoints";
import { ApiError } from "../api/client";

export function Layout() {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const [collapsed, setCollapsed] = useState(false);
  const [pwOpen, setPwOpen] = useState(false);
  const [currPw, setCurrPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [pwMsg, setPwMsg] = useState<string | null>(null);
  const [pwErr, setPwErr] = useState<string | null>(null);

  if (!user) return null;
  const isAstro = user.role === "astrologer" || user.role === "super_admin";

  async function handleLogout() {
    await logout();
    navigate("/login");
  }

  async function handleChangePw(e: React.FormEvent) {
    e.preventDefault();
    setPwErr(null);
    setPwMsg(null);
    try {
      const res = await authApi.changePassword(currPw, newPw);
      setPwMsg(res.message || "Password updated");
      setCurrPw("");
      setNewPw("");
    } catch (err) {
      setPwErr(err instanceof ApiError ? err.message : "Failed to update password");
    }
  }

  const linkClass = ({ isActive }: { isActive: boolean }) => `nav-link ${isActive ? "active" : ""}`;

  return (
    <div className="app-shell">
      <aside className={`sidebar ${collapsed ? "collapsed" : ""}`}>
        <div className="sidebar-brand">
          {!collapsed && (
            <div>
              <h2>ideologyby_osho</h2>
              <p>Vedic AI eBook &amp; CRM</p>
            </div>
          )}
          <button
            type="button"
            className="btn btn-sm btn-secondary"
            style={{ padding: "0.35rem", background: "rgba(255,255,255,0.1)", color: "#f8e7b0", borderColor: "rgba(212,175,55,0.35)" }}
            title={collapsed ? "Expand Sidebar" : "Collapse Sidebar"}
            onClick={() => setCollapsed((c) => !c)}
          >
            {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
          </button>
        </div>

        <div className="nav-section-label">Overview &amp; CRM</div>
        <NavLink to="/dashboard" end className={linkClass} title="Dashboard">
          <LayoutDashboard size={16} /> <span className="nav-text">Dashboard</span>
        </NavLink>
        <NavLink to="/customers" className={linkClass} title="Customers">
          <Users size={16} /> <span className="nav-text">Customers</span>
        </NavLink>
        <NavLink to="/cases" className={linkClass} title="Consultation Cases">
          <Briefcase size={16} /> <span className="nav-text">Consultation Cases</span>
        </NavLink>
        <NavLink to="/calls" className={linkClass} title="Calls & Follow-Ups">
          <PhoneCall size={16} /> <span className="nav-text">Calls &amp; Follow-Ups</span>
        </NavLink>

        {isAstro && (
          <>
            <div className="nav-section-label">Vedic Kundali &amp; Astrology</div>
            <NavLink to="/kundali/generate" className={linkClass} title="Generate Kundali">
              <Compass size={16} /> <span className="nav-text">Generate Kundali</span>
            </NavLink>
            <NavLink to="/kundali/analysis" className={linkClass} title="Kundali Analysis">
              <Sparkles size={16} /> <span className="nav-text">Kundali Analysis</span>
            </NavLink>
            <NavLink to="/kundali/planets" className={linkClass} title="Planetary Positions">
              <Orbit size={16} /> <span className="nav-text">Planetary Positions</span>
            </NavLink>
            <NavLink to="/kundali/dasha" className={linkClass} title="Dasha Analysis">
              <Clock size={16} /> <span className="nav-text">Dasha Analysis</span>
            </NavLink>
            <NavLink to="/kundali/gochar" className={linkClass} title="Gochar Analysis">
              <Activity size={16} /> <span className="nav-text">Gochar Analysis</span>
            </NavLink>
            <NavLink to="/life-analysis" className={linkClass} title="Life Analysis">
              <BookOpen size={16} /> <span className="nav-text">Life Analysis</span>
            </NavLink>
            <NavLink to="/calculators" className={linkClass} title="19-System Calculators">
              <Calculator size={16} /> <span className="nav-text">19-System Lab</span>
            </NavLink>
          </>
        )}

        <div className="nav-section-label">{isAstro ? "AI eBooks & Packages" : "eBooks (Delivery)"}</div>
        {isAstro && (
          <NavLink to="/ebooks/generate" className={linkClass} title="Generate eBook">
            <Wand2 size={16} /> <span className="nav-text">Generate eBook</span>
          </NavLink>
        )}
        <NavLink to="/ebooks" end className={linkClass} title="All eBooks">
          <FileText size={16} /> <span className="nav-text">All eBooks</span>
        </NavLink>
        {isAstro && (
          <>
            <NavLink to="/ebooks/templates" className={linkClass} title="eBook Templates">
              <Palette size={16} /> <span className="nav-text">eBook Templates</span>
            </NavLink>
            <NavLink to="/packages" className={linkClass} title="Packages and Pricing">
              <Package size={16} /> <span className="nav-text">Packages &amp; Pricing</span>
            </NavLink>
          </>
        )}

        <div className="nav-section-label">Sales &amp; Delivery</div>
        <NavLink to="/orders" className={linkClass} title="Orders">
          <ShoppingBag size={16} /> <span className="nav-text">Orders</span>
        </NavLink>
        <NavLink to="/payments" className={linkClass} title="Payments">
          <CreditCard size={16} /> <span className="nav-text">Payments</span>
        </NavLink>
        <NavLink to="/invoices" className={linkClass} title="Invoices">
          <Receipt size={16} /> <span className="nav-text">Invoices</span>
        </NavLink>
        <NavLink to="/delivery/whatsapp" className={linkClass} title="WhatsApp Delivery">
          <MessageCircle size={16} /> <span className="nav-text">WhatsApp Delivery</span>
        </NavLink>
        <NavLink to="/delivery/email" className={linkClass} title="Email Delivery">
          <Mail size={16} /> <span className="nav-text">Email Delivery</span>
        </NavLink>

        <div className="nav-section-label">{isAstro ? "Admin & Telemetry" : "Customer Portal"}</div>
        {isAstro && (
          <>
            <NavLink to="/analytics" className={linkClass} title="Reports & Analytics">
              <BarChart3 size={16} /> <span className="nav-text">Reports &amp; Analytics</span>
            </NavLink>
            <NavLink to="/users" className={linkClass} title="User Management">
              <UserCog size={16} /> <span className="nav-text">User Management</span>
            </NavLink>
            <NavLink to="/settings" className={linkClass} title="Settings & Providers">
              <Settings size={16} /> <span className="nav-text">Settings &amp; Providers</span>
            </NavLink>
          </>
        )}
        <NavLink to="/store" className={linkClass} title="Public Customer Storefront">
          <ShoppingBag size={16} /> <span className="nav-text">Public Storefront</span>
        </NavLink>

        <div style={{ marginTop: "auto", paddingTop: "0.85rem", borderTop: "1px solid rgba(212,175,55,0.28)" }}>
          {!collapsed && (
            <>
              <div style={{ fontSize: "0.82rem", fontWeight: 700, color: "#f8e7b0" }}>{user.full_name}</div>
              <div style={{ fontSize: "0.72rem", color: "#cbd5e1", marginBottom: "0.55rem" }}>
                {isAstro ? "ASTROLOGER" : "TELECALLER"} • {user.employee_code}
              </div>
            </>
          )}
          <div className="row" style={{ justifyContent: collapsed ? "center" : "flex-start" }}>
            {!collapsed && (
              <button
                type="button"
                className="btn btn-sm btn-secondary"
                style={{ flex: 1, background: "rgba(255,255,255,0.08)", color: "#fff", borderColor: "rgba(255,255,255,0.18)" }}
                onClick={() => setPwOpen(true)}
              >
                <KeyRound size={13} /> Password
              </button>
            )}
            <button type="button" className="btn btn-sm btn-danger" title="Logout" onClick={handleLogout}>
              <LogOut size={13} /> {!collapsed && "Logout"}
            </button>
          </div>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="row">
            <FileCheck size={18} color="#d4af37" />
            <strong style={{ fontSize: "0.94rem" }}>ideologyby_osho — AI Vedic eBook &amp; Astrology Platform</strong>
          </div>
          <div className="row">
            <button type="button" className="btn btn-sm btn-secondary" onClick={toggleTheme} title="Toggle Light/Dark Theme">
              {theme === "dark" ? <Sun size={14} /> : <Moon size={14} />}
              {theme === "dark" ? "Light" : "Dark"}
            </button>
            <span className="badge badge-info">{user.role}</span>
            <span className="muted">{user.email}</span>
          </div>
        </header>

        <main className="page-content">
          <Outlet />
        </main>
      </div>

      {pwOpen && (
        <div className="modal-backdrop">
          <div className="modal-panel" style={{ maxWidth: 420 }}>
            <div className="between" style={{ marginBottom: "0.75rem" }}>
              <h3>Change Staff Password</h3>
              <button type="button" className="btn btn-sm btn-secondary" onClick={() => setPwOpen(false)}>
                Close
              </button>
            </div>
            {pwErr && <div className="alert alert-err">{pwErr}</div>}
            {pwMsg && <div className="alert alert-ok">{pwMsg}</div>}
            <form onSubmit={handleChangePw} className="grid">
              <div className="field">
                <label>Current Password</label>
                <input type="password" required value={currPw} onChange={(e) => setCurrPw(e.target.value)} />
              </div>
              <div className="field">
                <label>New Password (min 8 chars)</label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={newPw}
                  onChange={(e) => setNewPw(e.target.value)}
                />
              </div>
              <button type="submit" className="btn btn-primary">
                Update Password
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
