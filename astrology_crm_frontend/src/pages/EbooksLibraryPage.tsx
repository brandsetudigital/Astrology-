import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BookOpen, Copy, Download, Eye, FileText, Palette, RefreshCw, Save, Sparkles } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { casesApi, ebookTemplatesApi, ebooksApi, reportsApi } from "../api/endpoints";
import { ApiError, downloadAuthorizedPdf, downloadAuthorizedUrl } from "../api/client";
import type { EbookBookItem, EbookTemplateItem, MonthlyChapterItem, ReportSummary } from "../types/api";
import { ErrorBanner, StatusBadge, SuccessBanner } from "../components/StatusBadge";

export function AllEbooksPage() {
  const { user } = useAuth();
  const isAstro = user?.role === "astrologer" || user?.role === "super_admin";
  const [ebooks, setEbooks] = useState<EbookBookItem[]>([]);
  const [reports, setReports] = useState<Array<ReportSummary & { case_number?: string }>>([]);
  const [selectedBook, setSelectedBook] = useState<EbookBookItem | null>(null);
  const [bookChapters, setBookChapters] = useState<MonthlyChapterItem[]>([]);
  const [chapterEditText, setChapterEditText] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);
  const [langFilter, setLangFilter] = useState("");

  async function loadAll() {
    setLoading(true);
    setErr(null);
    try {
      const [ebRes, cRes] = await Promise.all([
        ebooksApi.list().catch(() => ({ count: 0, ebooks: [] })),
        casesApi.list({ page: 1, page_size: 40 }).catch(() => ({ items: [] })),
      ]);
      setEbooks(ebRes.ebooks || []);
      const perCase = await Promise.all(
        cRes.items.map(async (c) => {
          try {
            const rr = await reportsApi.list(c.id);
            return rr.reports.map((rep) => ({ ...rep, case_number: c.case_number }));
          } catch {
            return [];
          }
        })
      );
      setReports(perCase.flat().sort((a, b) => b.created_at.localeCompare(a.created_at)));
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load generated eBooks");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadAll();
  }, []);

  async function openChapters(book: EbookBookItem) {
    setBusy(`load-${book.id}`);
    setErr(null);
    try {
      const detail = await ebooksApi.get(book.id);
      setSelectedBook(detail.ebook);
      setBookChapters(detail.chapters);
      const map: Record<string, string> = {};
      detail.chapters.forEach((ch) => {
        map[ch.id] = ch.overview_text;
      });
      setChapterEditText(map);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load eBook chapters");
    } finally {
      setBusy(null);
    }
  }

  async function saveChapter(ch: MonthlyChapterItem) {
    if (!selectedBook) return;
    setBusy(`save-${ch.id}`);
    try {
      const upd = await ebooksApi.patchChapter(selectedBook.id, ch.id, {
        overview_text: chapterEditText[ch.id] ?? ch.overview_text,
      });
      setBookChapters((prev) => prev.map((x) => (x.id === upd.id ? upd : x)));
      setOk(`Updated ${upd.month_label} & rebuilt PDF.`);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to save chapter edit");
    } finally {
      setBusy(null);
    }
  }

  async function handleEbookDownload(book: EbookBookItem, preview: boolean, openTab: boolean) {
    try {
      const { blob, filename } = await downloadAuthorizedUrl(
        `/ebooks/${book.id}/download?preview=${preview}`,
        `${book.ebook_code}.pdf`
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
      setErr(e instanceof ApiError ? e.message : "Failed to download eBook PDF");
    }
  }

  async function handleCaseReportDownload(reportId: string, preview: boolean) {
    try {
      const { blob, filename } = await downloadAuthorizedPdf(reportId);
      const url = URL.createObjectURL(blob);
      if (preview) window.open(url, "_blank", "noopener,noreferrer");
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
      setErr(e instanceof ApiError ? e.message : "Failed to download PDF");
    }
  }

  const filteredBooks = langFilter ? ebooks.filter((b) => b.language === langFilter) : ebooks;
  const filteredReports = langFilter ? reports.filter((r) => r.language === langFilter) : reports;

  return (
    <div className="grid" style={{ gap: "1rem" }}>
      <div className="between">
        <div>
          <h1>
            <BookOpen size={21} style={{ verticalAlign: "middle" }} /> All Personalized eBooks ({filteredBooks.length}) &amp; Case PDFs ({filteredReports.length})
          </h1>
          <p className="muted" style={{ margin: 0 }}>
            Multi-chapter Vedic eBooks persisted in PostgreSQL/SQLite alongside legacy consultation reports.
          </p>
        </div>
        <div className="row">
          <select style={{ width: 150 }} value={langFilter} onChange={(e) => setLangFilter(e.target.value)}>
            <option value="">All Languages</option>
            <option value="hi">Hindi (hi)</option>
            <option value="hinglish">Hinglish</option>
            <option value="en">English (en)</option>
          </select>
          <button type="button" className="btn btn-secondary" onClick={loadAll} disabled={loading}>
            <RefreshCw size={15} /> Refresh
          </button>
          {isAstro && <Link to="/ebooks/generate" className="btn btn-gold">+ Generate eBook</Link>}
        </div>
      </div>

      <ErrorBanner error={err} onClose={() => setErr(null)} />
      <SuccessBanner message={ok} onClose={() => setOk(null)} />

      <div className="card">
        <h3>Personalized Multi-Chapter eBooks</h3>
        <div className="table-wrap" style={{ marginTop: "0.6rem" }}>
          <table>
            <thead>
              <tr>
                <th>Code &amp; Title</th>
                <th>Duration &amp; Window</th>
                <th>Theme / Lang</th>
                <th>Size</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredBooks.length === 0 ? (
                <tr>
                  <td colSpan={6} className="muted" style={{ textAlign: "center", padding: "1.2rem" }}>
                    {loading ? "Loading personalized eBooks..." : "No multi-chapter eBooks generated yet."}
                  </td>
                </tr>
              ) : (
                filteredBooks.map((b) => (
                  <tr key={b.id}>
                    <td>
                      <strong>{b.ebook_code}</strong>
                      <div className="muted">{b.title}</div>
                    </td>
                    <td>
                      <strong>{b.duration_months} Months</strong>
                      <div className="muted">{b.start_date} → {b.end_date}</div>
                    </td>
                    <td>{b.design_theme} • {b.language.toUpperCase()}</td>
                    <td>{Math.round((b.final_pdf_size_bytes || 0) / 1024)} KB</td>
                    <td><StatusBadge value={b.status} /></td>
                    <td>
                      <div className="row">
                        {isAstro && (
                          <button type="button" className="btn btn-sm btn-secondary" disabled={!!busy} onClick={() => void openChapters(b)}>
                            <Sparkles size={13} /> Chapters
                          </button>
                        )}
                        <button type="button" className="btn btn-sm btn-primary" onClick={() => void handleEbookDownload(b, true, true)}>
                          <Eye size={13} /> Preview
                        </button>
                        <button type="button" className="btn btn-sm btn-gold" onClick={() => void handleEbookDownload(b, false, false)}>
                          <Download size={13} /> Full PDF
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {selectedBook && (
        <div className="card grid">
          <div className="between">
            <h3>Monthly Chapters — {selectedBook.ebook_code} ({bookChapters.length} Months)</h3>
            <button type="button" className="btn btn-sm btn-secondary" onClick={() => setSelectedBook(null)}>Close</button>
          </div>
          {bookChapters.map((ch) => (
            <div key={ch.id} className="card-ivory grid" style={{ gap: "0.4rem" }}>
              <div className="between">
                <strong>{ch.month_label} ({ch.start_date} → {ch.end_date})</strong>
                <span className="badge badge-info">Dasha: {ch.active_mahadasha}/{ch.active_antardasha}</span>
              </div>
              <textarea
                rows={2}
                value={chapterEditText[ch.id] ?? ch.overview_text}
                onChange={(e) => setChapterEditText((prev) => ({ ...prev, [ch.id]: e.target.value }))}
              />
              <div className="row">
                <button type="button" className="btn btn-sm btn-primary" disabled={!!busy} onClick={() => void saveChapter(ch)}>
                  <Save size={13} /> Save &amp; Rebuild PDF
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {filteredReports.length > 0 && (
        <div className="card">
          <h3><FileText size={16} style={{ verticalAlign: "middle" }} /> Legacy Consultation PDFs</h3>
          <div className="table-wrap" style={{ marginTop: "0.6rem" }}>
            <table>
              <thead>
                <tr>
                  <th>Report #</th>
                  <th>Case</th>
                  <th>Type</th>
                  <th>Lang / Ver</th>
                  <th>Size</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredReports.map((rep) => (
                  <tr key={rep.id}>
                    <td><strong>{rep.report_number}</strong><div className="muted">{rep.file_name}</div></td>
                    <td><Link to={`/cases/${rep.case_id}`}>{rep.case_number || rep.case_id.slice(0, 8)}</Link></td>
                    <td>{rep.report_type}</td>
                    <td>{rep.language.toUpperCase()} • v{rep.version}</td>
                    <td>{Math.round(rep.file_size_bytes / 1024)} KB</td>
                    <td><StatusBadge value={rep.is_approved_snapshot ? "approved" : "draft"} /></td>
                    <td>
                      <div className="row">
                        <button type="button" className="btn btn-sm btn-primary" onClick={() => void handleCaseReportDownload(rep.id, true)}>
                          <Eye size={14} /> Preview
                        </button>
                        <button type="button" className="btn btn-sm btn-secondary" onClick={() => void handleCaseReportDownload(rep.id, false)}>
                          <Download size={14} /> Download
                        </button>
                      </div>
                    </td>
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

export function EbookTemplatesPage() {
  const [templates, setTemplates] = useState<EbookTemplateItem[]>([]);
  const [newName, setNewName] = useState("");
  const [newKey, setNewKey] = useState("");
  const [newPrimary, setNewPrimary] = useState("#0B1026");
  const [newAccent, setNewAccent] = useState("#D4AF37");
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);

  async function loadTemplates() {
    try {
      setTemplates(await ebookTemplatesApi.list());
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load templates");
    }
  }

  useEffect(() => {
    void loadTemplates();
  }, []);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!newName.trim() || !newKey.trim()) return;
    setErr(null);
    try {
      await ebookTemplatesApi.create({
        template_key: newKey.trim().toLowerCase().replace(/\s+/g, "_"),
        name: newName.trim(),
        theme_key: "royal_gold",
        primary_color: newPrimary,
        accent_color: newAccent,
        sections_config: ["cover", "kundli_charts", "life_analysis", "monthly_chapters", "remedies"],
      });
      setNewName("");
      setNewKey("");
      setOk("Custom eBook template created in database.");
      await loadTemplates();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to create template");
    }
  }

  async function handleDuplicate(id: string) {
    setErr(null);
    try {
      const dup = await ebookTemplatesApi.duplicate(id);
      setOk(`Duplicated template: ${dup.name}`);
      await loadTemplates();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to duplicate template");
    }
  }

  async function handleToggleActive(t: EbookTemplateItem) {
    setErr(null);
    try {
      await ebookTemplatesApi.patch(t.id, { is_active: !t.is_active });
      await loadTemplates();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to update template");
    }
  }

  return (
    <div className="grid" style={{ gap: "1rem" }}>
      <div>
        <h1>
          <Palette size={21} style={{ verticalAlign: "middle" }} /> eBook Templates &amp; Design Presets ({templates.length})
        </h1>
        <p className="muted" style={{ margin: 0 }}>
          Live CRUD backed by <code>/api/v1/ebook-templates</code> (brand colors, fonts, sections &amp; duplication).
        </p>
      </div>

      <ErrorBanner error={err} onClose={() => setErr(null)} />
      <SuccessBanner message={ok} onClose={() => setOk(null)} />

      <form onSubmit={handleCreate} className="card row" style={{ alignItems: "flex-end", flexWrap: "wrap", gap: "0.75rem" }}>
        <div className="field" style={{ flex: 1, minWidth: 160 }}>
          <label>Template Key</label>
          <input required placeholder="diwali_special" value={newKey} onChange={(e) => setNewKey(e.target.value)} />
        </div>
        <div className="field" style={{ flex: 2, minWidth: 200 }}>
          <label>Template Name</label>
          <input required placeholder="Festive Gold Edition" value={newName} onChange={(e) => setNewName(e.target.value)} />
        </div>
        <div className="field">
          <label>Primary Hex</label>
          <input type="color" value={newPrimary} onChange={(e) => setNewPrimary(e.target.value)} />
        </div>
        <div className="field">
          <label>Accent Hex</label>
          <input type="color" value={newAccent} onChange={(e) => setNewAccent(e.target.value)} />
        </div>
        <button type="submit" className="btn btn-gold">+ Add Template</button>
      </form>

      <div className="grid-2">
        {templates.map((t) => (
          <div key={t.id} className="card grid" style={{ gap: "0.6rem" }}>
            <div className="between">
              <div className="row">
                <span
                  style={{
                    width: 18,
                    height: 18,
                    borderRadius: 4,
                    background: `linear-gradient(135deg, ${t.primary_color}, ${t.accent_color})`,
                    display: "inline-block",
                  }}
                />
                <strong>{t.name}</strong>
              </div>
              <StatusBadge value={t.is_active ? "active" : "inactive"} />
            </div>
            <div className="muted">
              Key: <code>{t.template_key}</code> • Font: {t.font_family} • Branding: {t.header_text}
            </div>
            <div className="row">
              <button type="button" className="btn btn-sm btn-secondary" onClick={() => void handleDuplicate(t.id)}>
                <Copy size={13} /> Duplicate
              </button>
              <button type="button" className="btn btn-sm btn-primary" onClick={() => void handleToggleActive(t)}>
                {t.is_active ? "Disable" : "Activate"}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
