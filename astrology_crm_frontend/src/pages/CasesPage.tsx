import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Filter, RefreshCw, UserCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { casesApi } from "../api/endpoints";
import { ApiError } from "../api/client";
import type { AstrologerSummary, CaseItem } from "../types/api";
import { ErrorBanner, StatusBadge, SuccessBanner } from "../components/StatusBadge";

const CASE_STATUSES = [
  "", "new", "details_pending", "details_completed", "assigned", "analysis_in_progress",
  "analysis_completed", "review_pending", "remedies_approved", "consultation_completed",
  "follow_up_pending", "closed", "cancelled",
];

export function CasesPage() {
  const { user } = useAuth();
  const [cases, setCases] = useState<CaseItem[]>([]);
  const [total, setTotal] = useState(0);
  const [astrologers, setAstrologers] = useState<AstrologerSummary[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const [assigningCase, setAssigningCase] = useState<CaseItem | null>(null);
  const [pickedAstro, setPickedAstro] = useState("");
  const [assignReason, setAssignReason] = useState("");

  async function loadData() {
    setLoading(true);
    setErr(null);
    try {
      const [cRes, aRes] = await Promise.all([
        casesApi.list({
          case_status: statusFilter || undefined,
          priority: priorityFilter || undefined,
          search: search.trim() || undefined,
          page: 1,
          page_size: 40,
        }),
        casesApi.listAstrologers(),
      ]);
      setCases(cRes.items);
      setTotal(cRes.total);
      setAstrologers(aRes);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load cases");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadData();
  }, [statusFilter, priorityFilter]);

  async function handleAssignSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!assigningCase || !pickedAstro) return;
    try {
      const fn = assigningCase.assigned_astrologer_id ? casesApi.reassign : casesApi.assign;
      await fn(assigningCase.id, pickedAstro, assignReason || undefined);
      setOk(`Case ${assigningCase.case_number} assigned cleanly.`);
      setAssigningCase(null);
      setPickedAstro("");
      setAssignReason("");
      await loadData();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to assign case");
    }
  }

  return (
    <div className="grid" style={{ gap: "1rem" }}>
      <div className="between">
        <div>
          <h1>Consultation Cases ({total})</h1>
          <p className="muted" style={{ margin: 0 }}>
            Real case queue, Astrologer workload assignments, and consultation lifecycle
          </p>
        </div>
        <div className="row">
          <button type="button" className="btn btn-secondary" onClick={loadData} disabled={loading}>
            <RefreshCw size={15} /> Refresh
          </button>
          <Link to="/customers" className="btn btn-primary">
            + Create From Customer
          </Link>
        </div>
      </div>

      <ErrorBanner error={err} onClose={() => setErr(null)} />
      <SuccessBanner message={ok} onClose={() => setOk(null)} />

      <div className="card">
        <form
          className="row"
          onSubmit={(e) => {
            e.preventDefault();
            void loadData();
          }}
        >
          <input
            style={{ flex: 1, minWidth: 200 }}
            placeholder="Search by case number or summary..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select style={{ width: 200 }} value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            {CASE_STATUSES.filter(Boolean).map((s) => (
              <option key={s} value={s}>
                {s.replace(/_/g, " ")}
              </option>
            ))}
          </select>
          <select style={{ width: 150 }} value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)}>
            <option value="">All Priorities</option>
            <option value="low">low</option>
            <option value="medium">medium</option>
            <option value="high">high</option>
            <option value="urgent">urgent</option>
          </select>
          <button type="submit" className="btn btn-secondary">
            <Filter size={15} /> Apply
          </button>
        </form>

        <div className="table-wrap" style={{ marginTop: "1rem" }}>
          <table>
            <thead>
              <tr>
                <th>Case #</th>
                <th>Type &amp; Lang</th>
                <th>Summary</th>
                <th>Priority</th>
                <th>Status</th>
                <th>Astrologer</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {cases.length === 0 ? (
                <tr>
                  <td colSpan={7} className="muted" style={{ textAlign: "center", padding: "1.4rem" }}>
                    {loading ? "Loading consultation cases..." : "No cases match current filters."}
                  </td>
                </tr>
              ) : (
                cases.map((c) => {
                  const astro = astrologers.find((a) => a.id === c.assigned_astrologer_id);
                  return (
                    <tr key={c.id}>
                      <td>
                        <strong>{c.case_number}</strong>
                        <div className="muted">{c.created_at.slice(0, 10)}</div>
                      </td>
                      <td>
                        {c.case_type.replace(/_/g, " ")}
                        <div className="muted">{c.consultation_language.toUpperCase()}</div>
                      </td>
                      <td style={{ maxWidth: 280 }}>{c.problem_summary || "-"}</td>
                      <td>
                        <StatusBadge value={c.priority} />
                      </td>
                      <td>
                        <StatusBadge value={c.case_status} />
                      </td>
                      <td>{astro ? astro.full_name : <span className="muted">Unassigned</span>}</td>
                      <td>
                        <div className="row">
                          <Link to={`/cases/${c.id}`} className="btn btn-sm btn-primary">
                            Workbench
                          </Link>
                          <Link to={`/customers/${c.customer_id}`} className="btn btn-sm btn-secondary">
                            Customer
                          </Link>
                          {user?.role === "telecaller" && (
                            <button
                              type="button"
                              className="btn btn-sm btn-gold"
                              onClick={() => {
                                setAssigningCase(c);
                                setPickedAstro(c.assigned_astrologer_id || astrologers[0]?.id || "");
                              }}
                            >
                              <UserCheck size={14} /> {c.assigned_astrologer_id ? "Reassign" : "Assign"}
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {assigningCase && (
        <div className="modal-backdrop">
          <div className="modal-panel" style={{ maxWidth: 460 }}>
            <div className="between" style={{ marginBottom: "0.75rem" }}>
              <h3>
                {assigningCase.assigned_astrologer_id ? "Reassign" : "Assign"} {assigningCase.case_number}
              </h3>
              <button type="button" className="btn btn-sm btn-secondary" onClick={() => setAssigningCase(null)}>
                Close
              </button>
            </div>
            <form onSubmit={handleAssignSubmit} className="grid">
              <div className="field">
                <label>Select Active Astrologer</label>
                <select required value={pickedAstro} onChange={(e) => setPickedAstro(e.target.value)}>
                  {astrologers.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.full_name} ({a.active_case_count} active)
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>Assignment Reason / Notes</label>
                <input value={assignReason} onChange={(e) => setAssignReason(e.target.value)} />
              </div>
              <button type="submit" className="btn btn-primary">
                Confirm Assignment
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
