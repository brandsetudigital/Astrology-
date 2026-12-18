import React, { useEffect, useState } from "react";
import { Sparkles, CheckCircle2, CreditCard, Eye, Download } from "lucide-react";
import { publicStoreApi } from "../api/endpoints";
import { ApiError } from "../api/client";
import type { OrderItem, PackageItem } from "../types/api";
import { ErrorBanner, StatusBadge, SuccessBanner } from "../components/StatusBadge";

export function PublicStorePage() {
  const [packages, setPackages] = useState<PackageItem[]>([]);
  const [selectedPkg, setSelectedPkg] = useState("3M");
  const [fullName, setFullName] = useState("");
  const [mobile, setMobile] = useState("");
  const [email, setEmail] = useState("");
  const [dob, setDob] = useState("1995-05-12");
  const [birthTime, setBirthTime] = useState("09:15");
  const [birthPlace, setBirthPlace] = useState("Jaipur, India");
  const [language, setLanguage] = useState("hi");
  const [consent, setConsent] = useState(true);

  const [checkoutRes, setCheckoutRes] = useState<{
    order: OrderItem;
    payment: Record<string, any>;
    ebook: Record<string, any>;
    preview_url: string;
  } | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);

  useEffect(() => {
    publicStoreApi.packages().then(setPackages).catch(() => {});
  }, []);

  async function handleCheckout(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    setOk(null);
    try {
      const res = await publicStoreApi.checkout({
        full_name: fullName,
        mobile_number: mobile,
        email: email || null,
        date_of_birth: dob,
        birth_time: birthTime ? birthTime.slice(0, 5) : null,
        birth_place: birthPlace,
        language,
        package_code: selectedPkg,
        design_theme: "royal_gold",
        data_processing_consent: consent,
      });
      setCheckoutRes(res);
      setOk(`Order ${res.order.order_number} & Watermarked Preview generated cleanly!`);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Public checkout failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ minHeight: "100vh", padding: "2rem 1.25rem", background: "linear-gradient(135deg, #0b1026, #321b69 65%, #172554)" }}>
      <div style={{ maxWidth: 960, margin: "0 auto", display: "grid", gap: "1.25rem" }}>
        <div className="cosmic-hero" style={{ borderColor: "rgba(212,175,55,0.45)" }}>
          <div style={{ fontSize: "0.78rem", color: "#d4af37", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em" }}>
            ideologyby_osho • Public Customer Storefront (Sandbox)
          </div>
          <h1 style={{ marginTop: "0.25rem" }}>
            <Sparkles size={22} style={{ verticalAlign: "middle", color: "#d4af37" }} /> Personalized Vedic Astrology AI eBook
          </h1>
          <p style={{ margin: 0, color: "#cbd5e1" }}>
            Enter your authentic birth details to preview your Janam Kundali &amp; Month-by-Month eBook before checkout.
          </p>
        </div>

        <ErrorBanner error={err} onClose={() => setErr(null)} />
        <SuccessBanner message={ok} onClose={() => setOk(null)} />

        <div className="grid-3">
          {packages.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => setSelectedPkg(p.code)}
              className={selectedPkg === p.code ? "card-ivory" : "card"}
              style={{ textAlign: "left", cursor: "pointer", borderColor: selectedPkg === p.code ? "#d4af37" : undefined }}
            >
              <div className="between">
                <strong>{p.name}</strong>
                {selectedPkg === p.code && <CheckCircle2 size={16} color="#b8860b" />}
              </div>
              <div style={{ fontSize: "1.45rem", fontWeight: 800, margin: "0.35rem 0" }}>
                ₹{p.price_inr.toLocaleString("en-IN")}
              </div>
              <div className="muted">{p.duration_months} Months • {p.target_pages}</div>
            </button>
          ))}
        </div>

        <form onSubmit={handleCheckout} className="card grid" style={{ gap: "0.9rem" }}>
          <h3>Enter Birth Details &amp; Generate Preview</h3>
          <div className="grid-3">
            <div className="field"><label>Full Name *</label><input required value={fullName} onChange={(e) => setFullName(e.target.value)} /></div>
            <div className="field"><label>Mobile / WhatsApp *</label><input required value={mobile} onChange={(e) => setMobile(e.target.value)} placeholder="+9198..." /></div>
            <div className="field"><label>Email</label><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} /></div>
            <div className="field"><label>Date of Birth *</label><input type="date" required value={dob} onChange={(e) => setDob(e.target.value)} /></div>
            <div className="field"><label>Exact Birth Time</label><input type="time" value={birthTime} onChange={(e) => setBirthTime(e.target.value)} /></div>
            <div className="field"><label>Birth Place *</label><input required value={birthPlace} onChange={(e) => setBirthPlace(e.target.value)} /></div>
            <div className="field">
              <label>Language</label>
              <select value={language} onChange={(e) => setLanguage(e.target.value)}>
                <option value="hi">Hindi (hi)</option>
                <option value="hinglish">Hinglish</option>
                <option value="en">English (en)</option>
              </select>
            </div>
          </div>
          <label className="row" style={{ fontSize: "0.85rem" }}>
            <input type="checkbox" style={{ width: "auto" }} checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            I consent to processing my birth details strictly for calculating traditional Vedic Astrology insights (`ideologyby_osho`).
          </label>
          <div>
            <button type="submit" className="btn btn-gold" disabled={busy}>
              <CreditCard size={15} /> {busy ? "Preparing eBook & Order..." : "Generate Watermarked Preview & Checkout"}
            </button>
          </div>
        </form>

        {checkoutRes && (
          <div className="card-ivory grid" style={{ gap: "0.65rem" }}>
            <div className="between">
              <strong>Order #{checkoutRes.order.order_number} — ₹{checkoutRes.order.net_amount_inr}</strong>
              <StatusBadge value={checkoutRes.order.payment_status} />
            </div>
            <div className="row">
              <a href={checkoutRes.preview_url} target="_blank" rel="noreferrer" className="btn btn-primary">
                <Eye size={15} /> Open Watermarked Preview PDF
              </a>
              <span className="muted">
                Razorpay Order: <code>{checkoutRes.payment.razorpay_order_id}</code> ({checkoutRes.payment.provider})
              </span>
            </div>
            <div className="muted">
              <Download size={13} style={{ verticalAlign: "middle" }} /> Once verified via Razorpay / staff sandbox approval, your unlocked full eBook PDF download link is issued cleanly.
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
