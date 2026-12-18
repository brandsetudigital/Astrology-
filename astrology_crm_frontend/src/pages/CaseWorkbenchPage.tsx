import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { RefreshCw } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  astrologyApi,
  casesApi,
  consultationApi,
  customersApi,
  lifeAnalysisApi,
  remediesApi,
  reportsApi,
} from "../api/endpoints";
import { ApiError, downloadAuthorizedPdf } from "../api/client";
import type {
  CaseHistory,
  CaseItem,
  ConsultationScript,
  CustomerHistory,
  CustomerRemedy,
  ReportSummary,
} from "../types/api";
import { ErrorBanner, formatBirthTime, StatusBadge, SuccessBanner } from "../components/StatusBadge";
import { CaseKundliTab } from "../components/CaseKundliTab";
import { CaseLifeAnalysisTab } from "../components/CaseLifeAnalysisTab";
import { CaseRemediesReportsTab } from "../components/CaseRemediesReportsTab";

export function CaseWorkbenchPage() {
  const { caseId } = useParams<{ caseId: string }>();
  const { user } = useAuth();
  const isAstro = user?.role === "astrologer";

  const [caseItem, setCaseItem] = useState<CaseItem | null>(null);
  const [caseHist, setCaseHist] = useState<CaseHistory | null>(null);
  const [custHist, setCustHist] = useState<CustomerHistory | null>(null);
  const [astroResults, setAstroResults] = useState<Record<string, any> | null>(null);
  const [lifePayload, setLifePayload] = useState<Record<string, any> | null>(null);
  const [remedies, setRemedies] = useState<CustomerRemedy[]>([]);
  const [script, setScript] = useState<ConsultationScript | null>(null);
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [aiHistory, setAiHistory] = useState<Array<Record<string, any>>>([]);

  const [tab, setTab] = useState<"kundli" | "life" | "remedies" | "timeline">("kundli");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);

  async function optionalFetch<T>(fn: () => Promise<T>): Promise<T | null> {
    try {
      return await fn();
    } catch {
      return null;
    }
  }

  async function loadAll() {
    if (!caseId) return;
    setLoading(true);
    setErr(null);
    try {
      const c = await casesApi.get(caseId);
      setCaseItem(c);
      const [ch, cuh, res, life, rems, scr, rpts, aih] = await Promise.all([
        optionalFetch(() => casesApi.history(caseId)),
        optionalFetch(() => customersApi.history(c.customer_id)),
        optionalFetch(() => astrologyApi.getCaseResults(caseId)),
        optionalFetch(() => lifeAnalysisApi.getLatest(caseId)),
        optionalFetch(() => remediesApi.list(caseId)),
        optionalFetch(() => consultationApi.getScript(caseId)),
        optionalFetch(() => reportsApi.list(caseId)),
        optionalFetch(() => lifeAnalysisApi.aiHistory(caseId)),
      ]);
      setCaseHist(ch);
      setCustHist(cuh);
      setAstroResults(res);
      setLifePayload(life);
      setRemedies(rems?.remedies || []);
      setScript(scr);
      setReports(rpts?.reports || []);
      setAiHistory(aih?.interactions || []);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load case workbench");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadAll();
  }, [caseId]);

  async function runAction(tag: string, action: () => Promise<void>, successText: string) {
    setBusy(tag);
    setErr(null);
    setOk(null);
    try {
      await action();
      setOk(successText);
      await loadAll();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Operation failed");
    } finally {
      setBusy(null);
    }
  }

  async function handleDownloadPdf(reportId: string, previewInTab: boolean) {
    setErr(null);
    try {
      const { blob, filename } = await downloadAuthorizedPdf(reportId);
      const url = URL.createObjectURL(blob);
      if (previewInTab) {
        window.open(url, "_blank", "noopener,noreferrer");
      } else {
        const a = document.createElement("a");
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
      }
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "PDF download failed");
    }
  }

  if (loading && !caseItem) return <div className="card">Loading real case data from backend...</div>;
  if (!caseItem) return <ErrorBanner error={err || "Case not found"} />;

  const cust = custHist?.customer;

  return (
    <div className="grid" style={{ gap: "1rem" }}>
      <div className="card" style={{ borderTop: "4px solid var(--gold)" }}>
        <div className="between">
          <div>
            <div className="row">
              <strong style={{ fontSize: "1.15rem", color: "var(--navy)" }}>{caseItem.case_number}</strong>
              <StatusBadge value={caseItem.case_status} />
              <StatusBadge value={caseItem.priority} />
            </div>
            <h2 style={{ marginTop: "0.3rem", marginBottom: "0.2rem" }}>
              {cust ? `${cust.full_name} (${cust.customer_code})` : caseItem.customer_id}
            </h2>
            <div className="muted">
              DOB: {cust?.date_of_birth || "-"} • Time: {formatBirthTime(cust?.birth_time)} ({cust?.birth_time_accuracy || "-"}) • Place:{" "}
              {cust?.birth_place || "-"} • Lang: {caseItem.consultation_language.toUpperCase()}
            </div>
          </div>
          <div className="row">
            {cust && (
              <Link to={`/customers/${cust.id}`} className="btn btn-sm btn-secondary">
                Customer 360°
              </Link>
            )}
            <button type="button" className="btn btn-sm btn-secondary" onClick={loadAll} disabled={loading}>
              <RefreshCw size={14} /> Refresh
            </button>
          </div>
        </div>
        {caseItem.problem_summary && (
          <div className="card-ivory" style={{ marginTop: "0.75rem", fontSize: "0.86rem" }}>
            <strong>Case Summary:</strong> {caseItem.problem_summary}
          </div>
        )}
      </div>

      <ErrorBanner error={err} onClose={() => setErr(null)} />
      <SuccessBanner message={ok} onClose={() => setOk(null)} />

      <div className="tabs-bar">
        <button type="button" className={`tab-pill ${tab === "kundli" ? "active" : ""}`} onClick={() => setTab("kundli")}>
          1. Kundli Charts &amp; 19 Systems
        </button>
        <button type="button" className={`tab-pill ${tab === "life" ? "active" : ""}`} onClick={() => setTab("life")}>
          2. Sampoorna Jeevan Vishleshan
        </button>
        <button type="button" className={`tab-pill ${tab === "remedies" ? "active" : ""}`} onClick={() => setTab("remedies")}>
          3. Remedies, Script &amp; Hindi PDFs ({reports.length})
        </button>
        <button type="button" className={`tab-pill ${tab === "timeline" ? "active" : ""}`} onClick={() => setTab("timeline")}>
          4. Case Audit &amp; Intake History
        </button>
      </div>

      {tab === "kundli" && (
        <CaseKundliTab
          caseId={caseItem.id}
          isAstro={isAstro}
          customer={cust}
          astroResults={astroResults}
          lifePayload={lifePayload}
          remedies={remedies}
          reports={reports}
          busy={busy}
          onGenerateKundli={() =>
            void runAction(
              "kundli",
              async () => {
                await astrologyApi.runCaseKundli(caseItem.id);
              },
              "Janam Kundli computed and persisted."
            )
          }
          onGenerateAll19={(outerPlanets) =>
            void runAction(
              "all19",
              async () => {
                await astrologyApi.runCaseAllAstrology(caseItem.id, outerPlanets);
              },
              "Astrology run finished. Review each module’s status and warnings."
            )
          }
          onGenerateLifeAnalysis={() =>
            void runAction(
              "life",
              async () => {
                await lifeAnalysisApi.generate(caseItem.id, { language: caseItem.consultation_language });
              },
              "Sampoorna Jeevan Vishleshan generated."
            )
          }
          onGenerateRemedies={() =>
            void runAction(
              "remedies",
              async () => {
                await remediesApi.generate(caseItem.id, caseItem.consultation_language);
              },
              "Personalized Upay draft generated for Astrologer review."
            )
          }
          onApproveReport={() =>
            void runAction(
              "approve",
              async () => {
                await lifeAnalysisApi.approve(caseItem.id, { approve_draft_remedies: true });
              },
              "Life Analysis and eligible Upay approved."
            )
          }
          onGenerateBook={() =>
            void runAction(
              "book",
              async () => {
                await reportsApi.generateCustomerGuide(caseItem.id, {
                  start_date: new Date().toISOString().slice(0, 10),
                  duration_months: 6,
                  analysis_id: lifePayload?.analysis_id,
                  advanced: true,
                });
              },
              "Personalized A5 Sampoorna Jeevan Darshan Book generated."
            )
          }
          onDownloadPdf={(reportId) => void handleDownloadPdf(reportId, false)}
        />
      )}

      {tab === "life" && (
        <CaseLifeAnalysisTab
          isAstro={isAstro}
          lifePayload={lifePayload}
          aiHistory={aiHistory}
          busy={busy}
          onGenerateLife={(lang, question) =>
            void runAction(
              "life",
              async () => {
                await lifeAnalysisApi.generate(caseItem.id, { language: lang, question });
              },
              "Sampoorna Jeevan Vishleshan generated in DRAFT status."
            )
          }
          onAnalyzeProblems={(lang) =>
            void runAction(
              "problems",
              async () => {
                await lifeAnalysisApi.analyzeProblems(caseItem.id, lang);
              },
              "Customer problems analyzed."
            )
          }
          onAnalyzeQuestions={(questions, lang) =>
            void runAction(
              "questions",
              async () => {
                await lifeAnalysisApi.analyzeQuestions(caseItem.id, questions, lang);
              },
              "Customer questions analyzed individually."
            )
          }
          onAskAi={(question, lang) =>
            void runAction(
              "ai-ask",
              async () => {
                await lifeAnalysisApi.askAi(caseItem.id, question, lang);
              },
              "AI answer generated & stored in DRAFT."
            )
          }
          onReviewDecision={(decision, notes) =>
            void runAction(
              "review",
              async () => {
                await lifeAnalysisApi.review(caseItem.id, {
                  decision,
                  life_analysis_run_id: lifePayload?.analysis_id,
                  review_notes: notes || undefined,
                });
              },
              `Life Analysis marked ${decision}.`
            )
          }
          onApproveLife={(approveRemedies, notes) =>
            void runAction(
              "approve",
              async () => {
                await lifeAnalysisApi.approve(caseItem.id, {
                  life_analysis_run_id: lifePayload?.analysis_id,
                  approve_draft_remedies: approveRemedies,
                  review_notes: notes || "Approved by Astrologer",
                });
              },
              "Life Analysis APPROVED. Final customer PDF generation unlocked!"
            )
          }
        />
      )}

      {tab === "remedies" && (
        <CaseRemediesReportsTab
          isAstro={isAstro}
          remedies={remedies}
          script={script}
          reports={reports}
          busy={busy}
          onGenerateRemedies={(lang) =>
            void runAction(
              "remedies",
              async () => {
                await remediesApi.generate(caseItem.id, lang, 6);
              },
              "Eligible personalized remedies generated in DRAFT."
            )
          }
          onApproveRemedy={(rid) =>
            void runAction(
              "rem-app",
              async () => {
                await remediesApi.approve(caseItem.id, rid, "Approved by Astrologer");
              },
              "Remedy approved."
            )
          }
          onRejectRemedy={(rid) =>
            void runAction(
              "rem-rej",
              async () => {
                await remediesApi.reject(caseItem.id, rid, "Rejected by Astrologer");
              },
              "Remedy rejected."
            )
          }
          onGenerateScript={(lang) =>
            void runAction(
              "script",
              async () => {
                await consultationApi.generateScript(caseItem.id, lang);
              },
              "Consultation script generated in DRAFT."
            )
          }
          onSaveAndApproveScript={(summary, body, approve) =>
            void runAction(
              "script-save",
              async () => {
                await consultationApi.patchScript(caseItem.id, {
                  situation_summary: summary,
                  customer_friendly_script: body,
                  approve,
                });
              },
              approve ? "Consultation script approved." : "Consultation script draft updated."
            )
          }
          onRecordConsultation={(notes, lang, dur) =>
            void runAction(
              "consult-note",
              async () => {
                await consultationApi.recordNote(caseItem.id, {
                  summary_notes: notes,
                  language: lang,
                  consultation_duration_minutes: dur,
                });
              },
              "Consultation notes recorded."
            )
          }
          onCompleteCase={() =>
            void runAction(
              "complete",
              async () => {
                await consultationApi.completeCase(caseItem.id, "Consultation completed via web portal");
              },
              "Case marked CONSULTATION_COMPLETED."
            )
          }
          onGenerateReport={(kind, lang, draftPreview) =>
            void runAction(
              kind === "basic" ? "pdf-basic" : "pdf-life",
              async () => {
                if (kind === "basic") {
                  await reportsApi.generateKundli(caseItem.id, { language: lang, draft_preview: draftPreview });
                } else {
                  await reportsApi.generateLife(caseItem.id, { language: lang, draft_preview: draftPreview });
                }
              },
              `${kind === "basic" ? "Basic Kundli" : "Sampoorna Jeevan"} PDF generated cleanly!`
            )
          }
          guideApproved={lifePayload?.review_status === "approved"}
          onGenerateGuide={(startDate, duration, advanced) =>
            void runAction(
              "customer-guide",
              async () => {
                await reportsApi.generateCustomerGuide(caseItem.id, {
                  start_date: startDate, duration_months: duration, analysis_id: lifePayload?.analysis_id, advanced,
                });
              },
              "Customer Life Guide is ready to preview and download."
            )
          }
          onRegenerateReport={(rid, lang) =>
            void runAction(
              "pdf-regen",
              async () => {
                await reportsApi.regenerate(rid, { language: lang });
              },
              "Report regenerated with next version."
            )
          }
          onDownloadReport={(rid, preview) => void handleDownloadPdf(rid, preview)}
        />
      )}

      {tab === "timeline" && (
        <div className="grid-2">
          <div className="card">
            <h3>Case Status Transitions</h3>
            <div className="table-wrap" style={{ marginTop: "0.5rem" }}>
              <table>
                <thead>
                  <tr><th>When</th><th>From</th><th>To</th><th>Reason</th></tr>
                </thead>
                <tbody>
                  {(caseHist?.status_history || []).map((st) => (
                    <tr key={st.id}>
                      <td>{st.created_at.slice(0, 16).replace("T", " ")}</td>
                      <td>{st.from_status || "-"}</td>
                      <td><StatusBadge value={st.to_status} /></td>
                      <td>{st.reason || "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card">
            <h3>Customer Reported Problems ({custHist?.problems.length || 0})</h3>
            {(custHist?.problems || []).map((p) => (
              <div key={p.id} className="card-ivory" style={{ marginTop: "0.5rem" }}>
                <div className="between">
                  <strong>{p.problem_title}</strong>
                  <StatusBadge value={p.category} />
                </div>
                <div style={{ fontSize: "0.84rem", marginTop: "0.25rem" }}>{p.detailed_description}</div>
                <div className="muted" style={{ marginTop: "0.25rem" }}>Q: {p.customer_question}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
