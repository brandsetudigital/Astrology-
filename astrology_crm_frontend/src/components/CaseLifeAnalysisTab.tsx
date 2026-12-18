import React, { useState } from "react";
import { CheckCircle2, MessageSquarePlus, Sparkles } from "lucide-react";
import { StatusBadge } from "./StatusBadge";

interface Props {
  isAstro: boolean;
  lifePayload: Record<string, any> | null;
  aiHistory: Array<Record<string, any>>;
  busy: string | null;
  onGenerateLife: (lang: string, question?: string) => void;
  onAnalyzeProblems: (lang: string) => void;
  onAnalyzeQuestions: (questions: string[], lang: string) => void;
  onAskAi: (question: string, lang: string) => void;
  onReviewDecision: (decision: "under_review" | "rejected", notes: string) => void;
  onApproveLife: (approveRemedies: boolean, notes: string) => void;
}

export function CaseLifeAnalysisTab({
  isAstro,
  lifePayload,
  aiHistory,
  busy,
  onGenerateLife,
  onAnalyzeProblems,
  onAnalyzeQuestions,
  onAskAi,
  onReviewDecision,
  onApproveLife,
}: Props) {
  const [lang, setLang] = useState("hi");
  const [focusQ, setFocusQ] = useState("");
  const [subTab, setSubTab] = useState<"summary" | "past" | "present" | "future" | "problems" | "questions" | "success">("summary");
  const [newQuestions, setNewQuestions] = useState("");
  const [aiQuestion, setAiQuestion] = useState("");
  const [reviewNotes, setReviewNotes] = useState("");
  const [approveRems, setApproveRems] = useState(true);

  const reviewStatus = lifePayload?.review_status || lifePayload?.status;
  const general = lifePayload?.general_life_analysis || {};
  const pastItems: Array<Record<string, any>> = lifePayload?.past_analysis || lifePayload?.past_period_analysis || [];
  const present = lifePayload?.present_analysis || lifePayload?.present_period_analysis || {};
  const futureMap: Record<string, Array<Record<string, any>>> = lifePayload?.future_analysis || {};
  const areas: Array<Record<string, any>> = lifePayload?.life_area_analysis || [];
  const problems: Array<Record<string, any>> = lifePayload?.problem_analyses || [];
  const qas: Array<Record<string, any>> = lifePayload?.question_answers || [];
  const successList: Array<Record<string, any>> = lifePayload?.success_guidance || [];
  const actionPlan: Array<Record<string, any>> = lifePayload?.practical_action_plan || [];

  return (
    <div className="grid" style={{ gap: "1rem" }}>
      {isAstro && (
        <div className="card">
          <div className="between" style={{ marginBottom: "0.75rem" }}>
            <div>
              <h3>Sampoorna Jeevan Vishleshan — Complete Life Analysis Engine</h3>
              <div className="muted">
                All AI/Life syntheses begin in DRAFT until Astrologer approval.
              </div>
            </div>
            {reviewStatus && <StatusBadge value={reviewStatus} />}
          </div>
          <div className="row">
            <select style={{ width: 150 }} value={lang} onChange={(e) => setLang(e.target.value)}>
              <option value="hi">Hindi (hi)</option>
              <option value="hinglish">Hinglish</option>
              <option value="en">English (en)</option>
            </select>
            <input
              style={{ flex: 1, minWidth: 240 }}
              placeholder="Optional primary consultation question..."
              value={focusQ}
              onChange={(e) => setFocusQ(e.target.value)}
            />
            <button
              type="button"
              className="btn btn-primary"
              disabled={!!busy}
              onClick={() => onGenerateLife(lang, focusQ.trim() || undefined)}
            >
              <Sparkles size={15} /> {busy === "life" ? "Synthesizing..." : "Generate Life Analysis (DRAFT)"}
            </button>
          </div>
        </div>
      )}

      {!lifePayload ? (
        <div className="card-ivory">
          {isAstro
            ? "No Sampoorna Jeevan Vishleshan generated yet for this case."
            : "Approved Complete Life Analysis is not available yet (Telecallers only see Astrologer-approved reports)."}
        </div>
      ) : (
        <>
          <div className="tabs-bar">
            {(
              [
                ["summary", "Executive & 8 Life Areas"],
                ["past", `Past (${pastItems.length})`],
                ["present", "Present & Gochar"],
                ["future", "Future Horizons"],
                ["problems", `Problems (${problems.length})`],
                ["questions", `Questions & AI (${qas.length})`],
                ["success", "Success & Action Plan"],
              ] as const
            ).map(([k, label]) => (
              <button
                key={k}
                type="button"
                className={`tab-pill ${subTab === k ? "active" : ""}`}
                onClick={() => setSubTab(k)}
              >
                {label}
              </button>
            ))}
          </div>

          {subTab === "summary" && (
            <div className="grid" style={{ gap: "1rem" }}>
              <div className="card-ivory">
                <div className="between">
                  <strong>Executive Summary (v{lifePayload.version ?? 1})</strong>
                  <StatusBadge value={reviewStatus} />
                </div>
                <p style={{ marginBottom: 0 }}>{lifePayload.combined_summary || "-"}</p>
              </div>

              {Object.keys(general).length > 0 && (
                <div className="card">
                  <h3>General Life 10 Pillars</h3>
                  <div className="grid-2" style={{ marginTop: "0.75rem" }}>
                    {Object.entries(general).map(([k, val]) => (
                      <div key={k} className="card-ivory">
                        <strong style={{ textTransform: "capitalize" }}>{k.replace(/_/g, " ")}</strong>
                        <div style={{ fontSize: "0.86rem", marginTop: "0.25rem" }}>{String(val)}</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {areas.length > 0 && (
                <div className="card">
                  <h3>Life Areas Deep Dive</h3>
                  <div className="grid-2" style={{ marginTop: "0.75rem" }}>
                    {areas.map((a, idx) => (
                      <div key={idx} className="card-ivory">
                        <strong>{a.area_title || a.area_key}</strong>
                        <p style={{ fontSize: "0.85rem", margin: "0.35rem 0" }}>{a.summary}</p>
                        {(a.traditional_themes || []).map((theme: string, i: number) => <p key={i}>{theme}</p>)}
                        {a.verification_status && <details>
                          <summary>Calculation and source evidence</summary>
                          <div>{a.divisional_factors?.chart || "D1"} · {a.divisional_factors?.ascendant || "Unavailable"}</div>
                          <div>Run {a.calculation_run_id || "Unavailable"}</div>
                          <div>{a.verification_status.replace(/_/g, " ")}</div>
                          {(a.source_references || []).map((r: any) => <div key={r.rule_id}>
                            {[r.rule_code, r.reference_book, r.edition, r.reference_location].filter(Boolean).join(" · ")}
                          </div>)}
                        </details>}
                        {Array.isArray(a.practical_guidance) && a.practical_guidance.length > 0 && (
                          <div className="muted">Guidance: {a.practical_guidance.join("; ")}</div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {subTab === "past" && (
            <div className="grid">
              {pastItems.map((p, idx) => (
                <div key={idx} className="card">
                  <div className="between">
                    <strong>{p.lord_or_cycle || p.period_type}</strong>
                    <span className="muted">
                      {p.start_date || "?"} – {p.end_date || "?"}
                    </span>
                  </div>
                  <p style={{ margin: "0.45rem 0" }}>{p.traditional_interpretation}</p>
                  {p.customer_reported_event && (
                    <div className="alert alert-warn" style={{ marginBottom: "0.35rem" }}>
                      <strong>Customer Reported:</strong> {p.customer_reported_event}
                    </div>
                  )}
                  <div className="muted">{p.review_note}</div>
                </div>
              ))}
            </div>
          )}

          {subTab === "present" && (
            <div className="grid">
              <div className="card-ivory">
                <h3>Present Dasha &amp; Situation</h3>
                <p>{present.summary || "-"}</p>
                {Array.isArray(present.traditional_themes) && (
                  <ul>
                    {present.traditional_themes.map((t: string, i: number) => (
                      <li key={i}>{t}</li>
                    ))}
                  </ul>
                )}
              </div>
              {Array.isArray(present.current_transits) && present.current_transits.length > 0 && (
                <div className="card">
                  <h3>Live Gochar (Planetary Transits)</h3>
                  <div className="table-wrap" style={{ marginTop: "0.5rem" }}>
                    <table>
                      <thead>
                        <tr><th>Graha</th><th>Current Rashi</th><th>From Moon</th><th>From Lagna</th><th>Theme</th></tr>
                      </thead>
                      <tbody>
                        {present.current_transits.map((tr: any, i: number) => (
                          <tr key={i}>
                            <td><strong>{tr.planet}</strong></td>
                            <td>{tr.current_rashi}</td>
                            <td>{tr.house_from_moon ?? "-"}</td>
                            <td>{tr.house_from_lagna ?? "-"}</td>
                            <td>{tr.traditional_indication}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}

          {subTab === "future" && (
            <div className="grid">
              {Object.entries(futureMap).map(([horizonKey, items]) =>
                (items || []).map((it, i) => (
                  <div key={`${horizonKey}-${i}`} className="card">
                    <div className="between">
                      <strong>{it.horizon_label || horizonKey}</strong>
                      <span className="muted">
                        {it.start_date} – {it.end_date} | {it.mahadasha_lord}/{it.antardasha_lord}
                      </span>
                    </div>
                    <div style={{ marginTop: "0.45rem", fontSize: "0.86rem" }}>
                      <div><strong>Dasha context:</strong> {(it.traditional_opportunities || []).join("; ")}</div>
                      <div><strong>Challenges:</strong> {(it.traditional_challenges || []).join("; ")}</div>
                      <div><strong>Guidance:</strong> {(it.practical_guidance || []).join("; ")}</div>
                      <div className="muted" style={{ marginTop: "0.25rem" }}>{it.limitations}</div>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {subTab === "problems" && (
            <div className="grid">
              {isAstro && (
                <div className="between">
                  <span className="muted">Runs multi-system analysis on every reported customer problem.</span>
                  <button type="button" className="btn btn-secondary btn-sm" disabled={!!busy} onClick={() => onAnalyzeProblems(lang)}>
                    Re-Run Problem Analysis
                  </button>
                </div>
              )}
              {problems.map((pr, idx) => (
                <div key={idx} className="card">
                  <div className="between">
                    <strong>{pr.problem_title}</strong>
                    <StatusBadge value={pr.problem_category} />
                  </div>
                  <p style={{ margin: "0.4rem 0" }}>{pr.traditional_interpretation}</p>
                  {pr.medical_disclaimer && <div className="alert alert-warn">{pr.medical_disclaimer}</div>}
                </div>
              ))}
            </div>
          )}

          {subTab === "questions" && (
            <div className="grid">
              {isAstro && (
                <div className="grid-2">
                  <div className="card">
                    <h4>Analyze Multiple Customer Questions</h4>
                    <textarea
                      rows={3}
                      placeholder="Enter one question per line..."
                      value={newQuestions}
                      onChange={(e) => setNewQuestions(e.target.value)}
                    />
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      style={{ marginTop: "0.5rem" }}
                      disabled={!!busy}
                      onClick={() => {
                        const list = newQuestions.split("\n").map((x) => x.trim()).filter(Boolean);
                        if (list.length > 0) {
                          onAnalyzeQuestions(list, lang);
                          setNewQuestions("");
                        }
                      }}
                    >
                      <MessageSquarePlus size={14} /> Analyze Questions
                    </button>
                  </div>

                  <div className="card">
                    <h4>Ask RAG AI Assistant (Grounded Q&amp;A)</h4>
                    <textarea
                      rows={3}
                      placeholder="Ask a specific consultation question..."
                      value={aiQuestion}
                      onChange={(e) => setAiQuestion(e.target.value)}
                    />
                    <button
                      type="button"
                      className="btn btn-gold btn-sm"
                      style={{ marginTop: "0.5rem" }}
                      disabled={!!busy || aiQuestion.trim().length < 3}
                      onClick={() => {
                        onAskAi(aiQuestion.trim(), lang);
                        setAiQuestion("");
                      }}
                    >
                      Ask Grounded AI
                    </button>
                  </div>
                </div>
              )}

              {qas.map((qa, i) => (
                <div key={i} className="card-ivory">
                  <strong>Q{i + 1}: {qa.original_question}</strong>
                  <p style={{ margin: "0.4rem 0" }}>{qa.combined_interpretation}</p>
                  {qa.astrologer_explanation_guide && (
                    <div className="muted">Explanation Guide: {qa.astrologer_explanation_guide}</div>
                  )}
                </div>
              ))}

              {aiHistory.length > 0 && (
                <div className="card">
                  <h4>AI Assistant History ({aiHistory.length})</h4>
                  {aiHistory.map((h, i) => (
                    <div key={i} className="card-ivory" style={{ marginTop: "0.5rem" }}>
                      <div className="between">
                        <strong>{h.question}</strong>
                        <StatusBadge value={h.review_status} />
                      </div>
                      <p style={{ margin: "0.35rem 0", fontSize: "0.85rem" }}>{h.answer_summary || JSON.stringify(h.response_payload?.combined_summary || "")}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {subTab === "success" && (
            <div className="grid">
              <div className="grid-2">
                {successList.map((sg, i) => (
                  <div key={i} className="card">
                    <div className="between">
                      <strong>{sg.category_title}</strong>
                      <StatusBadge value={sg.priority_level} />
                    </div>
                    <div style={{ fontSize: "0.85rem", marginTop: "0.4rem" }}>
                      <div><strong>Practical Actions:</strong> {(sg.practical_actions || []).join("; ")}</div>
                      <div><strong>Traditional Practices:</strong> {(sg.traditional_practices || []).join("; ")}</div>
                    </div>
                  </div>
                ))}
              </div>
              {actionPlan.length > 0 && (
                <div className="card">
                  <h3>5-Horizon Action Plan</h3>
                  <div className="table-wrap" style={{ marginTop: "0.5rem" }}>
                    <table>
                      <thead>
                        <tr><th>Horizon</th><th>Practical Steps</th><th>Traditional Observance</th></tr>
                      </thead>
                      <tbody>
                        {actionPlan.map((ap, i) => (
                          <tr key={i}>
                            <td><strong>{ap.horizon_label}</strong></td>
                            <td>{(ap.practical_steps || []).join(" • ")}</td>
                            <td>{ap.traditional_observance}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Astrologer Approval Gate */}
          {isAstro && (
            <div className="card" style={{ borderColor: "var(--gold)", borderWidth: 2 }}>
              <h3>
                <CheckCircle2 size={17} style={{ verticalAlign: "middle" }} /> Astrologer Human Review &amp; Approval Gate
              </h3>
              <div className="grid" style={{ marginTop: "0.65rem" }}>
                <div className="field">
                  <label>Astrologer Review Notes</label>
                  <textarea
                    rows={2}
                    placeholder="Verification notes or editorial remarks..."
                    value={reviewNotes}
                    onChange={(e) => setReviewNotes(e.target.value)}
                  />
                </div>
                <div className="between">
                  <label className="row" style={{ cursor: "pointer" }}>
                    <input
                      type="checkbox"
                      style={{ width: "auto" }}
                      checked={approveRems}
                      onChange={(e) => setApproveRems(e.target.checked)}
                    />
                    <span>Also approve eligible draft remedies upon approval</span>
                  </label>
                  <div className="row">
                    <button
                      type="button"
                      className="btn btn-secondary"
                      disabled={!!busy}
                      onClick={() => onReviewDecision("under_review", reviewNotes)}
                    >
                      Mark Under Review
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger"
                      disabled={!!busy}
                      onClick={() => onReviewDecision("rejected", reviewNotes)}
                    >
                      Reject Draft
                    </button>
                    <button
                      type="button"
                      className="btn btn-ok"
                      disabled={!!busy}
                      onClick={() => onApproveLife(approveRems, reviewNotes)}
                    >
                      Approve Life Analysis
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
