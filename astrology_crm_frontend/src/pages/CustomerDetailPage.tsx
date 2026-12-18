import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Briefcase, FileUp, MapPin, ShieldCheck } from "lucide-react";
import { casesApi, customersApi, locationsApi } from "../api/endpoints";
import { ApiError } from "../api/client";
import type { AstrologerSummary, BirthTimeAccuracy, CustomerHistory } from "../types/api";
import { ErrorBanner, normalizeBirthTimeInput, StatusBadge, SuccessBanner } from "../components/StatusBadge";

const PROBLEM_CATEGORIES = [
  "career", "job", "promotion", "business", "finance", "marriage", "relationship",
  "family", "education", "property", "health_concerns", "foreign_travel",
  "general_life_analysis", "graha_dosha", "remedies", "numerology", "palmistry",
  "vastu", "dream_interpretation", "other",
];

const CONSENT_TYPES = ["data_processing", "image_processing", "ai_analysis", "report_sharing"];
const DOC_TYPES = [
  "left_palm", "right_palm", "palm_closeup", "front_face", "side_face",
  "existing_kundli", "vastu_floor_plan", "supporting_document", "previous_report", "previous_remedies",
];

export function CustomerDetailPage() {
  const { customerId } = useParams<{ customerId: string }>();
  const navigate = useNavigate();
  const [data, setData] = useState<CustomerHistory | null>(null);
  const [astrologers, setAstrologers] = useState<AstrologerSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);

  // Problem intake
  const [probCat, setProbCat] = useState("career");
  const [probTitle, setProbTitle] = useState("");
  const [probDesc, setProbDesc] = useState("");
  const [probQ, setProbQ] = useState("");

  // Birth profile correction
  const [bpDob, setBpDob] = useState("");
  const [bpTime, setBpTime] = useState("");
  const [bpAcc, setBpAcc] = useState<BirthTimeAccuracy>("exact");
  const [bpPlace, setBpPlace] = useState("");
  const [bpLat, setBpLat] = useState("");
  const [bpLon, setBpLon] = useState("");
  const [bpTz, setBpTz] = useState("Asia/Kolkata");
  const [bpReason, setBpReason] = useState("");

  // Case create
  const [caseType, setCaseType] = useState("complete_life_analysis");
  const [caseLang, setCaseLang] = useState("hi");
  const [casePriority, setCasePriority] = useState("medium");
  const [caseAstroId, setCaseAstroId] = useState("");
  const [caseSummary, setCaseSummary] = useState("");

  // Document upload
  const [docType, setDocType] = useState("left_palm");
  const [docFile, setDocFile] = useState<File | null>(null);
  const [docNotes, setDocNotes] = useState("");

  async function loadHistory() {
    if (!customerId) return;
    setLoading(true);
    setErr(null);
    try {
      const [h, astros] = await Promise.all([customersApi.history(customerId), casesApi.listAstrologers()]);
      setData(h);
      setAstrologers(astros);
      const c = h.customer;
      setBpDob(c.date_of_birth || "");
      setBpTime(normalizeBirthTimeInput(c.birth_time));
      setBpAcc(c.birth_time_accuracy);
      setBpPlace(c.birth_place || "");
      setBpLat(c.latitude != null ? String(c.latitude) : "");
      setBpLon(c.longitude != null ? String(c.longitude) : "");
      setBpTz(c.iana_timezone || "Asia/Kolkata");
      setCaseLang(c.preferred_language || "hi");
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load customer history");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadHistory();
  }, [customerId]);

  async function handleAddProblem(e: React.FormEvent) {
    e.preventDefault();
    if (!customerId) return;
    setErr(null);
    try {
      await customersApi.addProblem(customerId, {
        category: probCat,
        problem_title: probTitle,
        detailed_description: probDesc,
        customer_question: probQ,
      });
      setOk("Problem & customer question recorded.");
      setProbTitle("");
      setProbDesc("");
      setProbQ("");
      await loadHistory();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to record problem");
    }
  }

  async function handleResolvePlace() {
    if (!bpPlace.trim()) return;
    try {
      const r = await locationsApi.resolve(bpPlace.trim());
      setBpLat(String(r.latitude));
      setBpLon(String(r.longitude));
      setBpTz(r.iana_timezone);
      if (r.display_name) setBpPlace(r.display_name);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to resolve location");
    }
  }

  async function handleAddBirthProfile(e: React.FormEvent) {
    e.preventDefault();
    if (!customerId) return;
    setErr(null);
    try {
      await customersApi.addBirthProfile(customerId, {
        date_of_birth: bpDob,
        birth_time: bpAcc === "unknown" ? null : normalizeBirthTimeInput(bpTime) || null,
        birth_time_accuracy: bpAcc,
        birth_place: bpPlace,
        latitude: Number(bpLat),
        longitude: Number(bpLon),
        iana_timezone: bpTz,
        correction_reason: bpReason || "Verified birth intake update",
      });
      setOk("Versioned birth profile & UTC conversion saved.");
      await loadHistory();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to save birth profile");
    }
  }

  async function handleConsentDecision(consentType: string, granted: boolean) {
    if (!customerId) return;
    try {
      await customersApi.recordConsent(customerId, { consent_type: consentType, granted });
      setOk(`Consent '${consentType}' recorded.`);
      await loadHistory();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to record consent");
    }
  }

  async function handleUploadDoc(e: React.FormEvent) {
    e.preventDefault();
    if (!customerId || !docFile) return;
    const fd = new FormData();
    fd.append("file", docFile);
    fd.append("document_type", docType);
    if (docNotes.trim()) fd.append("notes", docNotes.trim());
    try {
      await customersApi.uploadDocument(customerId, fd);
      setOk("Document uploaded to secure backend storage.");
      setDocFile(null);
      setDocNotes("");
      await loadHistory();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Upload failed (verify image_processing consent if uploading photos)");
    }
  }

  async function handleCreateCase(e: React.FormEvent) {
    e.preventDefault();
    if (!customerId) return;
    try {
      const created = await casesApi.create({
        customer_id: customerId,
        case_type: caseType,
        priority: casePriority,
        consultation_language: caseLang,
        problem_summary: caseSummary || undefined,
        assigned_astrologer_id: caseAstroId || undefined,
      });
      navigate(`/cases/${created.id}`);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to create case");
    }
  }

  if (loading && !data) return <div className="card">Loading customer profile from backend...</div>;
  if (!data) return <ErrorBanner error={err || "Customer not found"} />;

  const c = data.customer;
  const latestConsent = (consentType: string) => data.consents.find((decision) => decision.consent_type === consentType);

  return (
    <div className="grid" style={{ gap: "1.2rem" }}>
      <div className="between">
        <div>
          <div className="muted">Customer 360° • {c.customer_code}</div>
          <h1>{c.full_name}</h1>
          <div className="row muted">
            <span>Mobile: {c.mobile_number}</span>
            <span>• Lang: {c.preferred_language}</span>
            <span>• Calls: {data.call_count}</span>
            <span>• Follow-ups: {data.follow_up_count}</span>
          </div>
        </div>
        <div className="row">
          <Link to={`/kundali/generate?customerId=${c.id}`} className="btn btn-gold btn-sm">
            Pandit-ji Kundli &amp; Upay
          </Link>
          {data.case_ids.map((cid, i) => (
            <Link key={cid} to={`/cases/${cid}`} className="btn btn-primary btn-sm">
              Open Case #{i + 1}
            </Link>
          ))}
        </div>
      </div>

      <ErrorBanner error={err} onClose={() => setErr(null)} />
      <SuccessBanner message={ok} onClose={() => setOk(null)} />

      <div className="grid-2">
        {/* Birth Profile Update */}
        <div className="card">
          <h3>Versioned Birth Profile &amp; Historical UTC</h3>
          <div className="muted" style={{ marginBottom: "0.75rem" }}>
            Current Coords: {c.latitude ?? "N/A"}, {c.longitude ?? "N/A"} ({c.iana_timezone || "No TZ"}) • UTC:{" "}
            {c.utc_birth_datetime || "Not computed"}
          </div>
          <form onSubmit={handleAddBirthProfile} className="grid">
            <div className="grid-3">
              <div className="field">
                <label>DOB *</label>
                <input type="date" required value={bpDob} onChange={(e) => setBpDob(e.target.value)} />
              </div>
              <div className="field">
                <label>Accuracy</label>
                <select value={bpAcc} onChange={(e) => setBpAcc(e.target.value as BirthTimeAccuracy)}>
                  <option value="exact">exact</option>
                  <option value="estimated">estimated</option>
                  <option value="unknown">unknown</option>
                </select>
              </div>
              <div className="field">
                <label>Time (HH:MM)</label>
                <input type="time" disabled={bpAcc === "unknown"} value={bpTime} onChange={(e) => setBpTime(e.target.value)} />
              </div>
            </div>
            <div className="field">
              <label>Birth Place *</label>
              <div className="row">
                <input style={{ flex: 1 }} required value={bpPlace} onChange={(e) => setBpPlace(e.target.value)} />
                <button type="button" className="btn btn-secondary btn-sm" onClick={handleResolvePlace}>
                  <MapPin size={14} /> Resolve
                </button>
              </div>
            </div>
            <div className="grid-3">
              <div className="field">
                <label>Lat *</label>
                <input type="number" step="0.0001" required value={bpLat} onChange={(e) => setBpLat(e.target.value)} />
              </div>
              <div className="field">
                <label>Lon *</label>
                <input type="number" step="0.0001" required value={bpLon} onChange={(e) => setBpLon(e.target.value)} />
              </div>
              <div className="field">
                <label>IANA TZ *</label>
                <input required value={bpTz} onChange={(e) => setBpTz(e.target.value)} />
              </div>
            </div>
            <div className="field">
              <label>Correction / Reason</label>
              <input value={bpReason} placeholder="e.g., Family confirmed hospital birth record" onChange={(e) => setBpReason(e.target.value)} />
            </div>
            <button type="submit" className="btn btn-primary">
              Save Versioned Birth Profile
            </button>
          </form>
        </div>

        {/* Create Consultation Case */}
        <div className="card">
          <h3>
            <Briefcase size={17} style={{ verticalAlign: "middle" }} /> Create &amp; Assign Consultation Case
          </h3>
          <form onSubmit={handleCreateCase} className="grid" style={{ marginTop: "0.75rem" }}>
            <div className="grid-3">
              <div className="field">
                <label>Case Type</label>
                <select value={caseType} onChange={(e) => setCaseType(e.target.value)}>
                  <option value="complete_life_analysis">Complete Life Analysis</option>
                  <option value="general_consultation">General Consultation</option>
                  <option value="kundli_milan">Kundli Milan</option>
                  <option value="career_and_business">Career &amp; Business</option>
                  <option value="remedies_review">Remedies Review</option>
                </select>
              </div>
              <div className="field">
                <label>Language</label>
                <select value={caseLang} onChange={(e) => setCaseLang(e.target.value)}>
                  <option value="hi">Hindi (hi)</option>
                  <option value="hinglish">Hinglish</option>
                  <option value="en">English (en)</option>
                </select>
              </div>
              <div className="field">
                <label>Priority</label>
                <select value={casePriority} onChange={(e) => setCasePriority(e.target.value)}>
                  <option value="low">low</option>
                  <option value="medium">medium</option>
                  <option value="high">high</option>
                  <option value="urgent">urgent</option>
                </select>
              </div>
            </div>
            <div className="field">
              <label>Assign Astrologer (Live Workload)</label>
              <select value={caseAstroId} onChange={(e) => setCaseAstroId(e.target.value)}>
                <option value="">-- Assign later --</option>
                {astrologers.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.full_name} ({a.employee_code}) — {a.active_case_count} active cases
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>Problem Summary</label>
              <textarea rows={2} value={caseSummary} onChange={(e) => setCaseSummary(e.target.value)} />
            </div>
            <button type="submit" className="btn btn-gold">
              Create Consultation Case
            </button>
          </form>
        </div>
      </div>

      {/* Consents & Document Uploads */}
      <div className="grid-2">
        <div className="card">
          <h3>
            <ShieldCheck size={17} style={{ verticalAlign: "middle" }} /> Explicit Customer Consents
          </h3>
          <div className="row" style={{ marginTop: "0.75rem" }}>
            {CONSENT_TYPES.map((ct) => {
              const decision = latestConsent(ct);
              const has = !!decision?.granted && !decision.revoked_at;
              return (
                <button
                  key={ct}
                  type="button"
                  className={`btn btn-sm ${has ? "btn-ok" : "btn-secondary"}`}
                  onClick={() => void handleConsentDecision(ct, !has)}
                >
                  {has ? "Revoke " : "Grant "}
                  {ct.replace(/_/g, " ")}
                </button>
              );
            })}
          </div>
          <h4 style={{ marginTop: "1rem", marginBottom: "0.4rem" }}>Uploaded Documents / Photos</h4>
          {data.documents.length === 0 ? (
            <div className="muted">No documents uploaded yet.</div>
          ) : (
            <ul style={{ margin: 0, paddingLeft: "1.1rem", fontSize: "0.84rem" }}>
              {data.documents.map((d) => (
                <li key={d.id}>
                  <strong>{d.document_type}</strong> — {d.file_name} ({Math.round(d.file_size_bytes / 1024)} KB)
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="card">
          <h3>
            <FileUp size={17} style={{ verticalAlign: "middle" }} /> Upload Optional Palm / Face / Floor Plan
          </h3>
          <form onSubmit={handleUploadDoc} className="grid" style={{ marginTop: "0.75rem" }}>
            <div className="grid-2">
              <div className="field">
                <label>Document Type</label>
                <select value={docType} onChange={(e) => setDocType(e.target.value)}>
                  {DOC_TYPES.map((dt) => (
                    <option key={dt} value={dt}>
                      {dt}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>File</label>
                <input type="file" required onChange={(e) => setDocFile(e.target.files?.[0] ?? null)} />
              </div>
            </div>
            <div className="field">
              <label>Notes</label>
              <input value={docNotes} onChange={(e) => setDocNotes(e.target.value)} />
            </div>
            <button type="submit" className="btn btn-secondary">
              Upload Document
            </button>
          </form>
        </div>
      </div>

      {/* Customer Problems & Questions */}
      <div className="card">
        <h3>Customer Reported Problems &amp; Questions ({data.problems.length})</h3>
        <div className="grid-2" style={{ marginTop: "0.75rem" }}>
          <form onSubmit={handleAddProblem} className="grid">
            <div className="grid-2">
              <div className="field">
                <label>Category</label>
                <select value={probCat} onChange={(e) => setProbCat(e.target.value)}>
                  {PROBLEM_CATEGORIES.map((pc) => (
                    <option key={pc} value={pc}>
                      {pc}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>Title *</label>
                <input required minLength={2} value={probTitle} onChange={(e) => setProbTitle(e.target.value)} />
              </div>
            </div>
            <div className="field">
              <label>Detailed Description *</label>
              <textarea required minLength={5} rows={2} value={probDesc} onChange={(e) => setProbDesc(e.target.value)} />
            </div>
            <div className="field">
              <label>Customer Question *</label>
              <input required minLength={3} value={probQ} onChange={(e) => setProbQ(e.target.value)} />
            </div>
            <button type="submit" className="btn btn-primary">
              + Record Problem &amp; Question
            </button>
          </form>

          <div className="grid" style={{ alignContent: "start" }}>
            {data.problems.map((p) => (
              <div key={p.id} className="card-ivory">
                <div className="between">
                  <strong>{p.problem_title}</strong>
                  <StatusBadge value={p.category} />
                </div>
                <div style={{ fontSize: "0.84rem", marginTop: "0.3rem" }}>{p.detailed_description}</div>
                <div className="muted" style={{ marginTop: "0.35rem" }}>
                  <strong>Q:</strong> {p.customer_question}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
