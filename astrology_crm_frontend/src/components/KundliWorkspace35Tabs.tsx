import React, { useEffect, useState } from "react";
import {
  BookOpen,
  CheckCircle2,
  Download,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Sun,
} from "lucide-react";
import { astrologyApi } from "../api/endpoints";
import { ApiError } from "../api/client";
import type { Customer, CustomerRemedy, ReportSummary } from "../types/api";
import { ErrorBanner, formatAstroLabel, formatBirthTime, SafeSvgFrame, StatusBadge } from "./StatusBadge";

interface Props {
  caseId: string;
  isAstro: boolean;
  customer?: Customer;
  astroResults: Record<string, any> | null;
  lifePayload: Record<string, any> | null;
  remedies: CustomerRemedy[];
  reports: ReportSummary[];
  busy: string | null;
  onGenerateKundli: () => void;
  onGenerateAll19: (includeOuterPlanets: boolean) => void;
  onGenerateLifeAnalysis?: () => void;
  onGenerateRemedies?: () => void;
  onApproveReport?: () => void;
  onGenerateBook?: () => void;
  onDownloadPdf?: (reportId: string) => void;
}

const TABS: Array<{ id: number; key: string; label: string; apiSection?: string }> = [
  { id: 1, key: "birth", label: "1. Birth Details" },
  { id: 2, key: "panchang", label: "2. Panchang", apiSection: "panchang" },
  { id: 3, key: "avakhada", label: "3. Avakhada Chakra", apiSection: "avakhada" },
  { id: 4, key: "lagna", label: "4. Lagna Kundli", apiSection: "charts" },
  { id: 5, key: "planets", label: "5. Planetary Positions" },
  { id: 6, key: "bhavas", label: "6. All 12 Bhavas", apiSection: "bhava-phal" },
  { id: 7, key: "shodashavarga", label: "7. Shodashavarga", apiSection: "charts" },
  { id: 8, key: "bhav_chalit", label: "8. Bhav Chalit & Views", apiSection: "charts" },
  { id: 9, key: "shadbala", label: "9. Shadbala", apiSection: "shadbala" },
  { id: 10, key: "bhava_bala", label: "10. Bhava Bala", apiSection: "bhavabala" },
  { id: 11, key: "ashtakavarga", label: "11. Ashtakavarga", apiSection: "ashtakavarga" },
  { id: 12, key: "kp", label: "12. KP Astrology", apiSection: "kp" },
  { id: 13, key: "vimshottari", label: "13. Vimshottari Dasha", apiSection: "dasha" },
  { id: 14, key: "yogini", label: "14. Yogini Dasha", apiSection: "yogini" },
  { id: 15, key: "gochar", label: "15. Gochar", apiSection: "gochar" },
  { id: 16, key: "lagna_phal", label: "16. Lagna Phal", apiSection: "graha-phal" },
  { id: 17, key: "graha_phal", label: "17. Graha Phal", apiSection: "graha-phal" },
  { id: 18, key: "bhava_phal", label: "18. Bhava Phal", apiSection: "bhava-phal" },
  { id: 19, key: "yogas_doshas", label: "19. Yog & Dosh", apiSection: "yogas-doshas" },
  { id: 20, key: "past_life", label: "20. Past Life Periods" },
  { id: 21, key: "present_life", label: "21. Current Life Analysis" },
  { id: 22, key: "future_life", label: "22. Future Life Analysis" },
  { id: 23, key: "career_business", label: "23. Career & Business" },
  { id: 24, key: "money_finance", label: "24. Money & Finance" },
  { id: 25, key: "marriage_family", label: "25. Marriage & Family" },
  { id: 26, key: "numerology", label: "26. Numerology" },
  { id: 27, key: "palmistry", label: "27. Palmistry" },
  { id: 28, key: "other_methods", label: "28. Other Astrology Methods" },
  { id: 29, key: "questions", label: "29. Customer Questions" },
  { id: 30, key: "upay", label: "30. Personalized Upay", apiSection: "remedies" },
  { id: 31, key: "rudraksha", label: "31. Rudraksha", apiSection: "rudraksha" },
  { id: 32, key: "gemstones", label: "32. Gemstones", apiSection: "gemstones" },
  { id: 33, key: "references", label: "33. References" },
  { id: 34, key: "review", label: "34. Astrologer Review" },
  { id: 35, key: "book", label: "35. Personalized Book" },
];

export function KundliWorkspace35Tabs({
  caseId,
  isAstro,
  customer,
  astroResults,
  lifePayload,
  remedies,
  reports,
  busy,
  onGenerateKundli,
  onGenerateAll19,
  onGenerateLifeAnalysis,
  onGenerateRemedies,
  onApproveReport,
  onGenerateBook,
  onDownloadPdf,
}: Props) {
  const [activeTab, setActiveTab] = useState<string>("lagna");
  const [outerPlanets, setOuterPlanets] = useState(false);
  const [selectedVarga, setSelectedVarga] = useState("D1");
  const [sectionCache, setSectionCache] = useState<Record<string, any>>({});
  const [loadingSection, setLoadingSection] = useState<string | null>(null);
  const [validationRes, setValidationRes] = useState<Record<string, any> | null>(null);
  const [localErr, setLocalErr] = useState<string | null>(null);

  const mods: Record<string, any> = astroResults?.individual_module_results || {};
  const vedic: Record<string, any> = mods?.vedic?.data || lifePayload?.kundli || {};
  const chart: Record<string, any> = vedic?.chart || {};
  const calcRunId = astroResults?.calculation_run_id || "";

  useEffect(() => {
    setSectionCache({});
    setValidationRes(null);
  }, [calcRunId]);

  async function selectTab(tabKey: string) {
    setActiveTab(tabKey);
    const tabMeta = TABS.find((t) => t.key === tabKey);
    if (!tabMeta?.apiSection || sectionCache[tabMeta.apiSection] || !calcRunId) return;
    setLoadingSection(tabMeta.apiSection);
    try {
      const res = await astrologyApi.getCaseSection(caseId, tabMeta.apiSection);
      setSectionCache((prev) => ({ ...prev, [tabMeta.apiSection!]: res.data }));
    } catch (e) {
      setLocalErr(e instanceof ApiError ? e.message : "Failed to load astrology section");
    } finally {
      setLoadingSection(null);
    }
  }

  async function handleValidate() {
    setLocalErr(null);
    setLoadingSection("validate");
    try {
      const res = await astrologyApi.validateCaseKundli(caseId);
      setValidationRes(res);
    } catch (e) {
      setLocalErr(e instanceof ApiError ? e.message : "Validation check failed");
    } finally {
      setLoadingSection(null);
    }
  }

  const timeKnown = Boolean(chart.birth_time_known ?? lifePayload?.kundli?.birth_time_known ?? vedic.lagna);
  const isStale = Boolean(astroResults?.is_invalidated);
  const latestPdf = reports[0];

  const sec = (name: string) => sectionCache[name];
  const panchang = sec("panchang") || vedic.birth_panchang || {};
  const avakhada = sec("avakhada") || vedic.avakhada || {};
  const chartsData = sec("charts") || {
    chart_layouts: vedic.chart_layouts,
    divisional_chart_layouts: vedic.divisional_chart_layouts,
    shodashavarga: vedic.shodashavarga,
    chart_views: vedic.chart_views,
  };
  const shadbala = sec("shadbala") || vedic.shadbala || {};
  const bhavaBala = sec("bhavabala") || vedic.bhava_bala || {};
  const ashtakavarga = sec("ashtakavarga") || vedic.ashtakavarga || {};
  const kp = sec("kp") || mods?.kp?.data || {};
  const dasha = sec("dasha") || vedic.vimshottari_dasha || {};
  const yoginiBundle = sec("yogini") || {
    yogini_dasha: vedic.yogini_dasha,
    comparison: vedic.yogini_vimshottari_comparison,
  };
  const gochar = sec("gochar") || vedic.gochar || {};
  const grahaPhal = sec("graha-phal") || lifePayload?.traditional_phaladesh || {};
  const bhavaPhal = sec("bhava-phal") || lifePayload?.traditional_phaladesh || {};
  const yogasDoshas = sec("yogas-doshas") || vedic.yogas_and_doshas || {};
  const upayList = sec("remedies")?.remedies || [];
  const rudrakshaData = sec("rudraksha") || lifePayload?.remedy_purchase_review || {};
  const gemstoneData = sec("gemstones") || lifePayload?.remedy_purchase_review || {};

  const vargaSvgs: Record<string, any> = {
    D1: chartsData.chart_layouts || {},
    ...(chartsData.divisional_chart_layouts || {}),
  };
  const vargaKeys = Object.keys(vargaSvgs);
  const activeVarga = vargaKeys.includes(selectedVarga) ? selectedVarga : "D1";

  return (
    <div className="grid" style={{ gap: "1rem" }}>
      {isAstro && (
        <div className="card grid" style={{ gap: "0.75rem" }}>
          <div className="between">
            <div>
              <strong>Astrologer Calculation &amp; Report Controls</strong>
              <div className="muted">
                All positions come from the local/provider astronomical engine; every tab lazy-loads verified case data.
              </div>
            </div>
            <label className="row">
              <input type="checkbox" checked={outerPlanets} onChange={(e) => setOuterPlanets(e.target.checked)} />
              Include outer planets
            </label>
          </div>
          <div className="row" style={{ flexWrap: "wrap", gap: "0.5rem" }}>
            <button type="button" className="btn btn-primary btn-sm" disabled={!!busy} onClick={onGenerateKundli}>
              <Sun size={14} /> {busy === "kundli" ? "Calculating..." : "Generate Kundli"}
            </button>
            <button type="button" className="btn btn-secondary btn-sm" disabled={!!busy || !calcRunId} onClick={() => void handleValidate()}>
              <ShieldCheck size={14} /> {loadingSection === "validate" ? "Validating..." : "Validate Kundli"}
            </button>
            <button type="button" className="btn btn-gold btn-sm" disabled={!!busy} onClick={() => onGenerateAll19(outerPlanets)}>
              <RefreshCw size={14} /> {busy === "all19" ? "Recalculating..." : "Recalculate (All 19)"}
            </button>
            {onGenerateLifeAnalysis && (
              <button type="button" className="btn btn-secondary btn-sm" disabled={!!busy} onClick={onGenerateLifeAnalysis}>
                <Sparkles size={14} /> Generate Complete Life Analysis
              </button>
            )}
            {onGenerateRemedies && (
              <button type="button" className="btn btn-secondary btn-sm" disabled={!!busy} onClick={onGenerateRemedies}>
                Generate Personalized Upay
              </button>
            )}
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => void selectTab("references")}>
              Review References
            </button>
            {onApproveReport && (
              <button type="button" className="btn btn-ok btn-sm" disabled={!!busy || !lifePayload?.analysis_id} onClick={onApproveReport}>
                <CheckCircle2 size={14} /> Approve Report
              </button>
            )}
            {onGenerateBook && (
              <button type="button" className="btn btn-gold btn-sm" disabled={!!busy || !lifePayload?.analysis_id} onClick={onGenerateBook}>
                <BookOpen size={14} /> Generate Customer Book
              </button>
            )}
            {latestPdf && onDownloadPdf && (
              <button type="button" className="btn btn-primary btn-sm" onClick={() => onDownloadPdf(latestPdf.id)}>
                <Download size={14} /> Download PDF
              </button>
            )}
          </div>
        </div>
      )}

      <ErrorBanner error={localErr} onClose={() => setLocalErr(null)} />

      {isStale && (
        <div className="alert alert-warn">
          <strong>Calculation Outdated:</strong> {astroResults?.invalidated_reason || "Birth details changed. Please click Recalculate before approving."}
        </div>
      )}
      {!timeKnown && calcRunId && (
        <div className="alert alert-warn">
          Birth time is unknown or unconfirmed. Lagna, houses, Bhava Bala, and exact Dasha windows remain unavailable.
        </div>
      )}
      {validationRes && (
        <div className={validationRes.errors?.length ? "alert alert-err" : "alert alert-ok"}>
          <strong>Kundli Validation ({validationRes.status}):</strong>{" "}
          {validationRes.errors?.length ? validationRes.errors.join(" • ") : "All astronomical & varga consistency checks passed."}
          {validationRes.warnings?.length > 0 && <div className="muted">{validationRes.warnings.join(" • ")}</div>}
        </div>
      )}

      {/* 35 Organized Tabs Selector */}
      <div className="card" style={{ padding: "0.75rem" }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem" }}>
          {TABS.map((t) => (
            <button
              key={t.key}
              type="button"
              className={`tab-pill ${activeTab === t.key ? "active" : ""}`}
              style={{ fontSize: "0.78rem", padding: "0.32rem 0.65rem" }}
              onClick={() => void selectTab(t.key)}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {loadingSection && loadingSection !== "validate" && (
        <div className="card-ivory">Loading {loadingSection} data from backend...</div>
      )}

      {/* Tab Content Renderer */}
      <div className="card grid" style={{ gap: "0.75rem" }}>
        {activeTab === "birth" && (
          <>
            <h3>1. Validated Birth Details &amp; Timezone Conversion</h3>
            <div className="grid-3">
              <div><strong>Full Name:</strong> {customer?.full_name || "—"}</div>
              <div><strong>Date of Birth:</strong> {customer?.date_of_birth || "—"}</div>
              <div><strong>Birth Time:</strong> {formatBirthTime(customer?.birth_time)} ({customer?.birth_time_accuracy})</div>
              <div><strong>Birth Place:</strong> {customer?.birth_place || "—"}</div>
              <div><strong>Village / Tehsil / District:</strong> {[customer?.village, customer?.tehsil, customer?.district].filter(Boolean).join(", ") || "—"}</div>
              <div><strong>Coordinates:</strong> {customer?.latitude ?? "—"}, {customer?.longitude ?? "—"}</div>
              <div><strong>Timezone:</strong> {chart.iana_timezone || customer?.iana_timezone || "—"}</div>
              <div><strong>Local Birth Datetime:</strong> {chart.local_datetime || customer?.local_birth_datetime || "—"}</div>
              <div><strong>UTC Birth Datetime:</strong> {chart.utc_datetime || customer?.utc_birth_datetime || "—"}</div>
            </div>
          </>
        )}

        {activeTab === "panchang" && (
          <>
            <h3>2. Complete Birth Panchang</h3>
            <div className="grid-3">
              <div><strong>Panchang Date:</strong> {panchang.birth_panchang_date || "—"}</div>
              <div><strong>Vaar:</strong> {formatAstroLabel(panchang.vaar)}</div>
              <div><strong>Tithi:</strong> {formatAstroLabel(panchang.tithi)} ({panchang.tithi?.paksha || "—"})</div>
              <div><strong>Nakshatra:</strong> {panchang.nakshatra?.name || "—"} (Pada {panchang.nakshatra?.pada ?? "—"})</div>
              <div><strong>Nakshatra Lord:</strong> {panchang.nakshatra_lord || panchang.nakshatra?.lord || "—"}</div>
              <div><strong>Rashi / Lagna Lord:</strong> {panchang.rashi_lord || "—"} / {panchang.lagna_lord || "—"}</div>
              <div><strong>Nitya Yoga:</strong> {formatAstroLabel(panchang.yoga)}</div>
              <div><strong>Karana:</strong> {formatAstroLabel(panchang.karana)}</div>
              <div><strong>Sunrise / Sunset (Local):</strong> {panchang.sunrise_local?.slice(11, 19) || "—"} / {panchang.sunset_local?.slice(11, 19) || "—"}</div>
            </div>
            {panchang.civil_vs_panchang_day_note && <div className="muted">{panchang.civil_vs_panchang_day_note}</div>}
          </>
        )}

        {activeTab === "avakhada" && (
          <>
            <h3>3. Avakhada Chakra (अवखड़ा चक्र)</h3>
            {avakhada.available ? (
              <div className="grid-3">
                <div><strong>Janma Rashi:</strong> {avakhada.janma_rashi || avakhada.rashi} ({avakhada.rashi_hi})</div>
                <div><strong>Naam Rashi (Phonetic):</strong> {avakhada.naam_rashi || "—"}</div>
                <div><strong>Rashi Lord:</strong> {avakhada.rashi_lord}</div>
                <div><strong>Nakshatra &amp; Charan:</strong> {avakhada.nakshatra} / {avakhada.nakshatra_charan}</div>
                <div><strong>Varna:</strong> {avakhada.varna} ({avakhada.varna_hi})</div>
                <div><strong>Vashya:</strong> {avakhada.vashya} ({avakhada.vashya_hi})</div>
                <div><strong>Yoni:</strong> {avakhada.yoni}</div>
                <div><strong>Gana:</strong> {avakhada.gana} ({avakhada.gana_hi})</div>
                <div><strong>Nadi:</strong> {avakhada.nadi} ({avakhada.nadi_hi})</div>
                <div><strong>Tatva:</strong> {avakhada.tatva} ({avakhada.tatva_hi})</div>
                <div><strong>Paya:</strong> {avakhada.paya?.moon_house} / {avakhada.paya?.birth_nakshatra}</div>
                <div><strong>Yunja / Naming Syllable:</strong> {avakhada.yunja} / {avakhada.naming_syllable}</div>
              </div>
            ) : <div className="muted">{avakhada.reason || "Available after verified birth calculation."}</div>}
            {avakhada.disclaimer && <div className="muted">{avakhada.disclaimer}</div>}
          </>
        )}

        {activeTab === "lagna" && (
          <>
            <h3>4. Lagna Kundli (North / South / East Indian)</h3>
            <div className="grid-3">
              <SafeSvgFrame title="North Indian (D1)" svg={chartsData.chart_layouts?.north_indian_svg} />
              <SafeSvgFrame title="South Indian (D1)" svg={chartsData.chart_layouts?.south_indian_svg} />
              <SafeSvgFrame title="East Indian (D1)" svg={chartsData.chart_layouts?.east_indian_svg} />
            </div>
          </>
        )}

        {activeTab === "planets" && (
          <>
            <h3>5. Nine Grahas Planetary Positions</h3>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>Graha</th><th>Rashi</th><th>Degree (DMS)</th><th>Nakshatra (Pada)</th><th>House</th><th>Dignity</th><th>Retro</th></tr>
                </thead>
                <tbody>
                  {Object.entries(chart.planets || {}).map(([pName, pInfo]: [string, any]) => {
                    const degDms = vedic.planetary_degrees?.[pName]?.degree_in_rashi_dms;
                    return (
                      <tr key={pName}>
                        <td><strong>{pName}</strong></td>
                        <td>{pInfo.rashi_name}</td>
                        <td>{typeof pInfo.degree_in_rashi === "number" ? `${pInfo.degree_in_rashi.toFixed(4)}°` : "—"}{degDms ? ` (${degDms.degrees}°${degDms.minutes}'${degDms.seconds}")` : ""}</td>
                        <td>{pInfo.nakshatra_name} ({pInfo.pada})</td>
                        <td>{pInfo.house ?? "—"}</td>
                        <td>{vedic.planetary_dignities?.[pName]?.dignity || "—"}</td>
                        <td>{pInfo.is_retrograde ? "Retrograde" : "Direct"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </>
        )}

        {(activeTab === "bhavas" || activeTab === "bhava_phal") && (
          <>
            <h3>{activeTab === "bhavas" ? "6. All 12 Bhavas Overview" : "18. Barah Bhavon Ka Phal (12-Point Hindi)"}</h3>
            <div className="grid" style={{ gap: "0.75rem" }}>
              {(bhavaPhal.bhavas || []).map((row: any, i: number) => (
                <div key={i} className="card-ivory">
                  <strong>{row.title}</strong>
                  <p style={{ margin: "0.4rem 0" }}>{row.reading_hi}</p>
                </div>
              ))}
              {!bhavaPhal.bhavas?.length && <div className="muted">Generate Complete Life Analysis or Kundli first to inspect all 12 Bhavas.</div>}
            </div>
          </>
        )}

        {activeTab === "shodashavarga" && (
          <>
            <div className="between">
              <h3>7. Shodashavarga Divisional Charts (D1–D60)</h3>
              <div className="row" style={{ flexWrap: "wrap" }}>
                {vargaKeys.map((vk) => (
                  <button key={vk} type="button" className={`tab-pill ${activeVarga === vk ? "active" : ""}`} onClick={() => setSelectedVarga(vk)}>
                    {vk}
                  </button>
                ))}
              </div>
            </div>
            {chartsData.shodashavarga?.[activeVarga] && (
              <div className="card-ivory">
                <strong>{chartsData.shodashavarga[activeVarga].hindi_name || chartsData.shodashavarga[activeVarga].name}</strong>{" "}
                — {chartsData.shodashavarga[activeVarga].traditional_purpose}
                {chartsData.shodashavarga[activeVarga].birth_time_sensitivity_warning && (
                  <div className="alert alert-warn" style={{ marginTop: "0.4rem" }}>
                    {chartsData.shodashavarga[activeVarga].birth_time_sensitivity_warning}
                  </div>
                )}
              </div>
            )}
            <div className="grid-3">
              <SafeSvgFrame title={`${activeVarga} North`} svg={vargaSvgs[activeVarga]?.north_indian_svg} />
              <SafeSvgFrame title={`${activeVarga} South`} svg={vargaSvgs[activeVarga]?.south_indian_svg} />
              <SafeSvgFrame title={`${activeVarga} East`} svg={vargaSvgs[activeVarga]?.east_indian_svg} />
            </div>
          </>
        )}

        {activeTab === "bhav_chalit" && (
          <>
            <h3>8. Bhav Chalit, Surya Kundli, Chandra Kundli &amp; Gochar Charts</h3>
            <div className="grid-2">
              {Object.entries(chartsData.chart_views || {}).map(([name, view]: [string, any]) => (
                <div key={name} className="card-ivory">
                  <strong>{name}</strong> (Asc: {view.ascendant_rashi})
                  <SafeSvgFrame title={name} svg={view.north_indian_svg} />
                </div>
              ))}
            </div>
          </>
        )}

        {activeTab === "shadbala" && (
          <>
            <h3>9. Shadbala Six-Fold Planetary Strength</h3>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>Planet</th><th>Sthana</th><th>Dig</th><th>Kala</th><th>Chesta</th><th>Naisargika</th><th>Drik</th><th>Rupas / Req</th><th>Rank</th></tr>
                </thead>
                <tbody>
                  {Object.entries(shadbala.planets || {}).map(([pl, sv]: [string, any]) => (
                    <tr key={pl}>
                      <td><strong>{pl}</strong></td>
                      <td>{sv.sthana_bala}</td><td>{sv.dig_bala}</td><td>{sv.kala_bala}</td>
                      <td>{sv.chesta_bala}</td><td>{sv.naisargika_bala}</td><td>{sv.drik_bala}</td>
                      <td>{sv.total_rupas} / {sv.minimum_required_rupas}</td>
                      <td>#{sv.rank_by_ratio}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {activeTab === "bhava_bala" && (
          <>
            <h3>10. Bhava Bala (All 12 Houses)</h3>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>House</th><th>Rashi / Lord</th><th>Bhavadhipati</th><th>Bhava Dig</th><th>Bhava Drik</th><th>Total Rupas</th><th>Rank</th></tr>
                </thead>
                <tbody>
                  {(bhavaBala.houses || []).map((row: any) => (
                    <tr key={row.house}>
                      <td><strong>H{row.house}</strong></td>
                      <td>{row.rashi} ({row.lord})</td>
                      <td>{row.bhavadhipati_bala ?? "—"}</td>
                      <td>{row.bhava_dig_bala ?? "—"}</td>
                      <td>{row.bhava_drik_bala ?? "—"}</td>
                      <td>{row.total_rupas ?? row.lord_plus_one_rupa_estimate}</td>
                      <td>{row.rank ? `#${row.rank}` : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {activeTab === "ashtakavarga" && (
          <>
            <h3>11. Ashtakavarga (BAV + Lagna BAV + SAV Total: {ashtakavarga.total_sav_bindus ?? "—"})</h3>
            <div className="grid-3">
              {Object.entries(ashtakavarga.sarvashtakavarga || {}).map(([sign, pts]) => (
                <div key={sign} className="card-ivory"><strong>{sign}:</strong> {String(pts)} Bindu</div>
              ))}
            </div>
            {ashtakavarga.reduction_note && <div className="muted">{ashtakavarga.reduction_note}</div>}
          </>
        )}

        {activeTab === "kp" && (
          <>
            <h3>12. Krishnamurti Paddhati (KP) System</h3>
            <div className="grid-2">
              <div className="card-ivory">
                <strong>Natal Ruling Planets</strong>
                <pre style={{ fontSize: "0.78rem" }}>{JSON.stringify(kp.natal_ruling_planets || kp.ruling_planets, null, 2)}</pre>
              </div>
              <div className="card-ivory">
                <strong>Query Moment Ruling Planets</strong>
                <pre style={{ fontSize: "0.78rem" }}>{JSON.stringify(kp.query_ruling_planets, null, 2)}</pre>
              </div>
            </div>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Cusp</th><th>Longitude</th><th>Sign / Star / Sub / Sub-Sub</th><th>Significators</th></tr></thead>
                <tbody>
                  {(kp.cuspal_sub_lords || []).map((c: any) => (
                    <tr key={c.house}>
                      <td>H{c.house}</td>
                      <td>{c.cusp_longitude?.toFixed(3)}°</td>
                      <td>{c.sign_lord} / {c.star_lord} / {c.sub_lord} / {c.sub_sub_lord}</td>
                      <td>{(kp.house_significators?.[c.house]?.all_significators || []).join(", ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {activeTab === "vimshottari" && (
          <>
            <h3>13. Vimshottari Mahadasha, Antardasha, Sukshma &amp; Prana</h3>
            <div className="card-ivory">
              <strong>Active 5-Level Dasha:</strong>{" "}
              {[dasha.current_mahadasha, dasha.current_antardasha, dasha.current_pratyantardasha, dasha.current_sukshma_dasha, dasha.current_prana_dasha]
                .filter(Boolean).map((p: any) => p.lord).join(" → ") || "—"}
            </div>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Mahadasha</th><th>Start</th><th>End</th><th>Years</th></tr></thead>
                <tbody>
                  {(dasha.mahadashas || []).map((m: any) => (
                    <tr key={m.start_date}>
                      <td><strong>{m.lord}</strong></td>
                      <td>{m.start_date?.slice(0, 10)}</td>
                      <td>{m.end_date?.slice(0, 10)}</td>
                      <td>{m.duration_years}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {activeTab === "yogini" && (
          <>
            <h3>14. Yogini Dasha (36-Year Cycle) &amp; Comparison</h3>
            {yoginiBundle.comparison && (
              <div className="card-ivory">
                Vimshottari: <strong>{yoginiBundle.comparison.vimshottari_mahadasha}</strong> • Yogini:{" "}
                <strong>{yoginiBundle.comparison.yogini_mahadasha}</strong> ({yoginiBundle.comparison.yogini_ruling_planet}) — {yoginiBundle.comparison.note}
              </div>
            )}
            <div className="table-wrap">
              <table>
                <thead><tr><th>Yogini</th><th>Start</th><th>End</th><th>Years</th></tr></thead>
                <tbody>
                  {(yoginiBundle.yogini_dasha?.mahadashas || []).slice(0, 12).map((y: any) => (
                    <tr key={y.start_date}>
                      <td><strong>{y.lord}</strong></td><td>{y.start_date?.slice(0, 10)}</td><td>{y.end_date?.slice(0, 10)}</td><td>{y.duration_years}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {activeTab === "gochar" && (
          <>
            <h3>15. Gochar &amp; Sade Sati / Dhaiya Timeline</h3>
            <div className="card-ivory">
              Sade Sati Active: <strong>{String(gochar.sade_sati_active ?? "—")}</strong> ({gochar.sade_sati_phase || "Inactive"}) • Dhaiya:{" "}
              <strong>{String(gochar.dhaiya_active ?? "—")}</strong>
            </div>
            <pre style={{ background: "#0b1220", color: "#e2e8f0", padding: "0.75rem", borderRadius: 8, overflow: "auto", maxHeight: 320, fontSize: "0.78rem" }}>
              {JSON.stringify(gochar, null, 2)}
            </pre>
          </>
        )}

        {(activeTab === "lagna_phal" || activeTab === "graha_phal") && (
          <>
            <h3>{activeTab === "lagna_phal" ? "16. Lagna, Rashi & Nakshatra Phal" : "17. Navagraha Phal (12-Point Hindi)"}</h3>
            {(activeTab === "lagna_phal"
              ? [grahaPhal.lagna, grahaPhal.rashi, grahaPhal.nakshatra]
              : grahaPhal.grahas || []
            ).filter(Boolean).map((item: any, idx: number) => (
              <div key={idx} className="card-ivory">
                <strong>{item.title}</strong>
                <p style={{ margin: "0.4rem 0" }}>{item.reading_hi}</p>
              </div>
            ))}
          </>
        )}

        {activeTab === "yogas_doshas" && (
          <>
            <h3>19. Yog &amp; Dosh Catalogue</h3>
            {[...(yogasDoshas.evaluations || yogasDoshas.yogas || [])].map((item: any, idx: number) => (
              <div key={idx} className="card-ivory">
                <strong>{item.name}</strong> — <StatusBadge value={item.status || (item.present ? "FORMED" : "NOT_FORMED")} />
                <div className="muted">{item.matched_conditions?.join(" • ")} {item.exceptions?.join(" ")}</div>
              </div>
            ))}
          </>
        )}

        {(activeTab === "past_life" || activeTab === "present_life" || activeTab === "future_life" || activeTab === "career_business" || activeTab === "money_finance" || activeTab === "marriage_family") && (
          <>
            <h3>{TABS.find((t) => t.key === activeTab)?.label}</h3>
            <pre style={{ background: "#0b1220", color: "#e2e8f0", padding: "0.75rem", borderRadius: 8, overflow: "auto", maxHeight: 380, fontSize: "0.78rem" }}>
              {JSON.stringify(
                activeTab === "past_life"
                  ? lifePayload?.past_life_periods || lifePayload?.past_analysis
                  : activeTab === "present_life"
                    ? lifePayload?.present_life_analysis
                    : activeTab === "future_life"
                      ? lifePayload?.future_life_analysis
                      : activeTab === "career_business"
                        ? { career: lifePayload?.career_analysis, business: lifePayload?.business_analysis }
                        : activeTab === "money_finance"
                          ? lifePayload?.financial_analysis
                          : { marriage: lifePayload?.relationship_analysis, family: lifePayload?.family_analysis },
                null,
                2
              ) || "Run Complete Life Analysis first."}
            </pre>
          </>
        )}

        {(activeTab === "numerology" || activeTab === "palmistry" || activeTab === "other_methods") && (
          <>
            <h3>{TABS.find((t) => t.key === activeTab)?.label}</h3>
            <pre style={{ background: "#0b1220", color: "#e2e8f0", padding: "0.75rem", borderRadius: 8, overflow: "auto", maxHeight: 380, fontSize: "0.78rem" }}>
              {JSON.stringify(
                activeTab === "numerology" ? mods?.numerology?.data : activeTab === "palmistry" ? mods?.samudrik?.data : mods,
                null,
                2
              )}
            </pre>
          </>
        )}

        {activeTab === "questions" && (
          <>
            <h3>29. Customer Questions &amp; Multi-System Answers</h3>
            <pre style={{ background: "#0b1220", color: "#e2e8f0", padding: "0.75rem", borderRadius: 8, overflow: "auto", maxHeight: 380, fontSize: "0.78rem" }}>
              {JSON.stringify(lifePayload?.customer_question_answers || [], null, 2)}
            </pre>
          </>
        )}

        {activeTab === "upay" && (
          <>
            <h3>30. Personalized Jyotish Upay (Pandit-ji Hindi Format)</h3>
            {(upayList.length ? upayList : remedies).map((r: any, i: number) => (
              <div key={r.id || r.remedy_code || i} className="card-ivory">
                <strong>{r.remedy_name}</strong> ({r.related_planet_or_rule}) — <StatusBadge value={r.approval_status} />
                {r.pandit_format_hi ? <pre style={{ whiteSpace: "pre-wrap", fontFamily: "inherit", marginTop: "0.4rem" }}>{r.pandit_format_hi}</pre> : <div>{r.instructions}</div>}
              </div>
            ))}
          </>
        )}

        {activeTab === "rudraksha" && (
          <>
            <h3>31. 1–21 Mukhi Rudraksha Catalogue (Astrologer Approval Required)</h3>
            <div className="grid-2">
              {(rudrakshaData.rudraksha_catalog || []).map((r: any) => (
                <div key={r.mukhi} className="card-ivory">
                  <strong>{r.mukhi} Mukhi — {r.name_hi}</strong> ({r.related_graha}) {r.matched_for_chart && <span className="badge badge-ok">Matched</span>}
                  <div>{r.traditional_purpose_hi}</div>
                  <div className="muted">Mantra: {r.mantra} • Ref: {r.reference}</div>
                </div>
              ))}
            </div>
          </>
        )}

        {activeTab === "gemstones" && (
          <>
            <h3>32. Navaratna Gemstone Review (Life / Lucky / Fortune Stone)</h3>
            <div className="grid-3">
              {(gemstoneData.gemstone_review || []).map((g: any) => (
                <div key={g.category} className="card-ivory">
                  <strong>{g.category_hi} — {g.gemstone_name_hi || g.planet}</strong>
                  <div>Planet: {g.planet} (H{g.lordship_house})</div>
                  <div>Status: <StatusBadge value={g.recommendation_status} /></div>
                  {g.catalogue_conflicts?.length > 0 && <div className="alert alert-err">Conflict: {g.catalogue_conflicts.join(", ")}</div>}
                  <div className="muted">Alt: {g.low_cost_alternative}</div>
                </div>
              ))}
            </div>
          </>
        )}

        {activeTab === "references" && (
          <>
            <h3>33. Calculation Settings &amp; Shastra References</h3>
            <pre style={{ background: "#0b1220", color: "#e2e8f0", padding: "0.75rem", borderRadius: 8, overflow: "auto", maxHeight: 360, fontSize: "0.78rem" }}>
              {JSON.stringify({ calculation: astroResults?.calculation_settings, knowledge: lifePayload?.knowledge_references || [] }, null, 2)}
            </pre>
          </>
        )}

        {(activeTab === "review" || activeTab === "book") && (
          <>
            <h3>{activeTab === "review" ? "34. Astrologer Review Status" : "35. Personalized A5 Hindi Book"}</h3>
            <div>Life Analysis Review Status: <StatusBadge value={lifePayload?.review_status || lifePayload?.status || "draft"} /></div>
            {latestPdf && onDownloadPdf && (
              <button type="button" className="btn btn-gold btn-sm" onClick={() => onDownloadPdf(latestPdf.id)}>
                <Download size={14} /> Download Latest PDF ({latestPdf.file_name})
              </button>
            )}
          </>
        )}
      </div>
    </div>
  );
}
