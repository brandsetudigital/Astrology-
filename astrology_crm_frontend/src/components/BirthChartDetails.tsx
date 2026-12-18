import React, { useState } from "react";
import { SafeSvgFrame } from "./StatusBadge";

type Period = { lord: string; start_date: string; end_date: string };
type Named = { name: string };
type Varga = Named & { svg: string | null; ascendant: string | null };
type Indicator = Named & {
  source: string;
  rule?: string;
  details?: string;
  present?: boolean;
  cancellations?: string[];
  from_lagna_house?: number;
  from_moon_house?: number;
};

export type KundliDetails = {
  chart: {
    local_datetime: string;
    iana_timezone: string;
    engine_name: string;
    ayanamsa_mode: string;
    ayanamsa_value: number;
    house_system: string;
    ascendant_longitude: number | null;
    ascendant_nakshatra: string | null;
    ascendant_pada: number | null;
    warnings: string[];
    planets: Record<string, {
      rashi_name: string;
      degree_in_rashi: number;
      nakshatra_name: string;
      pada: number;
      house: number | null;
      is_retrograde: boolean;
    }>;
    houses: {
      house_number: number;
      rashi_name: string;
      rashi_lord: string;
      degree_in_rashi: number;
      cusp_longitude: number;
    }[];
  };
  bhavas?: { house_number: number; lord: string; lord_placed_in_house: number | null; occupants: string[] }[];
  north_indian_svg: string | null;
  divisional_charts: Record<string, Varga>;
  planetary_dignities: Record<string, { dignity: string; is_combust: boolean }>;
  vimshottari_dasha: {
    birth_nakshatra_lord: string;
    balance_at_birth_years: number;
    reference_datetime: string;
    current_mahadasha: Period | null;
    current_antardasha: Period | null;
    current_pratyantardasha: Period | null;
    mahadashas: (Period & { antardashas: Period[] })[];
  };
  gochar: {
    transit_datetime_utc: string;
    sade_sati_phase: string | null;
    planets: Record<string, {
      transit_rashi: string;
      house_from_natal_moon: number;
      house_from_natal_lagna: number | null;
      is_retrograde: boolean;
    }>;
  };
  birth_panchang: {
    tithi: Named & { paksha: string };
    vaar: Named;
    nakshatra: Named & { pada: number };
    yoga: Named;
    karana: string;
  };
  yogas_and_doshas: { yogas: Indicator[]; doshas: Indicator[] };
  shadbala: {
    planets?: Record<string, { total_rupas: number; minimum_required_rupas: number }>;
  };
  ashtakavarga: {
    sarvashtakavarga?: Record<string, number>;
  };
};

function Facts({ entries }: { entries: [string, React.ReactNode][] }) {
  return <dl className="grid-3" style={{ margin: 0 }}>
    {entries.map(([label, value]) => <div key={label} className="card-ivory">
      <dt className="muted">{label}</dt>
      <dd style={{ margin: 0, fontWeight: 700 }}>{value}</dd>
    </div>)}
  </dl>;
}

function ChartTable({ label, columns, rows }: {
  label: string;
  columns: string[];
  rows: React.ReactNode[][];
}) {
  return <div className="table-wrap" role="region" aria-label={label} tabIndex={0}>
    <table aria-label={label}>
      <thead><tr>{columns.map((column) => <th key={column} scope="col">{column}</th>)}</tr></thead>
      <tbody>{rows.map(([heading, ...cells], index) => <tr key={index}>
        <th scope="row">{heading}</th>
        {cells.map((cell, column) => <td key={columns[column + 1]}>{cell}</td>)}
      </tr>)}</tbody>
    </table>
  </div>;
}

export function BirthChartHighlights({ details, rashiName }: {
  details: KundliDetails;
  rashiName: (sign: string) => string;
}) {
  const { chart } = details;
  const moon = chart.planets.Moon;
  const ascendantDegree = chart.ascendant_longitude === null
    ? null : `${(chart.ascendant_longitude % 30).toFixed(2)}°`;
  const localTime = new Intl.DateTimeFormat("en-IN", {
    dateStyle: "long", timeStyle: "medium", timeZone: chart.iana_timezone,
  }).format(new Date(chart.local_datetime));

  return <>
    <p className="muted">{localTime} · {chart.iana_timezone}</p>
    <Facts entries={[
      ["Sun sign", rashiName(chart.planets.Sun.rashi_name)],
      ["Birth Nakshatra", `${moon.nakshatra_name} · Pada ${moon.pada}`],
      ["Ascendant Nakshatra", chart.ascendant_nakshatra
        ? [chart.ascendant_nakshatra, `Pada ${chart.ascendant_pada}`, ascendantDegree].filter(Boolean).join(" · ")
        : "—"],
    ]} />
    {chart.warnings.length > 0 && <ul className="muted">{chart.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>}
  </>;
}

function DivisionalCharts({ charts, rashiName }: {
  charts: Record<string, Varga>;
  rashiName: (sign: string) => string;
}) {
  const [selected, setSelected] = useState("");
  function renderChart(code: string, chart: Varga) {
    return <div key={code} className="grid">
      <SafeSvgFrame title={`${code} ${chart.name}`} svg={chart.svg} />
      {chart.ascendant && <p className="muted">Lagna · {rashiName(chart.ascendant)}</p>}
    </div>;
  }
  const otherCharts = Object.entries(charts).filter(([code]) => code !== "D9" && code !== "D10");
  return <section className="card grid">
    <h3>Divisional charts</h3>
    <div className="grid-2">
      {(["D9", "D10"]).map((code) => charts[code] && renderChart(code, charts[code]))}
    </div>
    {otherCharts.length > 0 && <div className="field">
      <label htmlFor="kundli-varga">More divisional charts</label>
      <select id="kundli-varga" value={selected} onChange={(event) => setSelected(event.target.value)}>
        <option value="">Choose a chart</option>
        {otherCharts.map(([code, chart]) => <option key={code} value={code}>{code} {chart.name}</option>)}
      </select>
    </div>}
    {selected && charts[selected] && renderChart(selected, charts[selected])}
  </section>;
}

export function nextAntardasha(dasha: KundliDetails["vimshottari_dasha"]) {
  const reference = Date.parse(dasha.reference_datetime);
  return dasha.mahadashas.flatMap((period) => period.antardashas)
    .find((period) => Date.parse(period.start_date) > reference);
}

function DashaTimeline({ dasha, grahaName, formatDate }: {
  dasha: KundliDetails["vimshottari_dasha"];
  grahaName: (planet: string) => string;
  formatDate: (date: string) => string;
}) {
  const { current_mahadasha: maha, current_antardasha: antar, current_pratyantardasha: pratyantar } = dasha;
  const next = nextAntardasha(dasha);
  function periodLabel(period: Period | null) {
    return period ? <>{grahaName(period.lord)} <span className="muted">· {formatDate(period.start_date)} to {formatDate(period.end_date)}</span></> : "—";
  }
  return <section className="card grid">
    <h3>Vimshottari Dasha</h3>
    <p className="muted">As of {formatDate(dasha.reference_datetime)} in the birthplace timezone.</p>
    <Facts entries={[
      ["Current Mahadasha", periodLabel(maha)],
      ["Current Antardasha", periodLabel(antar)],
      ["Current Pratyantardasha", periodLabel(pratyantar)],
      ["Next Antardasha", periodLabel(next ?? null)],
    ]} />
    <p>The timeline starts at birth with the remaining {dasha.balance_at_birth_years.toFixed(2)} years of {grahaName(dasha.birth_nakshatra_lord)} Mahadasha, calculated from the Moon’s position within the birth Nakshatra. Period names and dates alone cannot tell what happened in childhood.</p>
    <details>
      <summary>Complete Mahadasha and Antardasha timeline</summary>
      <div className="grid" style={{ marginTop: "0.75rem" }}>
        {dasha.mahadashas.map((period) => <details key={period.start_date} open={period.start_date === maha?.start_date}>
          <summary>{periodLabel(period)}</summary>
          <ChartTable label={`${period.lord} Antardasha periods`} columns={["Antardasha", "Starts", "Ends"]}
            rows={period.antardashas.map((subperiod) => [
              grahaName(subperiod.lord), formatDate(subperiod.start_date), formatDate(subperiod.end_date),
            ])} />
        </details>)}
      </div>
    </details>
  </section>;
}

export function BirthChartDetails({ details, rashiName, grahaName }: {
  details: KundliDetails;
  rashiName: (sign: string) => string;
  grahaName: (planet: string) => string;
}) {
  const { chart, gochar, birth_panchang: panchang, yogas_and_doshas: indicators } = details;
  const planets = Object.entries(chart.planets);
  const dates = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeZone: chart.iana_timezone });
  const formatDate = (date: string) => dates.format(new Date(date));
  const strength = details.shadbala.planets;
  const points = details.ashtakavarga.sarvashtakavarga;
  return <>
    <DashaTimeline dasha={details.vimshottari_dasha} grahaName={grahaName} formatDate={formatDate} />
    <section className="card grid">
      <h3>Natal planets and houses</h3>
      <ChartTable label="Planetary placements" columns={["Planet", "Sign", "Degree in sign", "House", "Nakshatra", "Pada", "Motion", "Dignity"]}
        rows={planets.map(([planet, placement]) => {
          const dignity = details.planetary_dignities[planet];
          return [
            grahaName(planet), rashiName(placement.rashi_name), `${placement.degree_in_rashi.toFixed(2)}°`,
            placement.house ?? "—", placement.nakshatra_name, placement.pada,
            placement.is_retrograde ? "Retrograde" : "Direct",
            dignity ? [dignity.dignity.replace(/_/g, " "), dignity.is_combust ? "combust" : ""].filter(Boolean).join(", ") : "—",
          ];
        })} />
      <h4 id="kundli-houses">All 12 bhavas and their degrees</h4>
      {chart.house_system === "whole_sign" && <p>Each whole-sign bhava begins at 0° of its sign. The Lagna degree marks the exact rising point within the first sign. The planet degrees in the table above show where the grahas sit inside their signs.</p>}
      <p className="muted">{new Set(planets.map(([, placement]) => placement.house).filter((house) => house != null)).size} of 12 bhavas contain planets. Empty bhavas still have a sign and a lord.</p>
      <ChartTable label="Birth chart houses" columns={["Bhava", "Sign", "Start in sign", "Zodiac longitude", "Lord and placement", "Planets"]}
        rows={chart.houses.map((house) => [
          house.house_number, rashiName(house.rashi_name),
          `${house.degree_in_rashi.toFixed(2)}°`, `${house.cusp_longitude.toFixed(2)}°`,
          [grahaName(house.rashi_lord), chart.planets[house.rashi_lord]?.house && `H${chart.planets[house.rashi_lord].house}`].filter(Boolean).join(" · "),
          planets.filter(([, placement]) => placement.house === house.house_number)
            .map(([planet, placement]) => `${grahaName(planet)} ${placement.degree_in_rashi.toFixed(2)}°`).join(", ") || "Empty",
        ])} />
    </section>
    <DivisionalCharts charts={details.divisional_charts} rashiName={rashiName} />
    <section className="card grid">
      <h3>Current Gochar</h3>
      <p className="muted">Transit snapshot for {formatDate(gochar.transit_datetime_utc)}. Sade Sati · {gochar.sade_sati_phase ?? "Inactive"}.</p>
      <ChartTable label="Current transits" columns={["Planet", "Transit sign", "From natal Moon", "From Lagna", "Motion"]}
        rows={Object.entries(gochar.planets).map(([planet, transit]) => [
          grahaName(planet), rashiName(transit.transit_rashi), transit.house_from_natal_moon,
          transit.house_from_natal_lagna ?? "—", transit.is_retrograde ? "Retrograde" : "Direct",
        ])} />
    </section>
    <section className="card grid">
      <h3>Yogas and Doshas</h3>
      <p className="muted">Traditional combinations checked against the birth chart.</p>
      {indicators.yogas.length + indicators.doshas.length === 0 && <p>No combinations matched the engine’s rules.</p>}
      {[...indicators.yogas, ...indicators.doshas].map((item) => <div className="card-ivory" key={item.name}>
        <strong>{item.name}{item.present === false ? " · Cancellation applies" : ""}</strong>
        {item.from_lagna_house != null && <p>Mars in house {item.from_lagna_house} from Lagna and house {item.from_moon_house} from the Moon.</p>}
        {(item.rule || item.details) && <p>{item.rule || item.details}</p>}
        {!!item.cancellations?.length && <p>{item.cancellations.join(". ")}</p>}
        <small className="muted">{item.source}</small>
      </div>)}
    </section>
    <section className="card grid">
      <h3>Birth Panchang</h3>
      <Facts entries={[
        ["Vaar", panchang.vaar.name], ["Tithi", `${panchang.tithi.name} · ${panchang.tithi.paksha}`],
        ["Nakshatra", `${panchang.nakshatra.name} · Pada ${panchang.nakshatra.pada}`],
        ["Nitya Yoga", panchang.yoga.name], ["Karana", panchang.karana],
      ]} />
      <details>
        <summary>Planetary strength and calculation settings</summary>
        <div className="grid" style={{ marginTop: "0.75rem" }}>
          {strength && <ChartTable label="Shadbala" columns={["Planet", "Shadbala (rupas)", "Traditional minimum"]}
            rows={Object.entries(strength).map(([planet, value]) => [grahaName(planet), value.total_rupas, value.minimum_required_rupas])} />}
          {points && <ChartTable label="Sarvashtakavarga" columns={["Sign", "Sarvashtakavarga points"]}
            rows={Object.entries(points).map(([sign, value]) => [rashiName(sign), value])} />}
          <p className="muted">{chart.engine_name} · {chart.ayanamsa_mode} ({chart.ayanamsa_value.toFixed(3)}°) · {chart.house_system.replace(/_/g, " ")} houses</p>
        </div>
      </details>
    </section>
  </>;
}
