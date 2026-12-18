"""Self-contained internal Backend QA & Kundli Testing Console HTML (development only)."""

TEST_UI_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Astrology CRM — Backend QA & Kundli Test Console</title>
  <style>
    :root {
      --bg: #0f172a; --card: #1e293b; --border: #334155; --text: #f1f5f9;
      --muted: #94a3b8; --accent: #f59e0b; --accent2: #38bdf8; --ok: #22c55e; --err: #ef4444;
    }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: system-ui, -apple-system, Segoe UI, sans-serif; background: var(--bg); color: var(--text); padding: 16px; line-height: 1.45; }
    .wrap { max-width: 1280px; margin: 0 auto; display: grid; gap: 16px; }
    .header { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; border-bottom: 1px solid var(--border); padding-bottom: 12px; }
    .card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }
    .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; }
    .grid-3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px; }
    label { display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; }
    input, select, textarea { width: 100%; padding: 8px 10px; border-radius: 6px; border: 1px solid var(--border); background: #0b1220; color: var(--text); font-size: 13px; }
    button { background: var(--accent); color: #111827; border: 0; border-radius: 6px; padding: 8px 14px; font-weight: 600; cursor: pointer; font-size: 13px; }
    button.sec { background: #334155; color: var(--text); }
    button.blue { background: var(--accent2); color: #0f172a; }
    button.ok { background: var(--ok); color: #052e16; }
    button:disabled { opacity: 0.5; cursor: not-allowed; }
    .row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
    .pill { display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 600; background: #334155; }
    .pill.ok { background: #14532d; color: #86efac; }
    .pill.err { background: #7f1d1d; color: #fca5a5; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 8px; }
    th, td { border: 1px solid var(--border); padding: 6px 8px; text-align: left; }
    th { background: #0b1220; color: var(--accent); }
    .svg-box { background: #fffdf7; border-radius: 8px; padding: 8px; display: inline-block; max-width: 100%; overflow: auto; }
    pre { background: #020617; border: 1px solid var(--border); border-radius: 8px; padding: 12px; overflow: auto; max-height: 420px; font-size: 12px; color: #cbd5e1; }
    .tabs { display: flex; gap: 8px; flex-wrap: wrap; }
    .tab-btn.active { background: var(--accent2); color: #0f172a; }
    .hidden { display: none; }
    .status-bar { font-size: 13px; padding: 8px 12px; border-radius: 6px; background: #0b1220; border: 1px solid var(--border); }
  </style>
</head>
<body>
<div class="wrap">
  <div class="header">
    <div>
      <h2 style="margin:0;">Astrology CRM — Backend Test Console</h2>
      <div style="font-size:12px;color:var(--muted);">Verify live Kundli, Graha degrees, SVG Charts, 19 Modules, AI Q&amp;A, Remedies &amp; PDF Reports</div>
    </div>
    <div class="row">
      <span id="authStatus" class="pill err">Not Logged In</span>
      <button class="sec" onclick="quickLogin('astrologer@astrocrm.local','StrongPassword123!')">Login Astrologer</button>
      <button class="sec" onclick="quickLogin('telecaller@astrocrm.local','StrongPassword123!')">Login Telecaller</button>
    </div>
  </div>

  <div id="statusMsg" class="status-bar">Ready. Click <b>Login Astrologer</b> or <b>Login Telecaller</b> to start testing.</div>

  <div class="tabs">
    <button id="tabBtnQuick" class="tab-btn active" onclick="switchTab('quick')">1. Quick Kundli &amp; Module Tester</button>
    <button id="tabBtnCrm" class="tab-btn sec" onclick="switchTab('crm')">2. Full CRM Case + AI + PDF Flow</button>
    <button id="tabBtnJson" class="tab-btn sec" onclick="switchTab('json')">3. Raw API JSON Inspector</button>
  </div>

  <!-- TAB 1: QUICK KUNDLI -->
  <div id="tabQuick" class="card">
    <h3 style="margin-top:0;">Quick Kundli &amp; Location Tester</h3>
    <div class="grid-3">
      <div><label>Birth Place (City, Country)</label><div class="row"><input id="qPlace" value="Indore, Madhya Pradesh, India" style="flex:1" /><button class="blue" onclick="resolvePlace('q')">Lookup</button></div></div>
      <div><label>Date of Birth</label><input id="qDob" type="date" value="1998-08-15" /></div>
      <div><label>Birth Time (HH:MM)</label><input id="qTime" value="10:30" /></div>
      <div><label>Time Accuracy</label><select id="qAcc"><option value="exact" selected>exact</option><option value="estimated">estimated</option><option value="unknown">unknown</option></select></div>
      <div><label>Latitude</label><input id="qLat" type="number" step="0.0001" value="22.7196" /></div>
      <div><label>Longitude</label><input id="qLon" type="number" step="0.0001" value="75.8577" /></div>
      <div><label>IANA Timezone</label><input id="qTz" value="Asia/Kolkata" /></div>
      <div><label>Ayanamsa</label><select id="qAyanamsa"><option value="lahiri" selected>lahiri</option><option value="kp">kp</option><option value="raman">raman</option><option value="tropical">tropical</option></select></div>
      <div><label>Full Name (for Numerology)</label><input id="qName" value="Rahul Sharma" /></div>
    </div>
    <div class="row" style="margin-top:12px;">
      <button onclick="runQuickKundli()">Generate Kundli</button>
      <button class="blue" onclick="runQuickModule('/astrology/kp')">Run KP</button>
      <button class="blue" onclick="runQuickModule('/astrology/jaimini')">Run Jaimini</button>
      <button class="blue" onclick="runQuickModule('/astrology/lal-kitab')">Run Lal Kitab</button>
      <button class="blue" onclick="runQuickModule('/astrology/western')">Run Western</button>
      <button class="blue" onclick="runQuickModule('/astrology/chinese')">Run Chinese BaZi</button>
      <button class="blue" onclick="runQuickNumerology()">Run Numerology</button>
    </div>

    <div id="kundliVisual" class="hidden" style="margin-top:16px;">
      <div class="grid-3" id="kundliMeta"></div>
      <div class="grid-2" style="margin-top:12px;">
        <div><h4>North Indian Chart (D1)</h4><div id="northSvg" class="svg-box"></div></div>
        <div><h4>South Indian Chart (D1)</h4><div id="southSvg" class="svg-box"></div></div>
      </div>
      <h4 style="margin-top:16px;">Planetary Positions (Graha Sthiti)</h4>
      <div style="overflow-x:auto;">
        <table>
          <thead><tr><th>Planet</th><th>Rashi (Vedic)</th><th>Degree</th><th>House</th><th>Nakshatra (Pada)</th><th>Lord</th><th>Motion</th></tr></thead>
          <tbody id="planetsBody"></tbody>
        </table>
      </div>
      <div class="grid-2" style="margin-top:12px;">
        <div class="card" style="background:#0b1220;"><h4>Vimshottari Dasha</h4><div id="dashaBox"></div></div>
        <div class="card" style="background:#0b1220;"><h4>Yogas &amp; Doshas</h4><div id="yogaBox"></div></div>
      </div>
    </div>
  </div>

  <!-- TAB 2: FULL CRM FLOW -->
  <div id="tabCrm" class="card hidden">
    <h3 style="margin-top:0;">Full Telecaller → Astrologer → AI → Remedies → Approved PDF Flow</h3>
    <div class="grid-3">
      <div><label>Customer Name</label><input id="cName" value="Test Customer" /></div>
      <div><label>Mobile Number</label><input id="cMobile" value="+919876540001" /></div>
      <div><label>Birth Place</label><div class="row"><input id="cPlace" value="Indore, India" style="flex:1" /><button class="sec" onclick="resolvePlace('c')">Find</button></div></div>
      <div><label>DOB</label><input id="cDob" type="date" value="1995-05-10" /></div>
      <div><label>Birth Time</label><input id="cTime" value="08:15:00" /></div>
      <div><label>Lat / Lon / TZ</label><div class="row"><input id="cLat" value="22.7196" style="width:32%" /><input id="cLon" value="75.8577" style="width:32%" /><input id="cTz" value="Asia/Kolkata" style="width:32%" /></div></div>
    </div>
    <div class="grid-2" style="margin-top:10px;">
      <div><label>Customer Question</label><input id="cQuestion" value="Meri job aur career growth kab hogi aur kya upay karein?" /></div>
      <div><label>Language</label><select id="cLang"><option value="hinglish" selected>hinglish</option><option value="en">en</option><option value="hi">hi</option></select></div>
    </div>
    <div class="row" style="margin-top:12px;">
      <button onclick="runFullCrmPipeline()">Run Complete Pipeline (Create Customer → Case → Kundli → AI → Remedies → Approve → PDF)</button>
      <a id="pdfDownloadLink" class="hidden" target="_blank"><button class="ok" type="button">Download Generated PDF</button></a>
    </div>
    <div id="crmSummary" style="margin-top:12px;"></div>
  </div>

  <!-- TAB 3: RAW JSON -->
  <div id="tabJson" class="card hidden">
    <div class="row" style="justify-content:space-between;margin-bottom:8px;">
      <h3 style="margin:0;">Latest Raw API Response JSON</h3>
      <span id="lastEndpoint" class="pill">-</span>
    </div>
    <pre id="rawJson">Run any API action to inspect full raw JSON here.</pre>
  </div>
</div>

<script>
const API = "/api/v1";
let authToken = localStorage.getItem("qa_token") || "";
let currentUser = null;

function setStatus(msg, ok=true) {
  const el = document.getElementById("statusMsg");
  el.textContent = msg;
  el.style.borderColor = ok ? "var(--border)" : "var(--err)";
}

function showRaw(endpoint, data) {
  document.getElementById("lastEndpoint").textContent = endpoint;
  document.getElementById("rawJson").textContent = JSON.stringify(data, null, 2);
}

function switchTab(name) {
  ["quick","crm","json"].forEach(t => {
    document.getElementById("tab" + t[0].toUpperCase() + t.slice(1)).classList.toggle("hidden", t !== name);
    document.getElementById("tabBtn" + t[0].toUpperCase() + t.slice(1)).classList.toggle("active", t === name);
    document.getElementById("tabBtn" + t[0].toUpperCase() + t.slice(1)).classList.toggle("sec", t !== name);
  });
}

async function apiFetch(path, opts={}) {
  const headers = Object.assign({"Content-Type": "application/json"}, opts.headers || {});
  if (authToken) headers["Authorization"] = "Bearer " + authToken;
  const res = await fetch(API + path, Object.assign({}, opts, {headers}));
  const text = await res.text();
  let data;
  try { data = JSON.parse(text); } catch { data = text; }
  showRaw((opts.method || "GET") + " " + path + " (" + res.status + ")", data);
  if (!res.ok) throw new Error(typeof data === "object" ? JSON.stringify(data.error || data) : text);
  return data;
}

async function quickLogin(email, password) {
  try {
    const res = await apiFetch("/auth/login", {method:"POST", body: JSON.stringify({email, password})});
    authToken = res.access_token;
    currentUser = res.user;
    localStorage.setItem("qa_token", authToken);
    const pill = document.getElementById("authStatus");
    pill.textContent = res.user.role.toUpperCase() + ": " + res.user.email;
    pill.className = "pill ok";
    setStatus("Logged in as " + res.user.full_name + " (" + res.user.role + ")");
  } catch (e) { setStatus("Login failed: " + e.message, false); }
}

async function resolvePlace(prefix) {
  try {
    const place = document.getElementById(prefix + "Place").value;
    const res = await apiFetch("/locations/resolve", {method:"POST", body: JSON.stringify({place})});
    if (!res.resolved) return setStatus("Place not found in offline gazetteer; enter lat/lon manually.", false);
    document.getElementById(prefix + "Lat").value = res.latitude;
    document.getElementById(prefix + "Lon").value = res.longitude;
    document.getElementById(prefix + "Tz").value = res.iana_timezone;
    setStatus("Resolved " + place + " -> " + res.latitude + ", " + res.longitude + " (" + res.iana_timezone + ")");
  } catch (e) { setStatus("Location lookup failed (login first): " + e.message, false); }
}

function quickBirthPayload() {
  const acc = document.getElementById("qAcc").value;
  return {
    date_of_birth: document.getElementById("qDob").value,
    birth_time: acc === "unknown" ? null : document.getElementById("qTime").value,
    birth_time_accuracy: acc,
    latitude: parseFloat(document.getElementById("qLat").value),
    longitude: parseFloat(document.getElementById("qLon").value),
    iana_timezone: document.getElementById("qTz").value,
    ayanamsa: document.getElementById("qAyanamsa").value,
  };
}

async function runQuickKundli() {
  try {
    const res = await apiFetch("/astrology/kundli", {method:"POST", body: JSON.stringify(quickBirthPayload())});
    const d = res.data;
    document.getElementById("kundliVisual").classList.remove("hidden");
    document.getElementById("kundliMeta").innerHTML = [
      ["Lagna", d.lagna || "Omitted (Unknown Time)"],
      ["Janam Rashi", d.janam_rashi],
      ["Sun Sign", d.sun_sign],
      ["Nakshatra (Pada)", d.janam_nakshatra + " (Pada " + d.nakshatra_pada + ")"],
      ["Ayanamsa", (d.chart.ayanamsa_mode || "") + " " + (d.chart.ayanamsa_value || "") + "°"],
      ["Engine", res.engine_name + " (" + res.status + ")"]
    ].map(([k,v]) => `<div class="card" style="background:#0b1220;padding:10px;"><label>${k}</label><b>${v}</b></div>`).join("");

    document.getElementById("northSvg").innerHTML = (d.chart_layouts && d.chart_layouts.north_indian_svg) || "N/A";
    document.getElementById("southSvg").innerHTML = (d.chart_layouts && d.chart_layouts.south_indian_svg) || "N/A";

    const tbody = document.getElementById("planetsBody");
    tbody.innerHTML = Object.entries(d.chart.planets).map(([name, p]) =>
      `<tr><td><b>${name}</b></td><td>${p.rashi_name} (${p.vedic_rashi_name})</td><td>${Number(p.degree_in_rashi).toFixed(2)}°</td><td>${p.house ?? "-"}</td><td>${p.nakshatra_name} (${p.pada})</td><td>${p.rashi_lord}</td><td>${p.is_retrograde ? "Retrograde" : "Direct"}</td></tr>`
    ).join("");

    const maha = d.vimshottari_dasha.current_mahadasha || {};
    const antar = d.vimshottari_dasha.current_antardasha || {};
    document.getElementById("dashaBox").innerHTML =
      `<div><b>Current Mahadasha:</b> ${maha.lord || "-"} (${(maha.start_date||"").slice(0,10)} to ${(maha.end_date||"").slice(0,10)})</div>` +
      `<div><b>Current Antardasha:</b> ${antar.lord || "-"} (${(antar.start_date||"").slice(0,10)} to ${(antar.end_date||"").slice(0,10)})</div>`;

    const yogas = (d.yogas_and_doshas.yogas || []).map(y => `<span class="pill ok">${y.name}</span>`).join(" ") || "None";
    const doshas = (d.yogas_and_doshas.doshas || []).filter(x => x.present).map(x => `<span class="pill err">${x.name}</span>`).join(" ") || "None active";
    document.getElementById("yogaBox").innerHTML = `<div><b>Yogas:</b> ${yogas}</div><div style="margin-top:8px;"><b>Doshas:</b> ${doshas}</div>`;
    setStatus("Kundli calculated! Switch to Tab 3 to inspect full Shodashavarga, Shadbala, Ashtakavarga & Gochar JSON.");
  } catch (e) { setStatus("Error: " + e.message, false); }
}

async function runQuickModule(endpoint) {
  try {
    const res = await apiFetch(endpoint, {method:"POST", body: JSON.stringify(quickBirthPayload())});
    setStatus(endpoint + " -> " + res.status + ". Check Tab 3 (Raw JSON Inspector) for full details.");
  } catch (e) { setStatus("Error: " + e.message, false); }
}

async function runQuickNumerology() {
  try {
    const res = await apiFetch("/astrology/numerology", {
      method:"POST",
      body: JSON.stringify({full_name: document.getElementById("qName").value, date_of_birth: document.getElementById("qDob").value})
    });
    setStatus("Numerology Mulank=" + res.data.dob_numbers.mulank + ", Bhagyank=" + res.data.dob_numbers.bhagyank + ". See Tab 3 for full JSON.");
  } catch (e) { setStatus("Error: " + e.message, false); }
}

async function runFullCrmPipeline() {
  const out = document.getElementById("crmSummary");
  const dl = document.getElementById("pdfDownloadLink");
  dl.classList.add("hidden");
  try {
    // 1. Login Telecaller to create customer + problem + case
    const tel = await apiFetch("/auth/login", {method:"POST", body: JSON.stringify({email:"telecaller@astrocrm.local", password:"StrongPassword123!"})});
    authToken = tel.access_token;
    const astList = await apiFetch("/astrologers");
    const astId = astList[0].id;

    const cust = await apiFetch("/customers", {method:"POST", body: JSON.stringify({
      full_name: document.getElementById("cName").value,
      mobile_number: document.getElementById("cMobile").value,
      date_of_birth: document.getElementById("cDob").value,
      birth_time: document.getElementById("cTime").value,
      birth_time_accuracy: "exact",
      birth_place: document.getElementById("cPlace").value,
      latitude: parseFloat(document.getElementById("cLat").value),
      longitude: parseFloat(document.getElementById("cLon").value),
      iana_timezone: document.getElementById("cTz").value,
      preferred_language: document.getElementById("cLang").value,
      allow_duplicate: true
    })});

    await apiFetch(`/customers/${cust.id}/problems`, {method:"POST", body: JSON.stringify({
      category: "job",
      problem_title: "Consultation Query",
      detailed_description: document.getElementById("cQuestion").value,
      customer_question: document.getElementById("cQuestion").value
    })});

    const kase = await apiFetch("/cases", {method:"POST", body: JSON.stringify({
      customer_id: cust.id,
      assigned_astrologer_id: astId,
      consultation_language: document.getElementById("cLang").value,
      problem_summary: document.getElementById("cQuestion").value
    })});

    // 2. Switch to Astrologer
    const ast = await apiFetch("/auth/login", {method:"POST", body: JSON.stringify({email:"astrologer@astrocrm.local", password:"StrongPassword123!"})});
    authToken = ast.access_token;
    document.getElementById("authStatus").textContent = "ASTROLOGER: " + ast.user.email;
    document.getElementById("authStatus").className = "pill ok";

    const kundli = await apiFetch(`/cases/${kase.id}/generate-kundli`, {method:"POST"});
    const ai = await apiFetch(`/cases/${kase.id}/ai/ask`, {method:"POST", body: JSON.stringify({
      question: document.getElementById("cQuestion").value,
      language: document.getElementById("cLang").value,
      analysis_mode: "all_applicable"
    })});
    const rems = await apiFetch(`/cases/${kase.id}/generate-remedies`, {method:"POST"});
    await apiFetch(`/cases/${kase.id}/approve`, {method:"POST"});
    const rpt = await apiFetch(`/cases/${kase.id}/generate-report`, {method:"POST", body: JSON.stringify({language: document.getElementById("cLang").value})});

    out.innerHTML = `<div class="card" style="background:#0b1220;">
      <div><b>Case:</b> ${kase.case_number} (<code>${kase.id}</code>)</div>
      <div><b>Lagna / Rashi / Nakshatra:</b> ${kundli.result.data.lagna} / ${kundli.result.data.janam_rashi} / ${kundli.result.data.janam_nakshatra}</div>
      <div><b>AI Summary:</b> ${ai.combined_summary}</div>
      <div><b>Approved Remedies (${rems.count}):</b> ${rems.remedies.map(r => r.remedy_name).join(", ")}</div>
      <div><b>Report Ready:</b> ${rpt.report_number} (${rpt.file_size_bytes} bytes)</div>
    </div>`;

    // Download link via authorized fetch blob
    dl.classList.remove("hidden");
    dl.onclick = async (ev) => {
      ev.preventDefault();
      const resp = await fetch(rpt.download_url, {headers: {"Authorization": "Bearer " + authToken}});
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = rpt.file_name; a.click();
    };
    setStatus("Full CRM pipeline completed! Click 'Download Generated PDF' or inspect Tab 3.");
  } catch (e) { setStatus("Pipeline failed: " + e.message, false); }
}

if (authToken) {
  apiFetch("/auth/me").then(u => {
    currentUser = u;
    const pill = document.getElementById("authStatus");
    pill.textContent = u.role.toUpperCase() + ": " + u.email;
    pill.className = "pill ok";
  }).catch(() => { authToken = ""; localStorage.removeItem("qa_token"); });
}
</script>
</body>
</html>
"""
