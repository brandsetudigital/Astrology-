import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Lock, Sparkles, UserCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { ApiError } from "../api/client";

const DEV_TEST_ACCOUNTS: Array<{ label: string; role: string; email: string; password: string }> = [
  {
    label: "Telecaller Test User",
    role: "TELECALLER",
    email: "telecaller@astrocrm.local",
    password: "StrongPassword123!",
  },
  {
    label: "Astrologer Test User",
    role: "ASTROLOGER",
    email: "astrologer@astrocrm.local",
    password: "StrongPassword123!",
  },
];

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    try {
      localStorage.removeItem("ideologyby_osho_saved_logins");
    } catch {
      // Browser storage can be disabled.
    }
  }, []);

  async function executeLogin(targetEmail: string, targetPass: string) {
    setError(null);
    setSubmitting(true);
    try {
      await login(targetEmail.trim(), targetPass);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Authentication failed. Check backend server & credentials.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    await executeLogin(email, password);
  }

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "1.5rem",
        background: "linear-gradient(135deg, #091b33 0%, #0f294a 55%, #1e3a5f 100%)",
      }}
    >
      <div className="card" style={{ maxWidth: 480, width: "100%", borderTop: "4px solid var(--gold)", padding: "2rem" }}>
        <div style={{ textAlign: "center", marginBottom: "1.35rem" }}>
          <div
            style={{
              width: 52,
              height: 52,
              borderRadius: "50%",
              background: "var(--gold-pale)",
              border: "2px solid var(--gold)",
              display: "inline-flex",
              alignItems: "center",
              justifyContent: "center",
              marginBottom: "0.75rem",
            }}
          >
            <Sparkles size={24} color="#b8860b" />
          </div>
          <h1 style={{ fontSize: "1.45rem", marginBottom: "0.2rem" }}>ideologyby_osho</h1>
          <p className="muted" style={{ margin: 0 }}>
            Internal Vedic Astrology &amp; Sampoorna Jeevan Vishleshan CRM
          </p>
        </div>

        {error && <div className="alert alert-err">{error}</div>}

        <form onSubmit={handleSubmit} className="grid">
          <div className="field">
            <label htmlFor="loginEmail">Staff Email</label>
            <input
              id="loginEmail"
              type="email"
              required
              autoComplete="username"
              placeholder="telecaller@astrocrm.local or astrologer@astrocrm.local"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="loginPass">Password</label>
            <input
              id="loginPass"
              type="password"
              required
              autoComplete="current-password"
              placeholder="Enter staff password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-primary" disabled={submitting} style={{ marginTop: "0.25rem" }}>
            <Lock size={16} /> {submitting ? "Signing in..." : "Sign In to Staff Portal"}
          </button>
        </form>

        {import.meta.env.DEV && (
          <div className="card-ivory" style={{ marginTop: "1rem", fontSize: "0.8rem" }}>
            <div style={{ fontWeight: 700, color: "var(--navy)", marginBottom: "0.45rem" }}>
              <UserCheck size={14} style={{ verticalAlign: "middle" }} /> Quick Testing Login (Live Backend DB)
            </div>
            <div className="grid-2" style={{ gap: "0.5rem" }}>
              {DEV_TEST_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  className="btn btn-sm btn-gold"
                  disabled={submitting}
                  onClick={() => {
                    setEmail(acc.email);
                    setPassword(acc.password);
                    void executeLogin(acc.email, acc.password);
                  }}
                >
                  Login {acc.role}
                </button>
              ))}
            </div>
            <div className="muted" style={{ marginTop: "0.5rem", fontSize: "0.75rem" }}>
              <div>Telecaller: <code>telecaller@astrocrm.local</code> / <code>StrongPassword123!</code></div>
              <div>Astrologer: <code>astrologer@astrocrm.local</code> / <code>StrongPassword123!</code></div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
