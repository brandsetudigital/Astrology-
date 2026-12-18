import React, { useState } from "react";
import { Cpu, Layers, RefreshCw, Sun } from "lucide-react";
import { formatAstroLabel, SafeSvgFrame, StatusBadge } from "./StatusBadge";
import { KundliWorkspace35Tabs } from "./KundliWorkspace35Tabs";
import type { Customer, CustomerRemedy, ReportSummary } from "../types/api";

interface Props {
  caseId?: string;
  isAstro: boolean;
  customer?: Customer;
  astroResults: Record<string, any> | null;
  lifePayload: Record<string, any> | null;
  remedies?: CustomerRemedy[];
  reports?: ReportSummary[];
  busy: string | null;
  onGenerateKundli: () => void;
  onGenerateAll19: (includeOuterPlanets: boolean) => void;
  onGenerateLifeAnalysis?: () => void;
  onGenerateRemedies?: () => void;
  onApproveReport?: () => void;
  onGenerateBook?: () => void;
  onDownloadPdf?: (reportId: string) => void;
}

export function CaseKundliTab({
  caseId,
  isAstro,
  customer,
  astroResults,
  lifePayload,
  remedies = [],
  reports = [],
  busy,
  onGenerateKundli,
  onGenerateAll19,
  onGenerateLifeAnalysis,
  onGenerateRemedies,
  onApproveReport,
  onGenerateBook,
  onDownloadPdf,
}: Props) {
  const [selectedVarga, setSelectedVarga] = useState("D1");
  const [outerPlanets, setOuterPlanets] = useState(false);
  const [selectedSystem, setSelectedSystem] = useState("vedic");

  const mods: Record<string, any> = astroResults?.individual_module_results || {};
  const vedic = mods?.vedic?.data || lifePayload?.kundli || {};
  const chart = vedic?.chart || {};
  const planetsMap: Record<string, any> = chart?.planets || {};
  const dignities: Record<string, any> = vedic?.planetary_dignities || {};
  const dasha = vedic?.vimshottari_dasha || lifePayload?.current_dasha || {};
  const yogasDoshas = vedic?.yogas_and_doshas || {};
  const shadbala = vedic?.shadbala || {};
  const sav = vedic?.ashtakavarga?.sarvashtakavarga || {};
  const avakhada = vedic.avakhada;

  const yogini = vedic.yogini_dasha;
  const dms = vedic.planetary_degrees || {};
  const kpChart = mods.kp?.data?.bhav_chalit;
  const shadbalaPlanets = shadbala.planets || {};
  const panchang = vedic?.birth_panchang || lifePayload?.birth_chart?.birth_panchang || {};

  const timeKnown = chart.birth_time_known ?? lifePayload?.kundli?.birth_time_known ?? Boolean(vedic.lagna);
  const savedChart = !astroResults || astroResults.calculation_run_id === lifePayload?.calculation_run_id;
  const lucky = (mods.numerology?.data || (savedChart ? lifePayload?.numerology : null))?.traditional_lucky_preferences;
  const chartsSvg: Record<string, any> = {
    ...(savedChart ? lifePayload?.kundli?.charts_svg : {}),
    ...vedic.divisional_chart_layouts,
    ...vedic.chart_views,
    ...(kpChart?.available ? { "KP Bhav Chalit": kpChart } : {}),
    D1: { ...(savedChart ? lifePayload?.kundli?.charts_svg?.D1 : {}), ...vedic.chart_layouts },
  };
  const vargaKeys = Object.keys(chartsSvg);
  const activeKey = vargaKeys.includes(selectedVarga) ? selectedVarga : "D1";
  const activeVargaSvg = chartsSvg[activeKey] || {};
  const { north_indian_svg: d1NorthSvg, south_indian_svg: d1SouthSvg,
    east_indian_svg: d1EastSvg, western_circular_svg: d1WestSvg } = activeVargaSvg;
  const timezone = chart.iana_timezone || lifePayload?.customer_details?.timezone || "UTC";
  const dashaDate = new Intl.DateTimeFormat("en-IN", {
    timeZone: timezone, day: "numeric", month: "short", year: "numeric",
  });
  const formatPeriodDate = (localDate?: string, timestamp?: string) =>
    localDate || (timestamp && Number.isFinite(Date.parse(timestamp)) ? dashaDate.format(new Date(timestamp)) : "—");

  const evaluations = yogasDoshas.evaluations || [
    ...(yogasDoshas.yogas || lifePayload?.detected_yogas || []),
    ...(yogasDoshas.doshas || lifePayload?.detected_doshas || []),
  ];
  const planetRows = timeKnown
    ? Object.entries(planetsMap).length > 0
      ? Object.entries(planetsMap).map(([name, info]) => ({ planet: name, ...info, ...dignities[name] }))
      : lifePayload?.planetary_positions || []
    : savedChart ? lifePayload?.planetary_positions || [] : [];

  const activeModData = mods[selectedSystem];

  return (
    <div className="grid" style={{ gap: "1rem" }}>
      {caseId && (
        <KundliWorkspace35Tabs
          caseId={caseId}
          isAstro={isAstro}
          customer={customer}
          astroResults={astroResults}
          lifePayload={lifePayload}
          remedies={remedies}
          reports={reports}
          busy={busy}
          onGenerateKundli={onGenerateKundli}
          onGenerateAll19={onGenerateAll19}
          onGenerateLifeAnalysis={onGenerateLifeAnalysis}
          onGenerateRemedies={onGenerateRemedies}
          onApproveReport={onApproveReport}
          onGenerateBook={onGenerateBook}
          onDownloadPdf={onDownloadPdf}
        />
      )}
      {!caseId && isAstro && (
        <div className="card between">
          <div>
            <strong>Astronomical Calculation Controls</strong>
            <div className="muted">
              Runs real AstrologyAPI / Local Astronomy Engine (no mock coordinates or fabricated Lagna).
            </div>
          </div>
          <div className="row">
            <button type="button" className="btn btn-primary" disabled={!!busy} onClick={onGenerateKundli}>
              <Sun size={15} /> {busy === "kundli" ? "Calculating..." : "Generate Janam Kundli"}
            </button>
            <label className="row">
              <input type="checkbox" checked={outerPlanets} onChange={(event) => setOuterPlanets(event.target.checked)} />
              Include outer planets
            </label>
            <button type="button" className="btn btn-gold" disabled={!!busy} onClick={() => onGenerateAll19(outerPlanets)}>
              <Layers size={15} /> {busy === "all19" ? "Running 19 Systems..." : "Run All 19 Astrology Systems"}
            </button>
          </div>
        </div>
      )}

      {!vedic?.lagna && !astroResults && (
        <div className="card-ivory">
          <strong>No calculation stored yet for this case.</strong> Click <em>Generate Janam Kundli</em> or{" "}
          <em>Run All 19 Astrology Systems</em> to compute charts, Dasha, Shadbala, and Yogas.
        </div>
      )}

      {(vedic?.lagna || vedic?.janam_rashi) && (
        <>
          <div className="grid-4">
            <div className="stat-card">
              <div className="stat-label">Lagna (Ascendant)</div>
              <div className="stat-value" style={{ fontSize: "1.25rem" }}>
                {vedic.lagna || "Unavailable"}
                {typeof chart.ascendant_longitude === "number" && ` ${(chart.ascendant_longitude % 30).toFixed(5)}°`}
              </div>
              {timeKnown && chart.ascendant_nakshatra && (
                <div className="muted">{chart.ascendant_nakshatra} · Pada {chart.ascendant_pada}</div>
              )}
            </div>
            <div className="stat-card">
              <div className="stat-label">Janam Rashi (Moon)</div>
              <div className="stat-value" style={{ fontSize: "1.25rem" }}>
                {timeKnown ? vedic.janam_rashi || vedic.moon_sign || "—" : lifePayload?.kundli_summary?.possible_moon_signs?.join(" / ") || "Provisional"}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Nakshatra &amp; Pada</div>
              <div className="stat-value" style={{ fontSize: "1.2rem" }}>
                {timeKnown ? `${vedic.janam_nakshatra || "—"} (${vedic.nakshatra_pada ?? "—"})` : "Unavailable"}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Active Vimshottari Dasha</div>
              <div className="stat-value" style={{ fontSize: "1.1rem" }}>
                {[dasha.current_mahadasha, dasha.current_antardasha, dasha.current_pratyantardasha]
                  .filter(Boolean).map((period: any) => period.lord).join(" / ") || "Unavailable"}
              </div>
            </div>
          </div>

          {!timeKnown && <div className="alert alert-warn">Birth time could not be verified. Lagna, exact natal positions and Dasha dates are unavailable.</div>}
          {timeKnown && <div className="card">
            <div className="between" style={{ marginBottom: "0.75rem" }}>
              <h3>Janam Kundli &amp; Divisional Charts (Real Backend SVG)</h3>
              <div className="row">
                {vargaKeys.map((vk) => (
                  <button
                    key={vk}
                    type="button"
                    className={`tab-pill ${activeKey === vk ? "active" : ""}`}
                    onClick={() => setSelectedVarga(vk)}
                  >
                    {vk}
                  </button>
                ))}
              </div>
            </div>
            <div className="grid-2">
              <SafeSvgFrame title={`${activeKey} North Indian`} svg={d1NorthSvg} />
              <SafeSvgFrame title={`${activeKey} South Indian`} svg={d1SouthSvg} />
              {d1EastSvg && <SafeSvgFrame title={`${activeKey} East Indian`} svg={d1EastSvg} />}
              {d1WestSvg && <SafeSvgFrame title="Western Tropical Circular" svg={d1WestSvg} />}
            </div>
          </div>}

          {lucky?.lucky_numbers?.length > 0 && <div className="card">
            <h3>Traditional Numerology Preferences</h3>
            <div><strong>Lucky numbers</strong> · {lucky.lucky_numbers.join(", ")}</div>
            <div><strong>Lucky colors</strong> · {lucky.lucky_colors.join(", ")}</div>
            {lucky.mulank && <div className="muted">Based on Mulank {lucky.mulank}</div>}
          </div>}
          {avakhada?.available && <div className="card">
            <h3>Avakhada Chakra</h3>
            <div className="grid-3">
              {["varna", "vashya", "yoni", "gana", "nadi", "tatva", "yunja", "naming_syllable"].map((key) =>
                <div key={key}><strong>{key.replace(/_/g, " ")}</strong> · {avakhada[key]}</div>
              )}
              <div><strong>Paya (Moon house / Nakshatra)</strong> · {avakhada.paya.moon_house} / {avakhada.paya.birth_nakshatra}</div>
            </div>
          </div>}
          {planetRows.length > 0 && <div className="card">
            <h3>Nine Grahas Planetary Positions</h3>
            <div className="table-wrap" style={{ marginTop: "0.6rem" }}>
              <table>
                <thead>
                  <tr>
                    <th>Graha</th>
                    <th>Rashi</th>
                    <th>Degree</th>
                    <th>Nakshatra (Pada)</th>
                    <th>House</th>
                    <th>Dignity</th>
                    <th>Motion</th>
                  </tr>
                </thead>
                <tbody>
                  {planetRows.map((p: any) => (
                    <tr key={p.planet}>
                      <td><strong>{p.planet}</strong></td>
                      <td>{p.rashi_name || p.rashi || p.possible_signs?.join(" / ") || "—"}</td>
                      <td>
                        {typeof p.degree_in_rashi === "number" ? `${p.degree_in_rashi}°` : "—"}
                        {dms[p.planet] && <div className="muted">
                          {dms[p.planet].degree_in_rashi_dms.degrees}° {dms[p.planet].degree_in_rashi_dms.minutes}′ {dms[p.planet].degree_in_rashi_dms.seconds}″
                        </div>}
                      </td>
                      <td>{p.nakshatra_name || p.nakshatra || "-"} ({p.pada ?? "-"})</td>
                      <td>{p.house ?? "-"}</td>
                      <td>{p.dignity || "-"}</td>
                      <td>{timeKnown ? (p.is_retrograde ?? p.retrograde ? "Retrograde (R)" : "Direct") : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>}

          <div className="grid-2">
            <div className="card">
              <h3>Vimshottari Mahadasha Timeline</h3>
              <div className="muted">{timezone} · {dasha.year_days || chart.calculation_settings?.dasha_year_days || "—"} days per year</div>
              <div className="table-wrap" style={{ marginTop: "0.5rem" }}>
                <table>
                  <thead>
                    <tr>
                      <th>Lord</th>
                      <th>Start</th>
                      <th>End</th>
                      <th>Years</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(dasha?.mahadasha_timeline || dasha?.mahadashas || []).slice(0, 9).map((m: any, idx: number) => (
                      <tr key={idx}>
                        <td><strong>{m.lord}</strong></td>
                        <td>{formatPeriodDate(m.local_start_date, m.start_date || m.start)}</td>
                        <td>{formatPeriodDate(m.local_end_date, m.end_date || m.end)}</td>
                        <td>{m.duration_years ?? m.years ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="card">
              <h3>Birth Panchang, Yogas &amp; Doshas</h3>
              <div className="muted" style={{ marginBottom: "0.6rem" }}>
                Tithi: {formatAstroLabel(panchang?.tithi)} • Vaar: {formatAstroLabel(panchang?.vaar)} • Yoga: {formatAstroLabel(panchang?.yoga)} • Karana:{" "}
                {formatAstroLabel(panchang?.karana)}
              </div>
              <div className="grid" style={{ gap: "0.5rem" }}>
                {evaluations.map((item: any, index: number) => (
                  <details key={item.rule_id || index} className="card-ivory">
                    <summary>{item.name} · {(item.status || (item.present === false ? "INACTIVE" : "FORMED"))
                      .toLowerCase().replace(/_/g, " ")}</summary>
                    <div className="muted">{item.matched_conditions?.join(" · ") || item.detected_conditions || item.description}</div>
                    <div className="muted">{item.exceptions?.join(" ")}</div>
                    {item.rule_version && <div className="muted">
                      Rule {item.rule_id} · v{item.rule_version} · {item.verification_status?.replace(/_/g, " ")}
                    </div>}
                  </details>
                ))}
              </div>
            </div>
          </div>

          {yogini?.mahadashas?.length > 0 && <details className="card">
            <summary>Yogini Dasha · {yogini.cycle_years}-year cycle</summary>
            <ul>
              {yogini.mahadashas.map((period: any) => <li key={period.start_date}>
                {period.lord} ({yogini.ruling_planets[period.lord]}) · {formatPeriodDate(undefined, period.start_date)} to {formatPeriodDate(undefined, period.end_date)}
              </li>)}
            </ul>
          </details>}

          {(Object.keys(shadbalaPlanets).length > 0 || Object.keys(sav).length > 0) && (
            <div className="grid-2">
              {Object.keys(shadbalaPlanets).length > 0 && (
                <div className="card">
                  <h3>Shadbala Strength</h3>
                  <div className="muted">Approximate six-component scoring</div>
                  <div className="table-wrap" style={{ marginTop: "0.5rem" }}>
                    <table>
                      <thead>
                        <tr><th>Planet</th><th>Virupa</th><th>Rupa / Required</th><th>Ratio</th><th>Rank</th></tr>
                      </thead>
                      <tbody>
                        {Object.entries(shadbalaPlanets).map(([pl, sv]: [string, any]) => (
                          <tr key={pl}>
                            <td><strong>{pl}</strong></td>
                            <td>{sv?.total_virupas ?? "—"}</td>
                            <td>{sv?.total_rupas ?? "—"} / {sv?.minimum_required_rupas ?? "—"}</td>
                            <td>{sv?.strength_ratio ?? "—"}</td>
                            <td>{sv?.rank_by_ratio ?? "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {Object.keys(sav).length > 0 && (
                <div className="card">
                  <h3>Sarvashtakavarga (SAV Bindu per Rashi)</h3>
                  <div className="grid-3" style={{ marginTop: "0.5rem" }}>
                    {Object.entries(sav).map(([sign, pts]) => (
                      <div key={sign} className="card-ivory" style={{ padding: "0.55rem 0.75rem" }}>
                        <div className="muted">{sign}</div>
                        <strong style={{ fontSize: "1.1rem", color: "var(--navy)" }}>{String(pts)} Bindu</strong>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </>
      )}

      {/* 19 Astrology Systems Matrix */}
      <div className="card">
        <div className="between" style={{ marginBottom: "0.75rem" }}>
          <h3>
            <Cpu size={17} style={{ verticalAlign: "middle" }} /> All Astrology Systems Execution Matrix
          </h3>
          {astroResults?.engine_version && (
            <span className="muted">
              Run v{astroResults.run_version} • {astroResults.engine_name}
            </span>
          )}
        </div>
        {Object.keys(mods).length === 0 ? (
          <div className="muted">Run "Generate All 19 Astrology Systems" above to populate multi-system results.</div>
        ) : (
          <>
            <div className="row" style={{ marginBottom: "0.85rem" }}>
              {Object.entries(mods).map(([sysKey, sysVal]) => (
                <button
                  key={sysKey}
                  type="button"
                  className={`tab-pill ${selectedSystem === sysKey ? "active" : ""}`}
                  onClick={() => setSelectedSystem(sysKey)}
                >
                  {sysKey.toUpperCase()} <StatusBadge value={sysVal?.status} />
                </button>
              ))}
            </div>
            {activeModData && (
              <div className="card-ivory">
                <div className="between" style={{ marginBottom: "0.5rem" }}>
                  <strong>{selectedSystem.toUpperCase()} — {activeModData.engine_name}</strong>
                  <StatusBadge value={activeModData.status} />
                </div>
                {activeModData.missing_inputs?.length > 0 && (
                  <div className="alert alert-warn">
                    Missing Inputs / Dependency: {activeModData.missing_inputs.join(", ")}
                  </div>
                )}
                <pre
                  style={{
                    background: "#0b1220",
                    color: "#e2e8f0",
                    padding: "0.85rem",
                    borderRadius: 8,
                    overflow: "auto",
                    maxHeight: 360,
                    fontSize: "0.78rem",
                  }}
                >
                  {JSON.stringify(activeModData.data, null, 2)}
                </pre>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
