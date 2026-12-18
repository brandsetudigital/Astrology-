import React, { useEffect, useState } from "react";
import {
  BarChart3,
  Copy,
  CreditCard,
  Download,
  Mail,
  MessageCircle,
  Package,
  Receipt,
  RefreshCw,
  RotateCcw,
  Send,
  ShoppingBag,
  UserCog,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  adminApi,
  analyticsApi,
  customersApi,
  deliveryApi,
  ebooksApi,
  invoicesApi,
  ordersApi,
  packagesApi,
  paymentsApi,
  settingsApi,
} from "../api/endpoints";
import { ApiError, downloadAuthorizedUrl } from "../api/client";
import type {
  AnalyticsSummary,
  Customer,
  DeliveryLogItem,
  EbookBookItem,
  InvoiceItem,
  OrderItem,
  PackageItem,
  PaymentRecordItem,
} from "../types/api";
import { ErrorBanner, StatusBadge, SuccessBanner } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { SystemHealthPage } from "./SystemHealthPage";

type ModuleKey =
  | "packages"
  | "orders"
  | "payments"
  | "invoices"
  | "whatsapp"
  | "email"
  | "analytics"
  | "users"
  | "settings";

export function PlatformModulesPage({ moduleKey }: { moduleKey: ModuleKey }) {
  const { user } = useAuth();
  const isAstro = user?.role === "astrologer" || user?.role === "super_admin";
  const [packages, setPackages] = useState<PackageItem[]>([]);
  const [orders, setOrders] = useState<OrderItem[]>([]);
  const [payments, setPayments] = useState<PaymentRecordItem[]>([]);
  const [invoices, setInvoices] = useState<InvoiceItem[]>([]);
  const [logs, setLogs] = useState<DeliveryLogItem[]>([]);
  const [ebooks, setEbooks] = useState<EbookBookItem[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);
  const [staffUsers, setStaffUsers] = useState<
    Array<{
      id: string;
      employee_code: string;
      full_name: string;
      email: string;
      role: string;
      is_active: boolean;
      last_login?: string | null;
    }>
  >([]);
  const [appSettings, setAppSettings] = useState<Record<string, any> | null>(null);

  // Forms & interactive inputs
  const [newPkgCode, setNewPkgCode] = useState("");
  const [newPkgName, setNewPkgName] = useState("");
  const [newPkgMonths, setNewPkgMonths] = useState(3);
  const [newPkgPrice, setNewPkgPrice] = useState(499);
  const [orderCustId, setOrderCustId] = useState("");
  const [orderPkgCode, setOrderPkgCode] = useState("3M");
  const [orderEbookId, setOrderEbookId] = useState("");
  const [sendEbookId, setSendEbookId] = useState("");
  const [sendOrderId, setSendOrderId] = useState("");
  const [sendMsg, setSendMsg] = useState("");
  const [brandingHeader, setBrandingHeader] = useState("ideologyby_osho");

  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);

  async function loadModuleData() {
    setLoading(true);
    setErr(null);
    try {
      if (moduleKey === "packages") {
        setPackages(await packagesApi.list());
      } else if (moduleKey === "orders") {
        const [ord, cRes, pRes, ebRes] = await Promise.all([
          ordersApi.list(),
          customersApi.list("", 1, 50),
          packagesApi.list(),
          ebooksApi.list().catch(() => ({ count: 0, ebooks: [] })),
        ]);
        setOrders(ord);
        setCustomers(cRes.items);
        setPackages(pRes);
        setEbooks(ebRes.ebooks || []);
      } else if (moduleKey === "payments") {
        const [pay, ord] = await Promise.all([paymentsApi.list(), ordersApi.list()]);
        setPayments(pay);
        setOrders(ord);
      } else if (moduleKey === "invoices") {
        setInvoices(await invoicesApi.list());
      } else if (moduleKey === "whatsapp" || moduleKey === "email") {
        const [l, eb, ord] = await Promise.all([
          deliveryApi.logs(),
          ebooksApi.list().catch(() => ({ count: 0, ebooks: [] })),
          ordersApi.list(),
        ]);
        setLogs(l);
        setEbooks(eb.ebooks || []);
        setOrders(ord);
      } else if (moduleKey === "analytics") {
        setAnalytics(await analyticsApi.summary());
      } else if (moduleKey === "users") {
        setStaffUsers(await adminApi.users());
      } else if (moduleKey === "settings") {
        const s = await settingsApi.getAll();
        setAppSettings(s);
        if (s.settings?.branding?.header_text) {
          setBrandingHeader(s.settings.branding.header_text);
        }
      }
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : `Failed to load ${moduleKey} data`);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadModuleData();
  }, [moduleKey]);

  async function handleSavePackage(p: PackageItem, price: number, isActive: boolean) {
    setBusy(p.id);
    setErr(null);
    try {
      await packagesApi.patch(p.id, { price_inr: price, is_active: isActive });
      setOk(`Updated package ${p.code} (₹${price})`);
      await loadModuleData();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to update package");
    } finally {
      setBusy(null);
    }
  }

  async function handleCreatePackage(e: React.FormEvent) {
    e.preventDefault();
    setBusy("create-pkg");
    setErr(null);
    try {
      await packagesApi.create({
        code: newPkgCode.trim().toUpperCase(),
        name: newPkgName.trim(),
        duration_months: newPkgMonths,
        price_inr: newPkgPrice,
        is_active: true,
      });
      setNewPkgCode("");
      setNewPkgName("");
      setOk("Package created cleanly in database.");
      await loadModuleData();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to create package");
    } finally {
      setBusy(null);
    }
  }

  async function handleCreateOrder(e: React.FormEvent) {
    e.preventDefault();
    if (!orderCustId) return;
    setBusy("create-order");
    setErr(null);
    try {
      const ord = await ordersApi.create({
        customer_id: orderCustId,
        package_code: orderPkgCode,
        ebook_id: orderEbookId || null,
      });
      setOk(`Order ${ord.order_number} created (₹${ord.net_amount_inr}).`);
      await loadModuleData();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to create order");
    } finally {
      setBusy(null);
    }
  }

  async function handleSimulatePay(orderId: string) {
    setBusy(`pay-${orderId}`);
    setErr(null);
    try {
      const res = await paymentsApi.sandboxSimulate(orderId);
      setOk(`Sandbox Payment Verified! Order ${res.order.order_number} Paid & Invoice ${res.invoice.invoice_number} created.`);
      await loadModuleData();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Payment simulation failed");
    } finally {
      setBusy(null);
    }
  }

  async function handleRefundOrder(orderId: string) {
    setBusy(`ref-${orderId}`);
    setErr(null);
    try {
      await paymentsApi.refund(orderId);
      setOk("Order marked refunded cleanly.");
      await loadModuleData();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Refund failed");
    } finally {
      setBusy(null);
    }
  }

  async function handleDownloadInvoice(inv: InvoiceItem) {
    try {
      const { blob, filename } = await downloadAuthorizedUrl(`/invoices/${inv.id}/download`, `${inv.invoice_number}.pdf`);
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
    if (!sendEbookId) return;
    setBusy("send-deliv");
    setErr(null);
    try {
      const log = await deliveryApi.send({
        ebook_id: sendEbookId,
        order_id: sendOrderId || null,
        channel,
        custom_message: sendMsg || null,
      });
      setOk(`${channel.toUpperCase()} Sandbox Delivery sent to ${log.recipient}!`);
      setSendMsg("");
      await loadModuleData();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Delivery failed (ensure linked Order is Paid)");
    } finally {
      setBusy(null);
    }
  }

  async function handleRetryDelivery(logId: string) {
    setBusy(`retry-${logId}`);
    setErr(null);
    try {
      await deliveryApi.retry(logId);
      setOk("Delivery retried cleanly in sandbox mode.");
      await loadModuleData();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Retry failed");
    } finally {
      setBusy(null);
    }
  }

  async function handleSaveSetting(e: React.FormEvent) {
    e.preventDefault();
    setBusy("save-setting");
    setErr(null);
    try {
      await settingsApi.put("branding", { header_text: brandingHeader });
      setOk("Saved runtime application branding setting.");
      await loadModuleData();
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to save settings");
    } finally {
      setBusy(null);
    }
  }

  if (moduleKey === "packages") {
    return (
      <div className="grid" style={{ gap: "1rem" }}>
        <div className="between">
          <div>
            <h1><Package size={21} style={{ verticalAlign: "middle" }} /> Packages &amp; Pricing ({packages.length})</h1>
            <p className="muted" style={{ margin: 0 }}>
              Real PostgreSQL/SQLite packages powering Staff eBook Wizard &amp; Public Storefront (<code>/api/v1/packages</code>).
            </p>
          </div>
          <button type="button" className="btn btn-secondary" onClick={loadModuleData} disabled={loading}>
            <RefreshCw size={15} /> Refresh
          </button>
        </div>

        <ErrorBanner error={err} onClose={() => setErr(null)} />
        <SuccessBanner message={ok} onClose={() => setOk(null)} />

        <div className="grid-3">
          {packages.map((p) => (
            <div key={p.id} className="card grid" style={{ gap: "0.6rem" }}>
              <div className="between">
                <strong>{p.name} ({p.code})</strong>
                <StatusBadge value={p.is_active ? "active" : "inactive"} />
              </div>
              <div style={{ fontSize: "1.4rem", fontWeight: 700 }}>₹{p.price_inr.toLocaleString("en-IN")}</div>
              <div className="muted">{p.duration_months} Months • {p.target_pages}</div>
              <div className="row">
                <button
                  type="button"
                  className="btn btn-sm btn-secondary"
                  disabled={!!busy}
                  onClick={() => void handleSavePackage(p, p.price_inr, !p.is_active)}
                >
                  {p.is_active ? "Disable" : "Activate"}
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-gold"
                  disabled={!!busy}
                  onClick={() => {
                    const next = window.prompt(`New price (INR) for ${p.name}:`, String(p.price_inr));
                    if (next && !Number.isNaN(Number(next))) {
                      void handleSavePackage(p, Number(next), p.is_active);
                    }
                  }}
                >
                  Edit Price
                </button>
              </div>
            </div>
          ))}
        </div>

        <form onSubmit={handleCreatePackage} className="card row" style={{ alignItems: "flex-end", flexWrap: "wrap", gap: "0.75rem" }}>
          <div className="field">
            <label>Code (e.g. 24M)</label>
            <input required value={newPkgCode} onChange={(e) => setNewPkgCode(e.target.value)} />
          </div>
          <div className="field" style={{ flex: 2, minWidth: 180 }}>
            <label>Package Name</label>
            <input required value={newPkgName} onChange={(e) => setNewPkgName(e.target.value)} />
          </div>
          <div className="field">
            <label>Months</label>
            <input type="number" min={1} max={36} value={newPkgMonths} onChange={(e) => setNewPkgMonths(Number(e.target.value))} />
          </div>
          <div className="field">
            <label>Price (INR)</label>
            <input type="number" min={0} value={newPkgPrice} onChange={(e) => setNewPkgPrice(Number(e.target.value))} />
          </div>
          <button type="submit" className="btn btn-primary" disabled={!!busy}>+ Add Package</button>
        </form>
      </div>
    );
  }

  if (moduleKey === "orders") {
    return (
      <div className="grid" style={{ gap: "1rem" }}>
        <div className="between">
          <div>
            <h1><ShoppingBag size={21} style={{ verticalAlign: "middle" }} /> Customer eBook Orders ({orders.length})</h1>
            <p className="muted" style={{ margin: 0 }}>Create orders, run Razorpay Sandbox Verification, and issue Tax Invoices.</p>
          </div>
          <span className="badge badge-warn">SANDBOX TEST MODE</span>
        </div>

        <ErrorBanner error={err} onClose={() => setErr(null)} />
        <SuccessBanner message={ok} onClose={() => setOk(null)} />

        <form onSubmit={handleCreateOrder} className="card row" style={{ alignItems: "flex-end", flexWrap: "wrap", gap: "0.75rem" }}>
          <div className="field" style={{ flex: 2, minWidth: 180 }}>
            <label>Customer</label>
            <select required value={orderCustId} onChange={(e) => setOrderCustId(e.target.value)}>
              <option value="">Select Customer</option>
              {customers.map((c) => <option key={c.id} value={c.id}>{c.full_name} ({c.customer_code})</option>)}
            </select>
          </div>
          <div className="field">
            <label>Package</label>
            <select value={orderPkgCode} onChange={(e) => setOrderPkgCode(e.target.value)}>
              {packages.map((p) => <option key={p.id} value={p.code}>{p.code} (₹{p.price_inr})</option>)}
            </select>
          </div>
          <div className="field" style={{ flex: 1, minWidth: 160 }}>
            <label>Link eBook (Optional)</label>
            <select value={orderEbookId} onChange={(e) => setOrderEbookId(e.target.value)}>
              <option value="">None</option>
              {ebooks.map((b) => <option key={b.id} value={b.id}>{b.ebook_code}</option>)}
            </select>
          </div>
          <button type="submit" className="btn btn-gold" disabled={!!busy}>+ Create Order</button>
        </form>

        <div className="card">
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Order #</th><th>Months</th><th>Net INR</th><th>Payment</th><th>Delivery</th><th>Actions</th></tr>
              </thead>
              <tbody>
                {orders.map((o) => (
                  <tr key={o.id}>
                    <td><strong>{o.order_number}</strong><div className="muted">{o.created_at.slice(0, 10)}</div></td>
                    <td>{o.duration_months}M</td>
                    <td><strong>₹{o.net_amount_inr}</strong></td>
                    <td><StatusBadge value={o.payment_status} /></td>
                    <td><StatusBadge value={o.delivery_status} /></td>
                    <td>
                      <div className="row">
                        {o.payment_status !== "paid" && (
                          <button type="button" className="btn btn-sm btn-primary" disabled={!!busy} onClick={() => void handleSimulatePay(o.id)}>
                            Simulate Pay (Sandbox)
                          </button>
                        )}
                        {isAstro && o.payment_status === "paid" && (
                          <button type="button" className="btn btn-sm btn-secondary" disabled={!!busy} onClick={() => void handleRefundOrder(o.id)}>
                            <RotateCcw size={13} /> Refund
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  if (moduleKey === "payments") {
    return (
      <div className="grid" style={{ gap: "1rem" }}>
        <div className="between">
          <div>
            <h1><CreditCard size={21} style={{ verticalAlign: "middle" }} /> Razorpay Payments ({payments.length})</h1>
            <p className="muted" style={{ margin: 0 }}>HMAC-SHA256 verified test transactions &amp; idempotent webhooks.</p>
          </div>
          <span className="badge badge-warn">RAZORPAY SANDBOX</span>
        </div>

        <ErrorBanner error={err} onClose={() => setErr(null)} />
        <SuccessBanner message={ok} onClose={() => setOk(null)} />

        {orders.filter((o) => o.payment_status !== "paid").length > 0 && (
          <div className="card-ivory grid" style={{ gap: "0.5rem" }}>
            <strong>Unpaid Orders Ready for Sandbox Payment Simulation</strong>
            <div className="row" style={{ flexWrap: "wrap" }}>
              {orders.filter((o) => o.payment_status !== "paid").slice(0, 6).map((o) => (
                <button key={o.id} type="button" className="btn btn-sm btn-gold" disabled={!!busy} onClick={() => void handleSimulatePay(o.id)}>
                  Pay {o.order_number} (₹{o.net_amount_inr})
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="card">
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Razorpay Order ID</th><th>Payment ID</th><th>Amount</th><th>Provider</th><th>Signature</th><th>Status</th></tr>
              </thead>
              <tbody>
                {payments.map((p) => (
                  <tr key={p.id}>
                    <td><code>{p.razorpay_order_id}</code></td>
                    <td><code>{p.razorpay_payment_id || "-"}</code></td>
                    <td>₹{(p.amount_paise / 100).toFixed(2)}</td>
                    <td>{p.provider}</td>
                    <td><StatusBadge value={p.signature_verified ? "verified" : "unverified"} /></td>
                    <td><StatusBadge value={p.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  if (moduleKey === "invoices") {
    return (
      <div className="grid" style={{ gap: "1rem" }}>
        <div className="between">
          <h1><Receipt size={21} style={{ verticalAlign: "middle" }} /> Generated Tax Invoices ({invoices.length})</h1>
          <button type="button" className="btn btn-secondary" onClick={loadModuleData}><RefreshCw size={15} /> Refresh</button>
        </div>
        <ErrorBanner error={err} onClose={() => setErr(null)} />
        <div className="card">
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Invoice #</th><th>Subtotal</th><th>Tax</th><th>Total Paid</th><th>Issued At</th><th>PDF</th></tr>
              </thead>
              <tbody>
                {invoices.map((inv) => (
                  <tr key={inv.id}>
                    <td><strong>{inv.invoice_number}</strong></td>
                    <td>₹{inv.subtotal_inr.toFixed(2)}</td>
                    <td>₹{inv.tax_inr.toFixed(2)}</td>
                    <td><strong>₹{inv.total_inr.toFixed(2)}</strong></td>
                    <td>{inv.issued_at.slice(0, 10)}</td>
                    <td>
                      <button type="button" className="btn btn-sm btn-gold" onClick={() => void handleDownloadInvoice(inv)}>
                        <Download size={13} /> Download PDF
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  if (moduleKey === "whatsapp" || moduleKey === "email") {
    const channel = moduleKey;
    const channelLogs = logs.filter((l) => l.channel === channel);
    return (
      <div className="grid" style={{ gap: "1rem" }}>
        <div className="between">
          <div>
            <h1>
              {channel === "whatsapp" ? <MessageCircle size={21} style={{ verticalAlign: "middle" }} /> : <Mail size={21} style={{ verticalAlign: "middle" }} />}
              {" "}{channel === "whatsapp" ? "WhatsApp" : "Email"} Delivery &amp; Signed Download Links ({channelLogs.length})
            </h1>
            <p className="muted" style={{ margin: 0 }}>Dispatches 7-day expiring signed PDF links (gated on verified paid orders).</p>
          </div>
          <span className="badge badge-warn">SANDBOX DELIVERY</span>
        </div>

        <ErrorBanner error={err} onClose={() => setErr(null)} />
        <SuccessBanner message={ok} onClose={() => setOk(null)} />

        <div className="card grid" style={{ gap: "0.75rem" }}>
          <div className="grid-3">
            <div className="field">
              <label>Select eBook</label>
              <select value={sendEbookId} onChange={(e) => setSendEbookId(e.target.value)}>
                <option value="">Choose eBook</option>
                {ebooks.map((b) => <option key={b.id} value={b.id}>{b.ebook_code} — {b.title}</option>)}
              </select>
            </div>
            <div className="field">
              <label>Paid Order</label>
              <select value={sendOrderId} onChange={(e) => setSendOrderId(e.target.value)}>
                <option value="">Optional (if Paid)</option>
                {orders.filter((o) => o.payment_status === "paid").map((o) => (
                  <option key={o.id} value={o.id}>{o.order_number} (₹{o.net_amount_inr})</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>Custom Message</label>
              <input placeholder="Namaste! Your Vedic eBook is ready..." value={sendMsg} onChange={(e) => setSendMsg(e.target.value)} />
            </div>
          </div>
          <div>
            <button type="button" className="btn btn-gold" disabled={!!busy || !sendEbookId} onClick={() => void handleSendDelivery(channel)}>
              <Send size={14} /> Send via {channel.toUpperCase()} (Sandbox)
            </button>
          </div>
        </div>

        <div className="card">
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Recipient</th><th>Status</th><th>Signed Link</th><th>Retries</th><th>Action</th></tr>
              </thead>
              <tbody>
                {channelLogs.map((l) => (
                  <tr key={l.id}>
                    <td><strong>{l.recipient}</strong><div className="muted">{l.created_at.slice(0, 16)}</div></td>
                    <td><StatusBadge value={l.status} /></td>
                    <td>
                      {l.signed_url && (
                        <button type="button" className="btn btn-sm btn-secondary" onClick={() => void navigator.clipboard?.writeText(l.signed_url || "")}>
                          <Copy size={12} /> Copy URL
                        </button>
                      )}
                    </td>
                    <td>{l.retry_count}</td>
                    <td>
                      <button type="button" className="btn btn-sm btn-primary" disabled={!!busy} onClick={() => void handleRetryDelivery(l.id)}>
                        Retry
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  if (moduleKey === "analytics") {
    return (
      <div className="grid" style={{ gap: "1rem" }}>
        <div className="between">
          <h1><BarChart3 size={21} style={{ verticalAlign: "middle" }} /> Live Revenue &amp; eBook Analytics</h1>
          <button type="button" className="btn btn-secondary" onClick={loadModuleData}><RefreshCw size={15} /> Refresh</button>
        </div>
        <ErrorBanner error={err} onClose={() => setErr(null)} />
        <div className="grid-4">
          <div className="stat-card"><div className="stat-label">Total Customers</div><div className="stat-value">{analytics?.total_customers ?? 0}</div></div>
          <div className="stat-card"><div className="stat-label">Total Revenue</div><div className="stat-value">₹{(analytics?.total_revenue_inr ?? 0).toLocaleString("en-IN")}</div></div>
          <div className="stat-card"><div className="stat-label">Paid / Pending eBooks</div><div className="stat-value">{analytics?.paid_ebooks ?? 0} / {analytics?.pending_payments ?? 0}</div></div>
          <div className="stat-card"><div className="stat-label">Deliveries Sent</div><div className="stat-value">{analytics?.successful_deliveries ?? 0}</div></div>
        </div>

        <div className="card">
          <h3>Package-wise Sales Breakdown</h3>
          {(analytics?.package_sales || []).length === 0 ? (
            <div className="muted" style={{ padding: "1.5rem 0" }}>No paid package orders yet.</div>
          ) : (
            <div style={{ width: "100%", height: 240 }}>
              <ResponsiveContainer>
                <BarChart data={analytics?.package_sales || []}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                  <XAxis dataKey="package_months" tickFormatter={(v) => `${v}M`} />
                  <YAxis />
                  <Tooltip />
                  <Bar dataKey="revenue_inr" fill="#d4af37" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    );
  }

  if (moduleKey === "users") {
    return (
      <div className="grid" style={{ gap: "1rem" }}>
        <div className="between">
          <h1><UserCog size={21} style={{ verticalAlign: "middle" }} /> Staff &amp; Portal Accounts ({staffUsers.length})</h1>
          <button type="button" className="btn btn-secondary" onClick={loadModuleData}><RefreshCw size={15} /> Refresh</button>
        </div>
        <ErrorBanner error={err} onClose={() => setErr(null)} />
        <div className="card">
          <div className="table-wrap">
            <table>
              <thead><tr><th>Code</th><th>Full Name</th><th>Email</th><th>Role</th><th>Status</th></tr></thead>
              <tbody>
                {staffUsers.map((u) => (
                  <tr key={u.id}>
                    <td><code>{u.employee_code}</code></td>
                    <td><strong>{u.full_name}</strong></td>
                    <td>{u.email}</td>
                    <td><StatusBadge value={u.role} /></td>
                    <td><StatusBadge value={u.is_active ? "active" : "inactive"} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  // settings: combine dynamic DB settings + provider health page
  return (
    <div className="grid" style={{ gap: "1.2rem" }}>
      <form onSubmit={handleSaveSetting} className="card grid" style={{ gap: "0.75rem" }}>
        <div className="between">
          <h3>Runtime Mode &amp; Branding Settings</h3>
          <div className="row">
            <span className="badge badge-warn">Razorpay: {appSettings?.modes?.razorpay ?? "sandbox"}</span>
            <span className="badge badge-warn">WhatsApp: {appSettings?.modes?.whatsapp ?? "sandbox"}</span>
            <span className="badge badge-warn">Email: {appSettings?.modes?.email ?? "sandbox"}</span>
          </div>
        </div>
        <ErrorBanner error={err} onClose={() => setErr(null)} />
        <SuccessBanner message={ok} onClose={() => setOk(null)} />
        <div className="row" style={{ alignItems: "flex-end" }}>
          <div className="field" style={{ flex: 1 }}>
            <label>eBook Header &amp; Storefront Brand Name</label>
            <input value={brandingHeader} onChange={(e) => setBrandingHeader(e.target.value)} />
          </div>
          <button type="submit" className="btn btn-gold" disabled={!!busy}>Save Setting</button>
        </div>
      </form>
      <SystemHealthPage />
    </div>
  );
}
