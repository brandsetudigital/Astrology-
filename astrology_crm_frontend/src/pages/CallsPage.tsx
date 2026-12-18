import React, { useEffect, useState } from "react";
import { CalendarPlus, PhoneIncoming } from "lucide-react";
import { callsApi, casesApi, customersApi, followUpsApi } from "../api/endpoints";
import { ApiError } from "../api/client";
import type { CallLog, CaseItem, Customer, FollowUp } from "../types/api";
import { ErrorBanner, StatusBadge, SuccessBanner } from "../components/StatusBadge";

export function CallsPage() {
  const [calls, setCalls] = useState<CallLog[]>([]);
  const [followUps, setFollowUps] = useState<FollowUp[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [cases, setCases] = useState<CaseItem[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);

  // Call log form
  const [callCust, setCallCust] = useState("");
  const [callCase, setCallCase] = useState("");
  const [callType, setCallType] = useState("outbound");
  const [callStatus, setCallStatus] = useState("connected");
  const [callSummary, setCallSummary] = useState("");
  const [callResp, setCallResp] = useState("");

  // Follow-up form
  const [fuCust, setFuCust] = useState("");
  const [fuCase, setFuCase] = useState("");
  const [fuDate, setFuDate] = useState(new Date().toISOString().slice(0, 10));
  const [fuReason, setFuReason] = useState("");

  async function loadAll() {
    setErr(null);
    try {
      const [cl, fu, cu, ca] = await Promise.all([
        callsApi.list({ page: 1, page_size: 25 }),
        followUpsApi.list({ page: 1, page_size: 25 }),
        customersApi.list("", 1, 50),
        casesApi.list({ page: 1, page_size: 50 }),
      ]);
      setCalls(cl.items);
      setFollowUps(fu.items);
      setCustomers(cu.items);
      setCases(ca.items);
      if (!callCust && cu.items[0]) setCallCust(cu.items[0].id);
      if (!fuCust && cu.items[0]) setFuCust(cu.items[0].id);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load calls/follow-ups");
    }
  }

  useEffect(() => {
    void loadAll();
  }, []);

  async function handleLogCall(e: React.FormEvent) {
    e.preventDefault();
    if (!callCust) return;
    setErr(null);
    try {
      await callsApi.create({
        customer_id: callCust,
        case_id: callCase || undefined,
        call_type: callType,
        call_start_time: new Date().toISOString(),
        call_status: callStatus,
        call_summary: callSummary,
        customer_response: callResp || undefined,
      });
      setOk("Call logged cleanly.");
      setCallSummary("");
      setCallResp("");
      await loadAll();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to log call");
    }
  }

  async function handleCreateFollowUp(e: React.FormEvent) {
    e.preventDefault();
    if (!fuCust) return;
    setErr(null);
    try {
      await followUpsApi.create({
        customer_id: fuCust,
        case_id: fuCase || undefined,
        follow_up_date: fuDate,
        reason: fuReason,
      });
      setOk("Follow-up scheduled.");
      setFuReason("");
      await loadAll();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to schedule follow-up");
    }
  }

  async function handleMarkFollowUp(id: string, status: string) {
    try {
      await followUpsApi.update(id, { status, outcome: `Marked ${status} from CRM UI` });
      setOk(`Follow-up updated to ${status}.`);
      await loadAll();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Update failed");
    }
  }

  return (
    <div className="grid" style={{ gap: "1.2rem" }}>
      <h1>Calls &amp; Follow-Ups Management</h1>
      <ErrorBanner error={err} onClose={() => setErr(null)} />
      <SuccessBanner message={ok} onClose={() => setOk(null)} />

      <div className="grid-2">
        <div className="card">
          <h3>
            <PhoneIncoming size={17} style={{ verticalAlign: "middle" }} /> Log Customer / Consultation Call
          </h3>
          <form onSubmit={handleLogCall} className="grid" style={{ marginTop: "0.75rem" }}>
            <div className="grid-2">
              <div className="field">
                <label>Customer *</label>
                <select required value={callCust} onChange={(e) => setCallCust(e.target.value)}>
                  {customers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.full_name} ({c.customer_code})
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>Related Case</label>
                <select value={callCase} onChange={(e) => setCallCase(e.target.value)}>
                  <option value="">-- Optional --</option>
                  {cases
                    .filter((ca) => ca.customer_id === callCust)
                    .map((ca) => (
                      <option key={ca.id} value={ca.id}>
                        {ca.case_number}
                      </option>
                    ))}
                </select>
              </div>
            </div>
            <div className="grid-2">
              <div className="field">
                <label>Call Type</label>
                <select value={callType} onChange={(e) => setCallType(e.target.value)}>
                  <option value="outbound">outbound</option>
                  <option value="inbound">inbound</option>
                  <option value="follow_up">follow_up</option>
                  <option value="consultation">consultation</option>
                </select>
              </div>
              <div className="field">
                <label>Status</label>
                <select value={callStatus} onChange={(e) => setCallStatus(e.target.value)}>
                  <option value="connected">connected</option>
                  <option value="not_connected">not_connected</option>
                  <option value="busy">busy</option>
                  <option value="callback_requested">callback_requested</option>
                  <option value="consultation_completed">consultation_completed</option>
                </select>
              </div>
            </div>
            <div className="field">
              <label>Call Summary *</label>
              <textarea required minLength={2} rows={2} value={callSummary} onChange={(e) => setCallSummary(e.target.value)} />
            </div>
            <div className="field">
              <label>Customer Response</label>
              <input value={callResp} onChange={(e) => setCallResp(e.target.value)} />
            </div>
            <button type="submit" className="btn btn-primary">
              Save Call Log
            </button>
          </form>
        </div>

        <div className="card">
          <h3>
            <CalendarPlus size={17} style={{ verticalAlign: "middle" }} /> Schedule Customer Follow-Up
          </h3>
          <form onSubmit={handleCreateFollowUp} className="grid" style={{ marginTop: "0.75rem" }}>
            <div className="grid-2">
              <div className="field">
                <label>Customer *</label>
                <select required value={fuCust} onChange={(e) => setFuCust(e.target.value)}>
                  {customers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.full_name} ({c.customer_code})
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>Related Case</label>
                <select value={fuCase} onChange={(e) => setFuCase(e.target.value)}>
                  <option value="">-- Optional --</option>
                  {cases
                    .filter((ca) => ca.customer_id === fuCust)
                    .map((ca) => (
                      <option key={ca.id} value={ca.id}>
                        {ca.case_number}
                      </option>
                    ))}
                </select>
              </div>
            </div>
            <div className="field">
              <label>Follow-Up Date *</label>
              <input type="date" required value={fuDate} onChange={(e) => setFuDate(e.target.value)} />
            </div>
            <div className="field">
              <label>Reason *</label>
              <textarea required minLength={2} rows={2} value={fuReason} onChange={(e) => setFuReason(e.target.value)} />
            </div>
            <button type="submit" className="btn btn-gold">
              Schedule Follow-Up
            </button>
          </form>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h3>Recent Call Logs</h3>
          <div className="table-wrap" style={{ marginTop: "0.75rem" }}>
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Type</th>
                  <th>Status</th>
                  <th>Summary</th>
                </tr>
              </thead>
              <tbody>
                {calls.map((c) => (
                  <tr key={c.id}>
                    <td>{c.call_start_time.slice(0, 16).replace("T", " ")}</td>
                    <td>{c.call_type}</td>
                    <td>
                      <StatusBadge value={c.call_status} />
                    </td>
                    <td>{c.call_summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <h3>Follow-Ups Queue</h3>
          <div className="table-wrap" style={{ marginTop: "0.75rem" }}>
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Reason</th>
                  <th>Status</th>
                  <th>Update</th>
                </tr>
              </thead>
              <tbody>
                {followUps.map((f) => (
                  <tr key={f.id}>
                    <td>{f.follow_up_date}</td>
                    <td>{f.reason}</td>
                    <td>
                      <StatusBadge value={f.status} />
                    </td>
                    <td>
                      {f.status === "scheduled" && (
                        <div className="row">
                          <button type="button" className="btn btn-sm btn-ok" onClick={() => handleMarkFollowUp(f.id, "completed")}>
                            Done
                          </button>
                          <button type="button" className="btn btn-sm btn-danger" onClick={() => handleMarkFollowUp(f.id, "cancelled")}>
                            Cancel
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
