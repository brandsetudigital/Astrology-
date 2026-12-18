import React, { useState } from "react";
import { Check, Download, Eye, FileText, RefreshCw, ScrollText, X } from "lucide-react";
import type { ConsultationScript, CustomerRemedy, ReportSummary } from "../types/api";
import { StatusBadge } from "./StatusBadge";

interface Props {
  isAstro: boolean;
  remedies: CustomerRemedy[];
  script: ConsultationScript | null;
  reports: ReportSummary[];
  busy: string | null;
  onGenerateRemedies: (lang: string) => void;
  onApproveRemedy: (id: string) => void;
  onRejectRemedy: (id: string) => void;
  onGenerateScript: (lang: string) => void;
  onSaveAndApproveScript: (summary: string, body: string, approve: boolean) => void;
  onRecordConsultation: (notes: string, lang: string, duration?: number) => void;
  onCompleteCase: () => void;
  onGenerateReport: (kind: "basic" | "life", lang: string, draftPreview: boolean) => void;
  guideApproved: boolean;
  onGenerateGuide: (startDate: string, duration: 3 | 6 | 12, advanced: boolean) => void;
  onRegenerateReport: (reportId: string, lang: string) => void;
  onDownloadReport: (reportId: string, previewInTab: boolean) => void;
}

export function CaseRemediesReportsTab({
  isAstro,
  remedies,
  script,
  reports,
  busy,
  onGenerateRemedies,
  onApproveRemedy,
  onRejectRemedy,
  onGenerateScript,
  onSaveAndApproveScript,
  onRecordConsultation,
  onCompleteCase,
  onGenerateReport,
  guideApproved,
  onGenerateGuide,
  onRegenerateReport,
  onDownloadReport,
}: Props) {
  const [lang, setLang] = useState("hi");
  const [guideStart, setGuideStart] = useState(() => {
    const today = new Date();
    const month = String(today.getMonth() + 1).padStart(2, "0");
    const day = String(today.getDate()).padStart(2, "0");
    return `${today.getFullYear()}-${month}-${day}`;
  });
  const [advancedBook, setAdvancedBook] = useState(false);
  const [guideDuration, setGuideDuration] = useState<3 | 6 | 12>(6);
  const [draftPreview, setDraftPreview] = useState(false);
  const [scriptSummary, setScriptSummary] = useState(script?.situation_summary || "");
  const [scriptBody, setScriptBody] = useState(script?.customer_friendly_script || "");
  const [consultNotes, setConsultNotes] = useState("");
  const [consultDur, setConsultDur] = useState("25");
  React.useEffect(() => {
    if (script) {
      setScriptSummary(script.situation_summary);
      setScriptBody(script.customer_friendly_script);
    }
  }, [script?.id, script?.situation_summary, script?.customer_friendly_script]);

  return (
    <div className="grid" style={{ gap: "1.2rem" }}>
      {/* Section 1: Personalized Remedies */}
      <div className="card">
        <div className="between" style={{ marginBottom: "0.75rem" }}>
          <div>
            <h3>Personalized Traditional Remedies ({remedies.length})</h3>
            <div className="muted">Deduplicated rule-verified Mantra, Daan, Seva, Lal Kitab &amp; Numerology remedies.</div>
          </div>
          {isAstro && (
            <div className="row">
              <select style={{ width: 130 }} value={lang} onChange={(e) => setLang(e.target.value)}>
                <option value="hi">Hindi (hi)</option>
                <option value="hinglish">Hinglish</option>
                <option value="en">English (en)</option>
              </select>
              <button type="button" className="btn btn-primary" disabled={!!busy} onClick={() => onGenerateRemedies(lang)}>
                {busy === "remedies" ? "Generating..." : "Generate Eligible Remedies"}
              </button>
            </div>
          )}
        </div>

        {remedies.length === 0 ? (
          <div className="muted">No remedies generated or approved yet.</div>
        ) : (
          <div className="grid-2">
            {remedies.map((r) => (
              <div key={r.id} className="card-ivory">
                <div className="between">
                  <strong>{r.remedy_name}</strong>
                  <StatusBadge value={r.approval_status} />
                </div>
                <div className="muted" style={{ marginBottom: "0.35rem" }}>
                  {r.remedy_type} • {r.related_planet_or_rule} • {r.estimated_cost || "Free/Optional"}
                </div>
                <div style={{ fontSize: "0.84rem" }}>
                  <div><strong>Purpose:</strong> {r.traditional_purpose}</div>
                  {r.mantra_text && <div><strong>Mantra:</strong> {r.mantra_text} ({r.repetition_count || "-"})</div>}
                  <div><strong>Instructions:</strong> {r.instructions}</div>
                  <div><strong>Precautions:</strong> {r.precautions}</div>
                  {r.alternative_remedy && <div><strong>Free Alternative:</strong> {r.alternative_remedy}</div>}
                  <div className="muted" style={{ marginTop: "0.25rem" }}>Source: {r.source_reference}</div>
                </div>
                {isAstro && (
                  <div className="row" style={{ marginTop: "0.6rem" }}>
                    <button
                      type="button"
                      className="btn btn-sm btn-ok"
                      disabled={!!busy || r.approval_status === "approved"}
                      onClick={() => onApproveRemedy(r.id)}
                    >
                      <Check size={14} /> Approve
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm btn-danger"
                      disabled={!!busy || r.approval_status === "rejected"}
                      onClick={() => onRejectRemedy(r.id)}
                    >
                      <X size={14} /> Reject
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Section 2: PDF Kundli & Complete Life Reports */}
      <div className="card">
        <div className="between" style={{ marginBottom: "0.75rem" }}>
          <div>
            <h3>
              <FileText size={18} style={{ verticalAlign: "middle" }} /> ideologyby_osho — Kundli &amp; Life PDF Reports
            </h3>
            <div className="muted">
              Generates live multi-page Unicode Hindi/Hinglish/English PDFs with vector Kundli charts directly from backend.
            </div>
          </div>
          {isAstro && (
            <div className="row">
              <label className="row" style={{ fontSize: "0.82rem", cursor: "pointer" }}>
                <input
                  type="checkbox"
                  style={{ width: "auto" }}
                  checked={draftPreview}
                  onChange={(e) => setDraftPreview(e.target.checked)}
                />
                <span>Draft Preview</span>
              </label>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={!!busy}
                onClick={() => onGenerateReport("basic", lang, draftPreview)}
              >
                {busy === "pdf-basic" ? "Rendering..." : "Generate Basic Kundli PDF"}
              </button>
              <button
                type="button"
                className="btn btn-gold"
                disabled={!!busy}
                onClick={() => onGenerateReport("life", lang, draftPreview)}
              >
                {busy === "pdf-life" ? "Rendering 20p PDF..." : "Generate Sampoorna Jeevan PDF"}
              </button>
            </div>
          )}
        </div>

        {isAstro && (
          <div className="card-ivory" style={{ marginBottom: "0.85rem" }}>
            <div className="between">
              <div>
                <strong>Customer Life Guide</strong>
                <div className="muted">22–25 page Hindi PDF with personal guidance and practical next steps.</div>
                {!guideApproved && <div className="muted">Approve the life analysis to generate the customer copy.</div>}
              </div>
              <div className="row">
                <label className="field">Edition start
                  <input type="date" value={guideStart} onChange={(event) => setGuideStart(event.target.value)} />
                </label>
                <label className="field">Edition duration
                  <select value={guideDuration} onChange={(event) => setGuideDuration(Number(event.target.value) as 3 | 6 | 12)}>
                    <option value={3}>3 months</option>
                    <option value={6}>6 months</option>
                    <option value={12}>12 months</option>
                  </select>
                </label>
                <label className="field">Book format
                  <select value={advancedBook ? "advanced" : "guide"} onChange={(e) => setAdvancedBook(e.target.value === "advanced")}>
                    <option value="guide">Customer Life Guide</option>
                    <option value="advanced">Advanced Astrology Book</option>
                  </select>
                </label>
                <button type="button" className="btn btn-gold" disabled={!!busy || !guideApproved || !guideStart}
                  onClick={() => onGenerateGuide(guideStart, guideDuration, advancedBook)}>
                  {busy === "customer-guide" ? "Generating..." : "Generate Customer PDF"}
                </button>
              </div>
            </div>
          </div>
        )}

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Report #</th>
                <th>Type</th>
                <th>Lang / Ver</th>
                <th>File Size</th>
                <th>Snapshot</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {reports.length === 0 ? (
                <tr>
                  <td colSpan={6} className="muted" style={{ textAlign: "center", padding: "1.1rem" }}>
                    No accessible PDF reports generated yet.
                  </td>
                </tr>
              ) : (
                reports.map((rep) => (
                  <tr key={rep.id}>
                    <td>
                      <strong>{rep.report_number}</strong>
                      <div className="muted">{rep.created_at.slice(0, 16).replace("T", " ")}</div>
                    </td>
                    <td>{rep.report_type === "personalized_book" && rep.language === "hi" ? (rep.template_key?.endsWith("_advanced") ? "Advanced Astrology Book" : "Customer Life Guide") : rep.report_type}</td>
                    <td>
                      {rep.language.toUpperCase()} • v{rep.version}
                    </td>
                    <td>{Math.round(rep.file_size_bytes / 1024)} KB</td>
                    <td>
                      <StatusBadge value={rep.is_approved_snapshot ? "approved" : "draft"} />
                    </td>
                    <td>
                      <div className="row">
                        <button
                          type="button"
                          className="btn btn-sm btn-primary"
                          onClick={() => onDownloadReport(rep.id, true)}
                        >
                          <Eye size={14} /> Preview
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm btn-secondary"
                          onClick={() => onDownloadReport(rep.id, false)}
                        >
                          <Download size={14} /> {rep.language === "hi" ? "PDF डाउनलोड करें" : "Download PDF"}
                        </button>
                        {isAstro && (
                          <button
                            type="button"
                            className="btn btn-sm btn-secondary"
                            disabled={!!busy}
                            onClick={() => onRegenerateReport(rep.id, rep.report_type === "personalized_book" ? rep.language : lang)}
                          >
                            <RefreshCw size={14} /> Regen
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Section 3: Consultation Script & Final Notes */}
      {isAstro && (
        <div className="grid-2">
          <div className="card">
            <div className="between" style={{ marginBottom: "0.65rem" }}>
              <h3>
                <ScrollText size={17} style={{ verticalAlign: "middle" }} /> Consultation Script
              </h3>
              <button type="button" className="btn btn-sm btn-secondary" disabled={!!busy} onClick={() => onGenerateScript(lang)}>
                Generate Script
              </button>
            </div>
            <div className="grid">
              <div className="field">
                <label>Situation Summary</label>
                <textarea rows={2} value={scriptSummary} onChange={(e) => setScriptSummary(e.target.value)} />
              </div>
              <div className="field">
                <label>Customer-Friendly Explanation Script</label>
                <textarea rows={5} value={scriptBody} onChange={(e) => setScriptBody(e.target.value)} />
              </div>
              <div className="row">
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={!!busy || !script}
                  onClick={() => onSaveAndApproveScript(scriptSummary, scriptBody, false)}
                >
                  Save Draft Script
                </button>
                <button
                  type="button"
                  className="btn btn-ok btn-sm"
                  disabled={!!busy || !script}
                  onClick={() => onSaveAndApproveScript(scriptSummary, scriptBody, true)}
                >
                  Approve Script
                </button>
              </div>
            </div>
          </div>

          <div className="card">
            <h3>Consultation Notes &amp; Case Completion</h3>
            <div className="grid" style={{ marginTop: "0.65rem" }}>
              <div className="field">
                <label>Session Summary Notes (min 5 chars)</label>
                <textarea
                  rows={4}
                  placeholder="Record what was communicated to the customer during live consultation..."
                  value={consultNotes}
                  onChange={(e) => setConsultNotes(e.target.value)}
                />
              </div>
              <div className="field">
                <label>Duration (Minutes)</label>
                <input type="number" min={1} max={300} value={consultDur} onChange={(e) => setConsultDur(e.target.value)} />
              </div>
              <div className="row">
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={!!busy || consultNotes.trim().length < 5}
                  onClick={() => {
                    onRecordConsultation(consultNotes.trim(), lang, Number(consultDur) || undefined);
                    setConsultNotes("");
                  }}
                >
                  Save Consultation Note
                </button>
                <button type="button" className="btn btn-gold" disabled={!!busy} onClick={onCompleteCase}>
                  Mark Consultation Completed
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
