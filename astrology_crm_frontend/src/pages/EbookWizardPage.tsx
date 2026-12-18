import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Copy,
  CreditCard,
  Download,
  Eye,
  Mail,
  MessageCircle,
  Receipt,
  RefreshCw,
  Save,
  Sparkles,
  Wand2,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  astrologyApi,
  casesApi,
  customersApi,
  deliveryApi,
  ebooksApi,
  ordersApi,
  packagesApi,
  paymentsApi,
} from "../api/endpoints";
import { apiRequest, ApiError, downloadAuthorizedUrl } from "../api/client";
import type {
  CaseItem,
  Customer,
  DeliveryLogItem,
  EbookBookItem,
  EbookMonthlyPreview,
  InvoiceItem,
  MonthlyChapterItem,
  OrderItem,
  PackageItem,
} from "../types/api";
import { ErrorBanner, formatBirthTime, SafeSvgFrame, StatusBadge, SuccessBanner } from "../components/StatusBadge";

const TOPICS = [
  "Complete Life Analysis", "Personality", "Career", "Business", "Finance", "Love",
  "Marriage", "Family", "Education", "Wellness", "Travel", "Spiritual Growth",
  "Dasha", "Gochar", "Traditional Remedies",
];

const THEMES = [
  { id: "royal_gold", name: "Royal Gold", desc: "Midnight Navy + Antique Gold classical editorial" },
  { id: "cosmic_purple", name: "Cosmic Purple", desc: "Royal Purple + Celestial Gold accent layout" },
  { id: "vedic_classic", name: "Vedic Classic", desc: "Warm Ivory + Saffron border manuscript styling" },
  { id: "premium_midnight", name: "Premium Midnight", desc: "Deep Navy cover with structured chapter headers" },
  { id: "modern_minimalist", name: "Modern Minimalist", desc: "Clean typography-forward A4 business design" },
];

function inclusiveEndDate(startDate: string, months: number): string {
  const start = new Date(startDate + "T00:00:00Z");
  if (!Number.isFinite(start.getTime())) return "";
  const year = start.getUTCFullYear();
  if (year < 1900 || year > 2199) return "";
  const targetMonth = start.getUTCMonth() + months;
  const lastDay = new Date(Date.UTC(year, targetMonth + 1, 0)).getUTCDate();
  return new Date(Date.UTC(year, targetMonth, Math.min(lastDay, start.getUTCDate()) - 1)).toISOString().slice(0, 10);
}

export function EbookWizardPage() {
  const { user } = useAuth();
  const isAstro = user?.role === "astrologer";

  const [step, setStep] = useState(1);
  const [customerSearch, setCustomerSearch] = useState("");
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [cases, setCases] = useState<CaseItem[]>([]);
  const [selectedCustId, setSelectedCustId] = useState("");
  const [selectedCaseId, setSelectedCaseId] = useState("");
  const [kundliData, setKundliData] = useState<Record<string, any> | null>(null);

  const [packages, setPackages] = useState<PackageItem[]>([]);
  const [pkgId, setPkgId] = useState("");
  const [selectedTopics, setSelectedTopics] = useState<string[]>(["Complete Life Analysis", "Career", "Finance", "Marriage", "Dasha", "Gochar", "Traditional Remedies"]);
  const [designTheme, setDesignTheme] = useState("royal_gold");
  const [reportTitle, setReportTitle] = useState("Sampoorna Jeevan Vishleshan");
  const [language, setLanguage] = useState("hi");
  const [startDate, setStartDate] = useState(new Date().toISOString().slice(0, 10));
  const [astrologerName, setAstrologerName] = useState(user?.full_name || "Assigned Astrologer");
  const [customIntro, setCustomIntro] = useState("");
  const [customConclusion, setCustomConclusion] = useState("");

  const [monthly, setMonthly] = useState<EbookMonthlyPreview | null>(null);
  const [generatedEbook, setGeneratedEbook] = useState<EbookBookItem | null>(null);
  const [chapters, setChapters] = useState<MonthlyChapterItem[]>([]);
  const [chapterEdits, setChapterEdits] = useState<Record<string, string>>({});
  const [order, setOrder] = useState<OrderItem | null>(null);
  const [invoice, setInvoice] = useState<InvoiceItem | null>(null);
  const [deliveries, setDeliveries] = useState<DeliveryLogItem[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);

  useEffect(() => {
    packagesApi
      .list()
      .then((rows) => {
        const activeRows = rows.filter((r) => r.is_active);
        setPackages(activeRows);
        if (activeRows.length > 0) setPkgId((cur) => cur || activeRows[0].id);
      })
      .catch(() => setErr("Could not load packages from backend."));
  }, []);

  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(() => {
      customersApi.list(customerSearch, 1, 50)
        .then((result) => { if (active) setCustomers(result.items); })
        .catch(() => { if (active) setErr("Could not load matching customers."); });
    }, 200);
    return () => { active = false; window.clearTimeout(timer); };
  }, [customerSearch]);

  useEffect(() => {
    let active = true;
    setCases([]);
    if (selectedCustId) {
      casesApi.list({ customer_id: selectedCustId, page: 1, page_size: 50 })
        .then((result) => {
          if (active) {
            setCases(result.items);
            setSelectedCaseId((current) => current || result.items[0]?.id || "");
          }
        })
        .catch(() => { if (active) setErr("Could not load this customer's cases."); });
    }
    return () => { active = false; };
  }, [selectedCustId]);

  const activeCustomer = customers.find((c) => c.id === selectedCustId);
  const workingCaseId = cases.find((row) => row.id === selectedCaseId && row.customer_id === selectedCustId)?.id;

  const activePkg = packages.find((item) => item.id === pkgId);
  const endDate = startDate && activePkg ? inclusiveEndDate(startDate, activePkg.duration_months) : "";

  function clearMonthly() {
    setMonthly(null);
  }

  function selectCustomer(id: string) {
    setSelectedCustId(id);
    setSelectedCaseId("");
    setKundliData(null);
    setGeneratedEbook(null);
    setChapters([]);
    setOrder(null);
    setInvoice(null);
    setDeliveries([]);
    clearMonthly();
  }

  async function generateMonthlyPreview() {
    if (!activeCustomer || !activePkg || !endDate) return;
    setBusy("monthly");
    setErr(null);
    setOk(null);
    try {
      const result = await apiRequest<EbookMonthlyPreview>("/ebook-previews", {
        method: "POST",
        body: { customer_id: activeCustomer.id, start_date: startDate, months: activePkg.duration_months },
      });
      setMonthly(result);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Unable to calculate monthly previews.");
    } finally {
      setBusy(null);
    }
  }

  async function ensureWorkingCase(): Promise<string> {
    if (!activePkg) throw new Error("Select an available package");
    if (workingCaseId) return workingCaseId;
    const astros = await casesApi.listAstrologers();
    const created = await casesApi.create({
      customer_id: selectedCustId,
      case_type: "complete_life_analysis",
      consultation_language: language,
      problem_summary: `${activePkg.name} (${startDate} to ${endDate}): ${selectedTopics.slice(0, 4).join(", ")}`,
      assigned_astrologer_id: isAstro ? user?.id : astros[0]?.id,
    });
    setCases((prev) => [created, ...prev]);
    setSelectedCaseId(created.id);
    return created.id;
  }

  async function handleStep2ComputeKundli() {
    if (!activeCustomer?.date_of_birth || activeCustomer.latitude == null || activeCustomer.longitude == null || !activeCustomer.iana_timezone) {
      setErr("Complete the customer’s date of birth, coordinates, and timezone first.");
      return;
    }
    setBusy("kundli");
    setErr(null);
    try {
      const res = await astrologyApi.runDirectEndpoint("/astrology/vedic", { customer_id: selectedCustId });
      setKundliData(res);
      setOk("Kundali & Dasha computed directly from backend astronomical engine.");
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to compute Kundali");
    } finally {
      setBusy(null);
    }
  }

  async function handleStep7Generate() {
    if (!selectedCustId || !activePkg || !endDate) return;
    setBusy("generate");
    setGeneratedEbook(null);
    setChapters([]);
    setErr(null);
    setOk(null);
    try {
      const cid = workingCaseId || (await ensureWorkingCase().catch(() => undefined));
      const res = await ebooksApi.generate({
        customer_id: selectedCustId,
        case_id: cid ?? null,
        package_code: activePkg.code,
        duration_months: activePkg.duration_months,
        start_date: startDate,
        title: reportTitle.trim() || `${activeCustomer?.full_name} — ${activePkg.name}`,
        language,
        design_theme: designTheme,
        selected_topics: selectedTopics,
        astrologer_name: astrologerName,
        custom_intro: customIntro || null,
        custom_conclusion: customConclusion || null,
      });
      setGeneratedEbook(res.ebook);
      setChapters(res.chapters);
      const edits: Record<string, string> = {};
      res.chapters.forEach((ch) => {
        edits[ch.id] = ch.overview_text;
      });
      setChapterEdits(edits);
      setOk(`Generated ${res.ebook.ebook_code} with ${res.chapters.length} personalized monthly chapters + PDF!`);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "eBook generation failed.");
    } finally {
      setBusy(null);
    }
  }

  async function handleSaveChapter(ch: MonthlyChapterItem) {
    if (!generatedEbook) return;
    setBusy(`ch-${ch.id}`);
    setErr(null);
    try {
      const updated = await ebooksApi.patchChapter(generatedEbook.id, ch.id, {
        overview_text: chapterEdits[ch.id] ?? ch.overview_text,
      });
      setChapters((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setOk(`Saved edits for ${updated.month_label} & rebuilt eBook PDF.`);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to save chapter edit");
    } finally {
      setBusy(null);
    }
  }

  async function handleRegenerateChapter(ch: MonthlyChapterItem) {
    if (!generatedEbook) return;
    setBusy(`reg-${ch.id}`);
    setErr(null);
    try {
      const updated = await ebooksApi.regenerateChapter(generatedEbook.id, ch.id);
      setChapters((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setChapterEdits((prev) => ({ ...prev, [updated.id]: updated.overview_text }));
      setOk(`Regenerated ${updated.month_label} cleanly from astronomy engine.`);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to regenerate chapter");
    } finally {
      setBusy(null);
    }
  }

  async function handleApproveEbook() {
    if (!generatedEbook) return;
    setBusy("approve");
    setErr(null);
    try {
      const updated = await ebooksApi.approve(generatedEbook.id);
      setGeneratedEbook(updated);
      setOk("eBook approved by Astrologer!");
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Approval failed");
    } finally {
      setBusy(null);
    }
  }

  async function handleDownloadEbookPdf(preview: boolean, openTab: boolean) {
    if (!generatedEbook) return;
    try {
      const { blob, filename } = await downloadAuthorizedUrl(
        `/ebooks/${generatedEbook.id}/download?preview=${preview}`,
        `${generatedEbook.ebook_code}.pdf`
      );
      const url = URL.createObjectURL(blob);
      if (openTab) window.open(url, "_blank", "noopener,noreferrer");
      else {
        const a = document.createElement("a");
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
      }
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Download failed");
    }
  }

  async function handleCreateOrder() {
    if (!selectedCustId || !activePkg) return;
    setBusy("order");
    setErr(null);
    try {
      const created = await ordersApi.create({
        customer_id: selectedCustId,
        package_code: activePkg.code,
        ebook_id: generatedEbook?.id ?? null,
        case_id: workingCaseId ?? null,
      });
      setOrder(created);
      setOk(`Order ${created.order_number} created for ₹${created.net_amount_inr}.`);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to create order");
    } finally {
      setBusy(null);
    }
  }

  async function handleSimulateSandboxPayment() {
    if (!order) return;
    setBusy("pay");
    setErr(null);
    try {
      const res = await paymentsApi.sandboxSimulate(order.id);
      setOrder(res.order);
      setInvoice(res.invoice);
      setOk(`Sandbox Razorpay Payment Verified! Invoice ${res.invoice.invoice_number} issued.`);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Sandbox payment simulation failed");
    } finally {
      setBusy(null);
    }
  }

  async function handleDownloadInvoice() {
    if (!invoice) return;
    try {
      const { blob, filename } = await downloadAuthorizedUrl(
        `/invoices/${invoice.id}/download`,
        `${invoice.invoice_number}.pdf`
      );
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Invoice download failed");
    }
  }

  async function handleSendDelivery(channel: "whatsapp" | "email") {
    if (!generatedEbook) return;
    setBusy(channel);
    setErr(null);
    try {
      const log = await deliveryApi.send({
        ebook_id: generatedEbook.id,
        order_id: order?.id ?? null,
        channel,
      });
      setDeliveries((prev) => [log, ...prev]);
      setOk(`${channel.toUpperCase()} sandbox delivery logged! Signed URL ready.`);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : `Failed to send ${channel} delivery`);
    } finally {
      setBusy(null);
    }
  }

  const steps = [
    "1. Customer", "2. Kundali", "3. Package", "4. Topics",
    "5. Design", "6. Configure", "7. Generate & Preview", "8. Payment & Delivery",
  ];

  return (
    <div className="grid" style={{ gap: "1.15rem" }}>
      <div className="between">
        <div>
          <h1>
            <Wand2 size={21} style={{ verticalAlign: "middle" }} /> 8-Step AI Astrology eBook Generator
          </h1>
          <p className="muted" style={{ margin: 0 }}>
            Integrated directly with live Customer Birth Profiles, Vedic Engine, Sampoorna Jeevan &amp; Hindi PDF Generator.
          </p>
        </div>
      </div>

      <ErrorBanner error={err} onClose={() => setErr(null)} />
      <SuccessBanner message={ok} onClose={() => setOk(null)} />

      <div className="stepper">
        {steps.map((label, idx) => {
          const num = idx + 1;
          return (
            <button
              key={label}
              type="button"
              className={`step-chip ${step === num ? "active" : step > num ? "done" : ""}`}
              disabled={!!busy || num > step}
              aria-current={step === num ? "step" : undefined}
              onClick={() => setStep(num)}
            >
              {label}
            </button>
          );
        })}
      </div>

      {/* Step 1: Select Customer */}
      {step === 1 && (
        <div className="card grid">
          <div className="between">
            <h3>Step 1 — Select Customer &amp; Validate Birth Details</h3>
            <Link to="/customers" className="btn btn-sm btn-secondary">+ Add New Customer</Link>
          </div>
          <div className="field">
            <label>Customer Master Record</label>
            <input aria-label="Search customers" placeholder="Search by name, mobile or customer code" value={customerSearch} onChange={(e) => setCustomerSearch(e.target.value)} />
            <select value={selectedCustId} onChange={(e) => selectCustomer(e.target.value)}>
              <option value="">Select a customer</option>
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.full_name} ({c.customer_code}) — {c.date_of_birth || "DOB missing"}
                </option>
              ))}
            </select>
          </div>
          {activeCustomer && (
            <div className="card-ivory">
              <strong>{activeCustomer.full_name}</strong> ({activeCustomer.mobile_number})<br />
              DOB: {activeCustomer.date_of_birth || "Missing"} • Time: {formatBirthTime(activeCustomer.birth_time)} (
              {activeCustomer.birth_time_accuracy})<br />
              Place: {activeCustomer.birth_place || "Missing"} ({activeCustomer.latitude ?? "?"}, {activeCustomer.longitude ?? "?"}) • TZ:{" "}
              {activeCustomer.iana_timezone || "Missing"}
              {(activeCustomer.latitude == null || activeCustomer.longitude == null || !activeCustomer.date_of_birth || !activeCustomer.iana_timezone) && (
                <div className="alert alert-warn" style={{ marginTop: "0.5rem" }}>
                  Coordinates or DOB missing — open <Link to={`/customers/${activeCustomer.id}`}>Customer 360°</Link> to resolve location before generating.
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Step 2: Calculate Kundali */}
      {step === 2 && (
        <div className="card grid">
          <div className="between">
            <h3>Step 2 — Calculate &amp; Verify Kundali</h3>
            <button type="button" className="btn btn-primary" disabled={!!busy} onClick={handleStep2ComputeKundli}>
              {busy === "kundli" ? "Calculating..." : "Calculate Kundali Now"}
            </button>
          </div>
          {kundliData?.data && (
            <>
              <div className="grid-3">
                <div className="card-ivory"><strong>Lagna:</strong> {kundliData.data.lagna || "Omitted"}</div>
                <div className="card-ivory"><strong>Janam Rashi:</strong> {kundliData.data.janam_rashi}</div>
                <div className="card-ivory"><strong>Active Dasha:</strong> {kundliData.data.vimshottari_dasha?.current_mahadasha?.lord}</div>
              </div>
              <div className="grid-2">
                <SafeSvgFrame title="D1 North Indian" svg={kundliData.data.chart_layouts?.north_indian_svg} />
                <SafeSvgFrame title="D1 South Indian" svg={kundliData.data.chart_layouts?.south_indian_svg} />
              </div>
            </>
          )}
        </div>
      )}

      {/* Step 3: Select Package */}
      {step === 3 && (
        <div className="card grid">
          <div className="between">
            <h3>Step 3 — Select Report Package &amp; Duration</h3>
            <Link to="/packages" className="btn btn-sm btn-secondary">Manage Packages in DB</Link>
          </div>
          <div className="grid-3">
            {packages.map((p) => (
              <button
                type="button"
                aria-pressed={pkgId === p.id}
                key={p.id}
                className={pkgId === p.id ? "card-ivory" : "card"}
                style={{ cursor: "pointer", textAlign: "left", borderColor: pkgId === p.id ? "var(--gold)" : undefined }}
                onClick={() => { setPkgId(p.id); clearMonthly(); }}
              >
                <div className="between">
                  <strong>{p.name}</strong>
                  <span className="badge badge-info">{p.code}</span>
                </div>
                <div style={{ fontSize: "1.35rem", fontWeight: 700, margin: "0.35rem 0" }}>
                  ₹{p.price_inr.toLocaleString("en-IN")}
                </div>
                <div className="muted">{p.duration_months} months • {p.target_pages}</div>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Step 4: Select Topics */}
      {step === 4 && (
        <div className="card grid">
          <h3>Step 4 — Select Report Topics</h3>
          <div className="row">
            {TOPICS.map((t) => {
              const checked = selectedTopics.includes(t);
              return (
                <button
                  key={t}
                  type="button"
                  className={`tab-pill ${checked ? "active" : ""}`}
                  onClick={() =>
                    setSelectedTopics((prev) => (checked ? prev.filter((x) => x !== t) : [...prev, t]))
                  }
                >
                  {checked ? "✓ " : "+ "} {t}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Step 5: Design Theme */}
      {step === 5 && (
        <div className="card grid">
          <h3>Step 5 — Select eBook Design Style</h3>
          <div className="grid-3">
            {THEMES.map((th) => (
              <div
                key={th.id}
                className={designTheme === th.id ? "card-ivory" : "card"}
                style={{ cursor: "pointer" }}
                onClick={() => setDesignTheme(th.id)}
              >
                <strong>{th.name}</strong>
                <div className="muted" style={{ marginTop: "0.3rem" }}>{th.desc}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Step 6: Configure */}
      {step === 6 && (
        <div className="card grid">
          <h3>Step 6 — Configure Report Metadata &amp; Branding</h3>
          <div className="grid-3">
            <div className="field">
              <label>Report Title</label>
              <input value={reportTitle} onChange={(e) => setReportTitle(e.target.value)} />
            </div>
            <div className="field">
              <label>Language</label>
              <select value={language} onChange={(e) => setLanguage(e.target.value)}>
                <option value="hi">Hindi (hi)</option>
                <option value="hinglish">Hinglish</option>
                <option value="en">English (en)</option>
              </select>
            </div>
            <div className="field">
              <label>Astrologer Name</label>
              <input value={astrologerName} onChange={(e) => setAstrologerName(e.target.value)} />
            </div>
            <div className="field">
              <label>Start Date</label>
              <input type="date" value={startDate} onChange={(e) => { setStartDate(e.target.value); clearMonthly(); }} />
            </div>
            <div className="field">
              <label>Calculated End Date</label>
              <input value={endDate} readOnly />
            </div>
            <div className="field">
              <label>Footer Branding</label>
              <input value="ideologyby_osho" readOnly />
            </div>
          </div>
          <div className="grid-2">
            <div className="field">
              <label>Custom Introduction / Focus Note</label>
              <textarea rows={2} value={customIntro} onChange={(e) => setCustomIntro(e.target.value)} />
            </div>
            <div className="field">
              <label>Custom Conclusion</label>
              <textarea rows={2} value={customConclusion} onChange={(e) => setCustomConclusion(e.target.value)} />
            </div>
          </div>
        </div>
      )}

      {/* Step 7: Generate & Preview */}
      {step === 7 && (
        <div className="card grid">
          <div className="between">
            <div>
              <h3>Step 7 — Generate Month-wise Personalized eBook &amp; Edit Chapters</h3>
              <p className="muted" style={{ margin: 0 }}>
                Generates distinct astronomical monthly chapters ({activePkg?.duration_months} months), watermarked preview PDF, and full eBook PDF.
              </p>
            </div>
            <div className="row">
              <button type="button" className="btn btn-primary" disabled={!!busy} onClick={handleStep7Generate}>
                <Sparkles size={15} /> {busy === "generate" ? "Building eBook..." : "Generate Personalized eBook"}
              </button>
              {isAstro && generatedEbook && generatedEbook.status !== "approved" && (
                <button type="button" className="btn btn-ok" disabled={!!busy} onClick={handleApproveEbook}>
                  <CheckCircle2 size={15} /> Approve eBook
                </button>
              )}
              <button type="button" className="btn btn-secondary btn-sm" disabled={!!busy || !endDate} onClick={generateMonthlyPreview}>
                {busy === "monthly" ? "Calculating..." : "Quick Snapshot"}
              </button>
            </div>
          </div>

          {monthly && (
            <div className="card-ivory grid">
              <strong>Astronomy Snapshot ({monthly.starts_on} to {monthly.ends_on})</strong>
              <div className="muted">{monthly.engine_name} {monthly.engine_version} • {monthly.chapters.length} periods computed</div>
            </div>
          )}

          {generatedEbook && (
            <div className="card-ivory between">
              <div>
                <strong>{generatedEbook.ebook_code}</strong> — {generatedEbook.title} •{" "}
                {Math.round((generatedEbook.final_pdf_size_bytes || 0) / 1024)} KB •{" "}
                <StatusBadge value={generatedEbook.status} />
              </div>
              <div className="row">
                <button type="button" className="btn btn-sm btn-secondary" onClick={() => void handleDownloadEbookPdf(true, true)}>
                  <Eye size={14} /> Preview Watermarked
                </button>
                <button type="button" className="btn btn-sm btn-gold" onClick={() => void handleDownloadEbookPdf(false, false)}>
                  <Download size={14} /> Download Full PDF
                </button>
              </div>
            </div>
          )}

          {chapters.length > 0 && (
            <div className="grid" style={{ gap: "0.75rem" }}>
              <h4>Generated Monthly Chapters ({chapters.length})</h4>
              {chapters.map((ch) => (
                <details key={ch.id} className="card" open={ch.month_index === 1}>
                  <summary style={{ cursor: "pointer", fontWeight: 700 }}>
                    {ch.month_label} ({ch.start_date} to {ch.end_date}) — Dasha: {ch.active_mahadasha}/{ch.active_antardasha}
                    {ch.is_edited ? " [Edited]" : ""}
                  </summary>
                  <div className="grid" style={{ marginTop: "0.65rem", gap: "0.5rem" }}>
                    <div className="field">
                      <label>Month Overview (Editable)</label>
                      <textarea
                        rows={3}
                        value={chapterEdits[ch.id] ?? ch.overview_text}
                        onChange={(e) => setChapterEdits((prev) => ({ ...prev, [ch.id]: e.target.value }))}
                      />
                    </div>
                    <div className="grid-2" style={{ fontSize: "0.84rem" }}>
                      <div><strong>Career:</strong> {ch.career_text}</div>
                      <div><strong>Finance:</strong> {ch.finance_text}</div>
                      <div><strong>Relationships:</strong> {ch.relationships_text}</div>
                      <div><strong>Remedies &amp; Action:</strong> {ch.remedies_text}</div>
                    </div>
                    <div className="row">
                      <button type="button" className="btn btn-sm btn-primary" disabled={!!busy} onClick={() => void handleSaveChapter(ch)}>
                        <Save size={14} /> Save Edit &amp; Rebuild PDF
                      </button>
                      <button type="button" className="btn btn-sm btn-secondary" disabled={!!busy} onClick={() => void handleRegenerateChapter(ch)}>
                        <RefreshCw size={14} /> Regenerate Month
                      </button>
                    </div>
                  </div>
                </details>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Step 8: Sandbox Payment & Customer Delivery */}
      {step === 8 && (
        <div className="card grid">
          <div className="between">
            <h3>Step 8 — Razorpay Sandbox Checkout &amp; Customer Delivery</h3>
            <span className="badge badge-warn">SANDBOX TEST MODE</span>
          </div>

          {!order ? (
            <div className="card-ivory between">
              <div>
                <strong>Ready to create eBook Order</strong>
                <div className="muted">
                  Package: {activePkg?.name} ({activePkg?.code}) • Amount: ₹{activePkg?.price_inr}
                </div>
              </div>
              <button type="button" className="btn btn-gold" disabled={!!busy || !generatedEbook} onClick={() => void handleCreateOrder()}>
                <CreditCard size={15} /> Create Order &amp; Payment Link
              </button>
            </div>
          ) : (
            <div className="card-ivory grid">
              <div className="between">
                <div>
                  <strong>Order #{order.order_number}</strong> • Amount: ₹{order.net_amount_inr}
                </div>
                <StatusBadge value={order.payment_status} />
              </div>

              {order.payment_status !== "paid" ? (
                <div className="row">
                  <button type="button" className="btn btn-primary" disabled={!!busy} onClick={() => void handleSimulateSandboxPayment()}>
                    <CreditCard size={15} /> Simulate Razorpay Payment (HMAC Verified Sandbox)
                  </button>
                  <button type="button" className="btn btn-secondary" onClick={() => void handleDownloadEbookPdf(true, true)}>
                    <Eye size={15} /> View Watermarked Preview
                  </button>
                </div>
              ) : (
                <div className="grid">
                  <div className="row">
                    {invoice && (
                      <button type="button" className="btn btn-secondary" onClick={() => void handleDownloadInvoice()}>
                        <Receipt size={15} /> Download Invoice ({invoice.invoice_number})
                      </button>
                    )}
                    <button type="button" className="btn btn-gold" onClick={() => void handleDownloadEbookPdf(false, false)}>
                      <Download size={15} /> Download Unlocked Full eBook PDF
                    </button>
                    <button type="button" className="btn btn-primary" disabled={!!busy} onClick={() => void handleSendDelivery("whatsapp")}>
                      <MessageCircle size={15} /> Send via WhatsApp (Sandbox)
                    </button>
                    <button type="button" className="btn btn-secondary" disabled={!!busy} onClick={() => void handleSendDelivery("email")}>
                      <Mail size={15} /> Send via Email (Sandbox)
                    </button>
                  </div>

                  {deliveries.map((d) => (
                    <div key={d.id} className="card" style={{ padding: "0.75rem" }}>
                      <div className="between">
                        <strong>{d.channel.toUpperCase()} → {d.recipient}</strong>
                        <StatusBadge value={d.status} />
                      </div>
                      {d.signed_url && (
                        <div className="row" style={{ marginTop: "0.4rem" }}>
                          <code style={{ fontSize: "0.78rem" }}>{d.signed_url}</code>
                          <button
                            type="button"
                            className="btn btn-sm btn-secondary"
                            onClick={() => void navigator.clipboard?.writeText(d.signed_url || "")}
                          >
                            <Copy size={13} /> Copy Signed Link
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      <div className="between">
        <button type="button" className="btn btn-secondary" disabled={step <= 1 || !!busy} onClick={() => setStep((s) => s - 1)}>
          <ArrowLeft size={15} /> Previous Step
        </button>
        <button type="button" className="btn btn-primary" disabled={step >= 8 || !!busy || (step === 1 && !activeCustomer) || (step === 2 && !kundliData) || (step === 3 && !activePkg) || (step === 4 && !selectedTopics.length) || (step === 6 && (!endDate || !reportTitle.trim()))} onClick={() => setStep((s) => s + 1)}>
          Next Step <ArrowRight size={15} />
        </button>
      </div>
    </div>
  );
}
