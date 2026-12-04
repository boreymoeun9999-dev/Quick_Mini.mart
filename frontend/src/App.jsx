import { useEffect, useState } from "react";
import {
  BarChart3,
  Boxes,
  CircleDollarSign,
  LocateFixed,
  LayoutDashboard,
  LogOut,
  MapPin,
  PackagePlus,
  ReceiptText,
  Search,
  ShieldCheck,
  ShoppingCart,
  Users,
  WalletCards,
  X,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import "./App.css";

const API = (import.meta.env.VITE_API_URL || "/api").replace(/\/$/, "");

function notifyApiError(message) {
  window.dispatchEvent(new CustomEvent("mini-mart-api-error", { detail: message }));
}

async function api(path, options = {}) {
  const isPublicEndpoint = path === "/health" || path === "/auth/login" || path.startsWith("/shop/");
  const token = isPublicEndpoint ? null : localStorage.getItem("miniMartToken");
  let response;
  try {
    response = await fetch(`${API}${path}`, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...options.headers,
      },
    });
  } catch (error) {
    const message = error instanceof TypeError
      ? "Cannot connect to the Mini Mart API. Make sure the backend is running."
      : error.message;
    notifyApiError(message);
    throw new Error(message);
  }

  const isJson = response.headers.get("content-type")?.includes("application/json");
  if (!response.ok) {
    const data = isJson ? await response.json() : null;
    const message = data?.message || data?.msg || `Request failed (${response.status})`;
    if ([401, 422].includes(response.status) && token) {
      localStorage.removeItem("miniMartToken");
      window.dispatchEvent(new CustomEvent("mini-mart-session-expired"));
    }
    notifyApiError(message);
    throw new Error(message);
  }
  if (!isJson) {
    const message = "The API returned an unexpected response. Check the backend connection.";
    notifyApiError(message);
    throw new Error(message);
  }
  const data = await response.json();
  window.dispatchEvent(new Event("mini-mart-api-success"));
  return data;
}

async function uploadProfilePhoto(file) {
  if (file.size > 5 * 1024 * 1024) {
    throw new Error("Profile photos must be 5 MB or smaller.");
  }
  const formData = new FormData();
  formData.append("image", file);
  const token = localStorage.getItem("miniMartToken");
  let response;
  try {
    response = await fetch(`${API}/uploads/images`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    });
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error("Cannot connect to the Mini Mart API to upload this photo.");
    }
    throw error;
  }
  const data = response.headers.get("content-type")?.includes("application/json")
    ? await response.json()
    : null;
  if (!response.ok) {
    throw new Error(data?.message || `Photo upload failed (${response.status})`);
  }
  if (!data?.photoFilename) {
    throw new Error("The API did not return the saved photo filename.");
  }
  return data.photoFilename;
}

function ProfilePhoto({ filename, name }) {
  const [loadedPhoto, setLoadedPhoto] = useState(null);
  useEffect(() => {
    if (!filename) return undefined;
    const controller = new AbortController();
    let objectUrl;
    const token = localStorage.getItem("miniMartToken");
    fetch(`${API}/uploads/images/${encodeURIComponent(filename)}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      signal: controller.signal,
    })
      .then((response) => {
        if (!response.ok) throw new Error(`Photo request failed (${response.status})`);
        return response.blob();
      })
      .then((blob) => {
        objectUrl = URL.createObjectURL(blob);
        setLoadedPhoto({ filename, url: objectUrl });
      })
      .catch((error) => {
        if (!controller.signal.aborted) {
          console.error("Could not load profile photo.", error);
        }
      });
    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [filename]);

  const initials = name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
  return (
    <span className="profile-photo" aria-label={`${name} photo`}>
      {filename && loadedPhoto?.filename === filename
        ? <img src={loadedPhoto.url} alt={`${name} profile`} />
        : initials || <Users size={20} />}
    </span>
  );
}

function PhotoUploadField({ onChange }) {
  return (
    <label className="photo-upload-field">
      Profile photo (optional)
      <input type="file" accept="image/png,image/jpeg,image/gif,image/webp" onChange={(event) => onChange(event.target.files?.[0] || null)} />
      <small>PNG, JPG, GIF, or WEBP · maximum 5 MB</small>
    </label>
  );
}

function ChangeProfilePhoto({ resource, record, onSaved, onError }) {
  const [saving, setSaving] = useState(false);
  async function changePhoto(event) {
    const input = event.currentTarget;
    const file = event.target.files?.[0];
    if (!file) return;
    setSaving(true);
    onError("");
    try {
      const photoFilename = await uploadProfilePhoto(file);
      await api(`/${resource}/${record.id}`, {
        method: "PATCH",
        body: JSON.stringify({ photoFilename }),
      });
      await onSaved();
    } catch (error) {
      onError(error.message);
    } finally {
      setSaving(false);
      input.value = "";
    }
  }
  return (
    <label className="photo-change-button">
      {saving ? "Uploading…" : "Change photo"}
      <input type="file" accept="image/png,image/jpeg,image/gif,image/webp" disabled={saving} onChange={changePhoto} />
    </label>
  );
}

function DeleteProfileButton({ resource, record, onDeleted, onError }) {
  const archived = !record.isActive;
  async function updateStatus() {
    if (!archived && !window.confirm(`Archive ${record.name}? Past transactions will be kept.`)) return;
    onError("");
    try {
      await api(`/${resource}/${record.id}`, archived
        ? { method: "PATCH", body: JSON.stringify({ isActive: true }) }
        : { method: "DELETE" });
      await onDeleted();
    } catch (error) {
      onError(error.message);
    }
  }
  return <button className={`text-button ${archived ? "" : "danger-text"}`} type="button" onClick={updateStatus}>{archived ? "Restore" : "Delete"}</button>;
}

const navItems = [
  ["Dashboard", LayoutDashboard],
  ["POS", ShoppingCart],
  ["Products", Boxes],
  ["Purchases", PackagePlus],
  ["Inventory", Boxes],
  ["Suppliers", Users],
  ["Customers", Users],
  ["Employees", Users],
  ["Expenses", WalletCards],
  ["Utilities", ReceiptText],
  ["Taxes", CircleDollarSign],
  ["Orders", ShoppingCart],
  ["Reports", BarChart3],
  ["Staff access", ShieldCheck],
];

const roleNavItems = {
  admin: navItems.map(([label]) => label),
  manager: ["Dashboard", "Products", "Purchases", "Inventory", "Suppliers", "Customers", "Expenses", "Utilities", "Taxes", "Orders", "Reports"],
  seller: ["POS", "Products"],
  hr: ["Employees"],
};

const staffRoles = [
  ["admin", "Admin"],
  ["manager", "Manager"],
  ["seller", "Seller"],
  ["hr", "HR"],
];

function Login({ onLogin, onNoticeClear, notice }) {
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    setError("");
    onNoticeClear();
    try {
      const data = await api("/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      localStorage.setItem("miniMartToken", data.access_token);
      onLogin(data);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <main className="login-page">
      <div className="login-card">
        <img className="brand-logo login-logo" src="/quickmart-logo.png" alt="QuickMart — Shop Easy. Live Better." />
        <h1>Management System</h1>
        <p className="muted">Sign in to manage sales and inventory.</p>
        <form onSubmit={submit}>
          <label>Username<input value={username} onChange={(e) => setUsername(e.target.value)} /></label>
          <label>Password<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
          {notice && <p className="form-error">{notice}</p>}
          {error && <p className="form-error">{error}</p>}
          <button className="primary-button" type="submit">Sign in</button>
        </form>
        <small>Use your staff account username and password.</small>
      </div>
    </main>
  );
}

function Sidebar({ active, setActive, onLogout, session }) {
  return (
    <aside className="sidebar">
      <div className="brand"><img className="brand-logo sidebar-brand-logo" src="/quickmart-logo-dark.png" alt="QuickMart" /><small>Management</small></div>
      <div className="sidebar-user"><strong>{session.username}</strong><small>{staffRoles.find(([role]) => role === session.role)?.[1] || "Staff"}</small></div>
      <nav>
        {navItems.filter(([label]) => roleNavItems[session.role]?.includes(label)).map(([label, Icon]) => (
          <button key={label} className={active === label ? "active" : ""} onClick={() => setActive(label)}>
            <Icon size={18} /> {label}
          </button>
        ))}
      </nav>
      <a className="store-link" href="/shop" target="_blank" rel="noreferrer">Open customer website ↗</a>
      <button className="logout" onClick={onLogout}><LogOut size={18} /> Log out</button>
    </aside>
  );
}

function StaffAccounts({ currentUser }) {
  const [accounts, setAccounts] = useState([]);
  const [form, setForm] = useState({ username: "", password: "", role: "seller" });
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function load() {
    setAccounts(await api("/auth/users"));
  }

  useEffect(() => {
    let active = true;
    api("/auth/users")
      .then((rows) => { if (active) setAccounts(rows); })
      .catch((err) => { if (active) setError(err.message); });
    return () => { active = false; };
  }, []);

  async function createAccount(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    try {
      await api("/auth/register", { method: "POST", body: JSON.stringify(form) });
      setForm({ username: "", password: "", role: "seller" });
      setMessage("Staff account created.");
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function updateAccount(account, changes) {
    setError("");
    setMessage("");
    try {
      await api(`/auth/users/${account.id}`, { method: "PATCH", body: JSON.stringify(changes) });
      setMessage(`Updated ${account.username}.`);
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="page">
      <header className="page-header"><div><p className="eyebrow">Admin controls</p><h1>Staff access</h1></div></header>
      {error && <p className="form-error" role="alert">{error}</p>}
      {message && <p className="form-success" role="status">{message}</p>}
      <div className="two-column">
        <form className="panel simple-form" onSubmit={createAccount}>
          <h3>Create staff account</h3>
          <p className="muted">You can add multiple Managers. Accounts with the same role share the same permissions.</p>
          <label>Username<input required autoComplete="off" value={form.username} onChange={(event) => setForm({ ...form, username: event.target.value })} /></label>
          <label>Password<input required type="password" minLength="8" autoComplete="new-password" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} /></label>
          <label>Role<select value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value })}>{staffRoles.map(([role, label]) => <option key={role} value={role}>{label}</option>)}</select></label>
          <button className="primary-button" type="submit">Create account</button>
        </form>
        <article className="panel table-panel staff-accounts-panel">
          <table><thead><tr><th>Username</th><th>Role</th><th>Status</th><th>Access</th></tr></thead>
            <tbody>{accounts.map((account) => {
              const isCurrentUser = account.username === currentUser;
              return <tr key={account.id}>
                <td><strong>{account.username}</strong>{isCurrentUser&&<small className="table-subtext">You</small>}</td>
                <td><select className="staff-role-select" aria-label={`Role for ${account.username}`} value={account.role} disabled={isCurrentUser} onChange={(event) => updateAccount(account, { role: event.target.value })}>{staffRoles.map(([role, label]) => <option key={role} value={role}>{label}</option>)}</select></td>
                <td><span className={account.isActive ? "stock" : "stock low"}>{account.isActive ? "Active" : "Inactive"}</span></td>
                <td><button className={`text-button ${account.isActive ? "danger-text" : ""}`} type="button" disabled={isCurrentUser} onClick={() => updateAccount(account, { isActive: !account.isActive })}>{account.isActive ? "Disable" : "Enable"}</button></td>
              </tr>;
            })}</tbody>
          </table>
          {!accounts.length&&<div className="empty-state"><Users size={28}/><h3>No staff accounts</h3><p>Create an account and choose its role.</p></div>}
        </article>
      </div>
    </div>
  );
}

function Dashboard() {
  const [stats, setStats] = useState(null);
  useEffect(() => {
    api("/dashboard").then(setStats).catch(() => {});
  }, []);
  const chart = [
    { day: "Mon", sales: 420 }, { day: "Tue", sales: 680 },
    { day: "Wed", sales: 510 }, { day: "Thu", sales: 790 },
    { day: "Fri", sales: 650 }, { day: "Sat", sales: 940 }, { day: "Sun", sales: 820 },
  ];
  const cards = [
    [import.meta.env.DEV ? "Today sales (demo included)" : "Today sales", `$${stats?.todaySales?.toFixed(2) ?? "0.00"}`, CircleDollarSign, "green"],
    ["Total revenue", `$${stats?.totalRevenue?.toFixed(2) ?? "0.00"}`, BarChart3, "blue"],
    ["Delivered demos (not revenue)", `$${stats?.demoPayments?.toFixed(2) ?? "0.00"}`, CircleDollarSign, "purple"],
    ["Monthly expenses", `$${stats?.totalExpenses?.toFixed(2) ?? "0.00"}`, WalletCards, "orange"],
    ["Net income this month", `$${stats?.netIncome?.toFixed(2) ?? "0.00"}`, CircleDollarSign, "green"],
    ["Products", stats?.totalProducts ?? 0, Boxes, "purple"],
  ];
  return (
    <div className="page">
      <header className="page-header"><div><p className="eyebrow">Overview</p><h1>Dashboard</h1></div><span className="date-chip">Today</span></header>
      <section className="stat-grid">
        {cards.map(([label, value, Icon, color]) => (
          <article className="stat-card" key={label}><div className={`icon-box ${color}`}><Icon size={20} /></div><div><p>{label}</p><strong>{value}</strong></div></article>
        ))}
      </section>
      <section className="dashboard-grid">
        <article className="panel chart-panel"><div className="panel-title"><div><p>Sales overview</p><h3>Weekly performance</h3></div><span>USD</span></div>
          <ResponsiveContainer width="100%" height={280}><AreaChart data={chart}><defs><linearGradient id="sales" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor="#2563eb" stopOpacity={0.35}/><stop offset="95%" stopColor="#2563eb" stopOpacity={0}/></linearGradient></defs><CartesianGrid strokeDasharray="3 3" vertical={false}/><XAxis dataKey="day"/><YAxis/><Tooltip/><Area type="monotone" dataKey="sales" stroke="#2563eb" fill="url(#sales)" strokeWidth={3}/></AreaChart></ResponsiveContainer>
        </article>
        <article className="panel alerts-panel"><div className="panel-title"><div><p>Inventory</p><h3>Needs attention</h3></div></div>
          <div className="alert-row"><span className="alert-dot red"></span><div><strong>{stats?.lowStock ?? 0} low-stock items</strong><small>Restock below minimum</small></div></div>
          <div className="alert-row"><span className="alert-dot amber"></span><div><strong>{stats?.pendingOrders ?? 0} pending orders</strong><small>Awaiting processing</small></div></div>
          <div className="alert-row"><span className="alert-dot blue"></span><div><strong>{stats?.totalCustomers ?? 0} customers</strong><small>Registered customers</small></div></div>
        </article>
      </section>
    </div>
  );
}

function ProductImage({ src, alt, className = "" }) {
  const [failedSrc, setFailedSrc] = useState("");
  const failed = failedSrc === src;

  return (
    <div className={`product-image ${className}`}>
      {src && !failed
        ? <img src={src} alt={alt} loading="lazy" onError={() => setFailedSrc(src)} />
        : <img className="image-fallback" src="/product-placeholder.png" alt={`${alt} placeholder`} loading="lazy" />}
    </div>
  );
}

function Products({ readOnly = false }) {
  const [products, setProducts] = useState([]);
  const [search, setSearch] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState({ name: "", sku: "", category: "General", costPrice: "", sellingPrice: "", minStock: "10", stock: "", imageUrl: "" });

  async function load() {
    setProducts(await api(`/products?search=${encodeURIComponent(search)}`));
  }
  useEffect(() => {
    let active = true;
    api(`/products?search=${encodeURIComponent(search)}`)
      .then((rows) => { if (active) setProducts(rows); })
      .catch((err) => { if (active) setError(err.message); });
    return () => { active = false; };
  }, [search]);

  async function create(event) {
    event.preventDefault();
    setError("");
    try {
      await api("/products", { method: "POST", body: JSON.stringify(form) });
      setShowForm(false);
      setForm({ name: "", sku: "", category: "General", costPrice: "", sellingPrice: "", minStock: "10", stock: "", imageUrl: "" });
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="page">
      <header className="page-header"><div><p className="eyebrow">Catalog</p><h1>Products</h1></div>{!readOnly&&<button className="primary-button compact" onClick={() => setShowForm(true)}><PackagePlus size={18}/> Add product</button>}</header>
      {error && <p className="form-error">{error}</p>}
      <div className="toolbar"><div className="search-box"><Search size={17}/><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search name or SKU"/></div></div>
      <article className="panel table-panel">
        <table><thead><tr><th>Product</th><th>SKU</th><th>Category</th>{!readOnly&&<th>Cost</th>}<th>Price</th><th>Stock</th></tr></thead>
          <tbody>{products.map((p) => <tr key={p.id}><td><div className="product-table-name"><ProductImage src={p.imageUrl} alt={p.name}/><strong>{p.name}</strong></div></td><td>{p.sku}</td><td>{p.category}</td>{!readOnly&&<td>${p.costPrice.toFixed(2)}</td>}<td><strong>${p.sellingPrice.toFixed(2)}</strong></td><td><span className={!readOnly&&p.stock <= p.minStock ? "stock low" : "stock"}>{p.stock}</span></td></tr>)}</tbody>
        </table>
        {!products.length && <div className="empty-state"><Boxes size={28}/><h3>No products found</h3><p>{readOnly?"Try another search.":"Try another search or add a new product."}</p></div>}
      </article>
      {showForm && <div className="modal-backdrop"><form className="modal" onSubmit={create}><div className="modal-title"><h2>Add product</h2><button type="button" onClick={() => setShowForm(false)}><X size={20}/></button></div>
        {["name","sku","category","costPrice","sellingPrice","minStock","stock"].map((field) => <label key={field}>{field === "costPrice" ? "Cost price" : field === "sellingPrice" ? "Selling price" : field === "minStock" ? "Low-stock alert quantity" : field.charAt(0).toUpperCase()+field.slice(1)}<input required={field !== "category"} min={["costPrice","sellingPrice","minStock","stock"].includes(field) ? "0" : undefined} type={["costPrice","sellingPrice","minStock","stock"].includes(field) ? "number" : "text"} step={["costPrice","sellingPrice","minStock","stock"].includes(field) ? "0.01" : undefined} value={form[field]} onChange={(e) => setForm({...form,[field]:e.target.value})}/></label>)}
        <label>Product image URL<input type="url" placeholder="https://…" value={form.imageUrl} onChange={(e) => setForm({...form,imageUrl:e.target.value})}/></label>
        <button className="primary-button" type="submit">Save product</button>
      </form></div>}
    </div>
  );
}

function Purchases() {
  const [products, setProducts] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [purchases, setPurchases] = useState([]);
  const [supplierId, setSupplierId] = useState("");
  const [productId, setProductId] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [unitCost, setUnitCost] = useState("");
  const [message, setMessage] = useState("");

  async function load() {
    const [productRows, supplierRows, purchaseRows] = await Promise.all([
      api("/products"), api("/suppliers"), api("/purchases"),
    ]);
    setProducts(productRows);
    setSuppliers(supplierRows);
    setPurchases(purchaseRows);
    if (!productId && productRows[0]) {
      setProductId(String(productRows[0].id));
      setUnitCost(String(productRows[0].costPrice));
    }
    if (!supplierId && supplierRows[0]) setSupplierId(String(supplierRows[0].id));
  }
  useEffect(() => {
    let active = true;
    Promise.all([api("/products"), api("/suppliers"), api("/purchases")])
      .then(([productRows, supplierRows, purchaseRows]) => {
        if (!active) return;
        setProducts(productRows);
        setSuppliers(supplierRows);
        setPurchases(purchaseRows);
        if (productRows[0]) {
          setProductId((current) => current || String(productRows[0].id));
          setUnitCost((current) => current || String(productRows[0].costPrice));
        }
        if (supplierRows[0]) {
          setSupplierId((current) => current || String(supplierRows[0].id));
        }
      })
      .catch((err) => { if (active) setMessage(err.message); });
    return () => { active = false; };
  }, []);

  async function receive(event) {
    event.preventDefault();
    setMessage("");
    try {
      const result = await api("/purchases", {
        method: "POST",
        body: JSON.stringify({
          supplierId: Number(supplierId),
          items: [{ productId: Number(productId), quantity, unitCost }],
        }),
      });
      setMessage(`Received ${result.reference}; stock was updated.`);
      await load();
    } catch (err) {
      setMessage(err.message);
    }
  }
  return <div className="page">
    <header className="page-header"><div><p className="eyebrow">Stock intake</p><h1>Purchases & Restocking</h1></div></header>
    <div className="two-column">
      <form className="panel simple-form" onSubmit={receive}>
        <h3>Receive products from supplier</h3>
        <label>Supplier<select required value={supplierId} onChange={(e)=>setSupplierId(e.target.value)}><option value="">Select a supplier</option>{suppliers.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
        <label>Product<select required value={productId} onChange={(e)=>{setProductId(e.target.value);const p=products.find(x=>x.id===Number(e.target.value));setUnitCost(p?String(p.costPrice):"");}}><option value="">Select a product</option>{products.map(p=><option key={p.id} value={p.id}>{p.name} · in stock {p.stock}</option>)}</select></label>
        <label>Received quantity<input type="number" min="0.001" step="0.001" required value={quantity} onChange={e=>setQuantity(e.target.value)}/></label>
        <label>Unit cost (USD)<input type="number" min="0" step="0.0001" required value={unitCost} onChange={e=>setUnitCost(e.target.value)}/></label>
        {message && <p className={message.startsWith("Received")?"form-success":"form-error"}>{message}</p>}
        <button className="primary-button" disabled={!suppliers.length || !products.length}>Receive stock</button>
        {!suppliers.length && <small>Add a supplier in the Suppliers section before recording a purchase.</small>}
      </form>
      <article className="panel table-panel"><table><thead><tr><th>Reference</th><th>Supplier</th><th>Cost</th><th>Status</th></tr></thead><tbody>{purchases.map(p=><tr key={p.id}><td><strong>{p.reference}</strong></td><td>{p.supplier}</td><td>${p.total.toFixed(2)}</td><td><span className="stock">{p.status}</span></td></tr>)}</tbody></table></article>
    </div>
  </div>;
}

function InventoryPage() {
  const [rows, setRows] = useState([]);
  const [movements, setMovements] = useState([]);
  const [message, setMessage] = useState("");
  async function load() {
    const [stock, history] = await Promise.all([api("/inventory"), api("/stock-movements")]);
    setRows(stock);
    setMovements(history);
  }
  useEffect(() => {
    let active = true;
    Promise.all([api("/inventory"), api("/stock-movements")])
      .then(([stock, history]) => {
        if (!active) return;
        setRows(stock);
        setMovements(history);
      })
      .catch((err) => { if (active) setMessage(err.message); });
    return () => { active = false; };
  }, []);
  async function adjust(productId, quantityChange, reason) {
    setMessage("");
    try {
      await api("/inventory/adjustments", {method:"POST",body:JSON.stringify({productId,quantityChange,reason})});
      await load();
    } catch (err) { setMessage(err.message); }
  }
  return <div className="page">
    <header className="page-header"><div><p className="eyebrow">Stock control</p><h1>Inventory</h1></div></header>
    {message && <p className="form-error">{message}</p>}
    <article className="panel table-panel"><table><thead><tr><th>Product</th><th>SKU</th><th>Available</th><th>Minimum</th><th>Status</th><th>Adjustment</th></tr></thead><tbody>{rows.map(row=><tr key={row.productId}><td><strong>{row.name}</strong></td><td>{row.sku}</td><td>{row.quantity}</td><td>{row.minimum}</td><td><span className={`stock ${row.status==="low"||row.status==="out"?"low":""}`}>{row.status.replace("_"," ")}</span></td><td className="adjust-actions"><button title="Remove one unit (damage/loss)" onClick={()=>adjust(row.productId,-1,"Damaged/lost stock")}>−</button><button title="Add one unit" onClick={()=>adjust(row.productId,1,"Manual stock correction")}>+</button></td></tr>)}</tbody></table></article>
    <h2 className="section-heading">Recent stock movements</h2>
    <article className="panel table-panel"><table><thead><tr><th>Time</th><th>Product</th><th>Movement</th><th>Change</th><th>Reason</th></tr></thead><tbody>{movements.map(m=><tr key={m.id}><td>{new Date(m.createdAt).toLocaleString()}</td><td>{m.product}</td><td>{m.type}</td><td>{m.quantityChange > 0?"+":""}{m.quantityChange}</td><td>{m.reason}</td></tr>)}</tbody></table></article>
  </div>;
}

function POS() {
  const [products, setProducts] = useState([]);
  const [cart, setCart] = useState([]);
  const [search, setSearch] = useState("");
  const [payment, setPayment] = useState("cash");
  const [currency, setCurrency] = useState("USD");
  const [message, setMessage] = useState("");
  useEffect(() => { api("/products").then(setProducts).catch(() => {}); }, []);

  function add(product) {
    const currentQuantity = cart.find((item) => item.id === product.id)?.quantity ?? 0;
    if (currentQuantity >= product.stock) {
      setMessage(`Only ${product.stock} ${product.name} in stock.`);
      return;
    }
    setMessage("");
    setCart((current) => {
      const found = current.find((item) => item.id === product.id);
      return found ? current.map((item) => item.id === product.id ? {...item, quantity: item.quantity + 1} : item) : [...current, {...product, quantity: 1}];
    });
  }
  function setQuantity(id, quantity) {
    const product = products.find((item) => item.id === id);
    const requested = Number(quantity);
    if (!Number.isFinite(requested) || requested < 1) return;
    if (requested > product.stock) {
      setMessage(`Only ${product.stock} ${product.name} in stock.`);
      return;
    }
    setMessage("");
    setCart((current) => current.map((item) => item.id === id ? {...item, quantity: requested} : item));
  }
  const total = cart.reduce((sum, item) => sum + item.sellingPrice * item.quantity, 0);

  async function checkout() {
    setMessage("");
    try {
      const sale = await api("/sales", { method: "POST", body: JSON.stringify({ items: cart.map((item) => ({ productId: item.id, quantity: item.quantity })), paymentMethod: payment, currencyCode: currency, exchangeRate: currency === "KHR" ? 4000 : 1 }) });
      setMessage(`Sale completed: ${sale.invoiceNumber}`);
      setCart([]);
      setProducts(await api("/products"));
    } catch (err) { setMessage(err.message); }
  }

  return (
    <div className="page pos-page">
      <header className="page-header"><div><p className="eyebrow">Counter</p><h1>Point of Sale</h1></div></header>
      <div className="pos-layout"><section className="panel pos-products"><div className="search-box"><Search size={17}/><input value={search} onChange={(e)=>setSearch(e.target.value)} placeholder="Search product or barcode"/></div><div className="product-grid">{products.filter(p=>`${p.name} ${p.sku} ${p.barcode||""}`.toLowerCase().includes(search.toLowerCase())).map((p) => <button className="pos-product" key={p.id} onClick={() => add(p)} disabled={p.stock<=0}><ProductImage src={p.imageUrl} alt={p.name} className="pos-product-image"/><strong>{p.name}</strong><small>${p.sellingPrice.toFixed(2)} · {p.stock} in stock</small></button>)}</div>{!products.length && <div className="empty-state"><Boxes size={26}/><h3>No products available</h3></div>}</section>
        <aside className="panel cart"><h2>Current sale</h2><div className="cart-items">{cart.length === 0 ? <p className="empty-cart">No items selected</p> : cart.map((item) => <div className="cart-row" key={item.id}><div><strong>{item.name}</strong><small>${item.sellingPrice.toFixed(2)} each</small></div><input type="number" min="1" value={item.quantity} onChange={(e) => setQuantity(item.id, e.target.value)}/><button onClick={() => setCart(cart.filter((i) => i.id !== item.id))}><X size={16}/></button></div>)}</div>
          <div className="cart-options"><label>Currency<select value={currency} onChange={(e) => setCurrency(e.target.value)}><option>USD</option><option>KHR</option></select></label><label>Payment<select value={payment} onChange={(e) => setPayment(e.target.value)}><option value="cash">Cash</option><option value="khqr">KHQR</option><option value="bank">Bank transfer</option></select></label></div>
          <div className="cart-total"><span>Total</span><strong>{currency === "USD" ? `$${total.toFixed(2)}` : `${Math.round(total * 4000).toLocaleString()} KHR`}</strong></div>
          {message && <p className={message.includes("completed") ? "form-success" : "form-error"}>{message}</p>}<button className="primary-button" disabled={!cart.length} onClick={checkout}><ReceiptText size={18}/> Complete sale</button>
        </aside>
      </div>
    </div>
  );
}

function Expenses() {
  const [expenses, setExpenses] = useState([]);
  const [form, setForm] = useState({ category: "Utilities", description: "", amount: "", paymentStatus: "paid" });
  useEffect(() => { api("/expenses").then(setExpenses).catch(() => {}); }, []);
  async function submit(event) { event.preventDefault(); await api("/expenses", {method:"POST",body:JSON.stringify(form)}); setForm({category:"Utilities",description:"",amount:"",paymentStatus:"paid"}); setExpenses(await api("/expenses")); }
  return <div className="page"><header className="page-header"><div><p className="eyebrow">Finance</p><h1>Expenses</h1></div></header><div className="two-column"><form className="panel simple-form" onSubmit={submit}><h3>Record expense</h3><label>Category<select value={form.category} onChange={(e)=>setForm({...form,category:e.target.value})}><option>Utilities</option><option>Personnel</option><option>Rent</option><option>Transportation</option><option>Maintenance</option><option>Marketing</option><option>Office</option><option>Other</option></select></label><label>Description<input value={form.description} onChange={(e)=>setForm({...form,description:e.target.value})}/></label><label>Amount USD<input type="number" step="0.01" required value={form.amount} onChange={(e)=>setForm({...form,amount:e.target.value})}/></label><button className="primary-button">Save expense</button></form><article className="panel table-panel"><table><thead><tr><th>Category</th><th>Description</th><th>Amount</th><th>Status</th></tr></thead><tbody>{expenses.map((e)=><tr key={e.id}><td>{e.category}</td><td>{e.description}</td><td>${e.amount.toFixed(2)}</td><td><span className="stock">{e.paymentStatus}</span></td></tr>)}</tbody></table></article></div></div>;
}

function Reports() {
  const [report,setReport]=useState(null);
  useEffect(()=>{api("/reports/finance").then(setReport).catch(()=>{});},[]);
  const cards=[["Sales income",report?.salesRevenue],["Purchases / stock cost",report?.purchases],["Cost of goods sold",report?.costOfGoodsSold],["Operating expenses",report?.operatingExpenses],["Gross profit",report?.grossProfit],["Net operating profit",report?.netOperatingProfit]];
  return <div className="page"><header className="page-header"><div><p className="eyebrow">Analytics</p><h1>Income & expenses</h1></div><button className="primary-button compact" onClick={() => window.print()}>Print report</button></header><p className="report-note">All-time totals in the transaction currency as currently recorded. Stock purchases are shown separately from operating expenses.</p><section className="stat-grid report-grid">{cards.map(([label,value])=><article className="stat-card" key={label}><div><p>{label}</p><strong>{value == null ? "—" : `$${value.toFixed(2)}`}</strong></div></article>)}</section><p className="muted">Net operating profit = sales income − cost of goods sold − operating expenses. Online orders are counted as income when payment is confirmed.</p></div>;
}

function displayDate(value) {
  if (!value) return "—";
  const date = new Date(value.length === 10 ? `${value}T00:00:00` : value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleDateString();
}

function Customers() {
  const [customers, setCustomers] = useState([]);
  const [form, setForm] = useState({ name: "", phone: "", address: "" });
  const [photo, setPhoto] = useState(null);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [showArchived, setShowArchived] = useState(false);

  async function load() {
    setCustomers(await api(`/customers${showArchived ? "?includeArchived=true" : ""}`));
  }
  useEffect(() => {
    let active = true;
    api(`/customers${showArchived ? "?includeArchived=true" : ""}`)
      .then((records) => { if (active) setCustomers(records); })
      .catch((err) => { if (active) setError(err.message); });
    return () => { active = false; };
  }, [showArchived]);

  async function submit(event) {
    event.preventDefault();
    const formElement = event.currentTarget;
    setError("");
    try {
      const photoFilename = photo ? await uploadProfilePhoto(photo) : null;
      await api("/customers", {
        method: "POST",
        body: JSON.stringify({ ...form, photoFilename }),
      });
      formElement.reset();
      setForm({ name: "", phone: "", address: "" });
      setPhoto(null);
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  const filtered = customers.filter((customer) =>
    `${customer.name} ${customer.phone || ""} ${customer.address || ""}`
      .toLowerCase().includes(search.toLowerCase()));
  return (
    <div className="page">
      <header className="page-header"><div><p className="eyebrow">CRM</p><h1>Customers</h1></div><button className="text-button profile-archive-toggle" type="button" onClick={() => setShowArchived((value) => !value)}>{showArchived ? "Hide archived" : "Show archived"}</button></header>
      {error && <p className="form-error">{error}</p>}
      <div className="two-column">
        <form className="panel simple-form" onSubmit={submit}>
          <h3>Add customer</h3>
          <label>Name<input required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
          <label>Phone<input required value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} /></label>
          <label>Address<input value={form.address} onChange={(event) => setForm({ ...form, address: event.target.value })} /></label>
          <PhotoUploadField onChange={setPhoto} />
          <button className="primary-button">Save customer</button>
        </form>
        <section>
          <div className="search-box profile-search"><Search size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Find by name, phone, or address" /></div>
          <article className="panel table-panel profile-table customer-profile-table">
            {filtered.length ? <table><thead><tr><th>Customer</th><th>Phone</th><th>Address</th><th>Added</th><th>Photo</th><th>Actions</th></tr></thead>
              <tbody>{filtered.map((customer) => <tr key={customer.id}>
                <td><div className="profile-name"><ProfilePhoto filename={customer.photoFilename} name={customer.name} /><strong>{customer.name}</strong>{!customer.isActive && <span className="profile-archived-badge">Archived</span>}</div></td>
                <td>{customer.phone || "—"}</td><td>{customer.address || "—"}</td><td>{displayDate(customer.createdAt)}</td>
                <td><ChangeProfilePhoto resource="customers" record={customer} onSaved={load} onError={setError} /></td>
                <td><DeleteProfileButton resource="customers" record={customer} onDeleted={load} onError={setError} /></td>
              </tr>)}</tbody>
            </table> : <div className="empty-state"><Users size={28} /><h3>{customers.length ? "No matching customers" : "No customers yet"}</h3><p>{customers.length ? "Try another name, phone, or address." : "Saved customers will appear here."}</p></div>}
          </article>
        </section>
      </div>
    </div>
  );
}

function Suppliers() {
  const [rows, setRows] = useState([]);
  const [form, setForm] = useState({ name: "", phone: "", email: "", address: "" });
  const [photo, setPhoto] = useState(null);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [showArchived, setShowArchived] = useState(false);
  async function load() { setRows(await api(`/suppliers${showArchived ? "?includeArchived=true" : ""}`)); }
  useEffect(() => {
    let active = true;
    api(`/suppliers${showArchived ? "?includeArchived=true" : ""}`)
      .then((records) => { if (active) setRows(records); })
      .catch((err) => { if (active) setError(err.message); });
    return () => { active = false; };
  }, [showArchived]);

  async function submit(event) {
    event.preventDefault();
    const formElement = event.currentTarget;
    setError("");
    try {
      const photoFilename = photo ? await uploadProfilePhoto(photo) : null;
      await api("/suppliers", { method: "POST", body: JSON.stringify({ ...form, photoFilename }) });
      formElement.reset();
      setForm({ name: "", phone: "", email: "", address: "" });
      setPhoto(null);
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  const filtered = rows.filter((supplier) =>
    `${supplier.name} ${supplier.phone || ""} ${supplier.email || ""} ${supplier.address || ""}`
      .toLowerCase().includes(search.toLowerCase()));
  return (
    <div className="page">
      <header className="page-header"><div><p className="eyebrow">Procurement</p><h1>Suppliers</h1></div><button className="text-button profile-archive-toggle" type="button" onClick={() => setShowArchived((value) => !value)}>{showArchived ? "Hide archived" : "Show archived"}</button></header>
      {error && <p className="form-error">{error}</p>}
      <div className="two-column">
        <form className="panel simple-form" onSubmit={submit}>
          <h3>Add supplier</h3>
          <label>Name<input required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
          <label>Phone<input value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} /></label>
          <label>Email<input type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
          <label>Address<input value={form.address} onChange={(event) => setForm({ ...form, address: event.target.value })} /></label>
          <PhotoUploadField onChange={setPhoto} />
          <button className="primary-button">Save supplier</button>
        </form>
        <section>
          <div className="search-box profile-search"><Search size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Find by name, phone, email, or address" /></div>
          <article className="panel table-panel profile-table supplier-profile-table">
            {filtered.length ? <table><thead><tr><th>Supplier</th><th>Phone</th><th>Email</th><th>Address</th><th>Added</th><th>Photo</th><th>Actions</th></tr></thead>
              <tbody>{filtered.map((supplier) => <tr key={supplier.id}>
                <td><div className="profile-name"><ProfilePhoto filename={supplier.photoFilename} name={supplier.name} /><strong>{supplier.name}</strong>{!supplier.isActive && <span className="profile-archived-badge">Archived</span>}</div></td>
                <td>{supplier.phone || "—"}</td><td>{supplier.email || "—"}</td><td>{supplier.address || "—"}</td><td>{displayDate(supplier.createdAt)}</td>
                <td><ChangeProfilePhoto resource="suppliers" record={supplier} onSaved={load} onError={setError} /></td>
                <td><DeleteProfileButton resource="suppliers" record={supplier} onDeleted={load} onError={setError} /></td>
              </tr>)}</tbody>
            </table> : <div className="empty-state"><Users size={28} /><h3>{rows.length ? "No matching suppliers" : "No suppliers yet"}</h3><p>{rows.length ? "Try another search." : "Saved suppliers will appear here."}</p></div>}
          </article>
        </section>
      </div>
    </div>
  );
}

function Employees() {
  const [rows, setRows] = useState([]);
  const [form, setForm] = useState(() => ({
    code: "", name: "", phone: "", position: "", salary: "",
    hireDate: new Date().toISOString().slice(0, 10),
  }));
  const [photo, setPhoto] = useState(null);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [showArchived, setShowArchived] = useState(false);
  async function load() { setRows(await api(`/employees${showArchived ? "?includeArchived=true" : ""}`)); }
  useEffect(() => {
    let active = true;
    api(`/employees${showArchived ? "?includeArchived=true" : ""}`)
      .then((records) => { if (active) setRows(records); })
      .catch((err) => { if (active) setError(err.message); });
    return () => { active = false; };
  }, [showArchived]);

  async function submit(event) {
    event.preventDefault();
    const formElement = event.currentTarget;
    setError("");
    try {
      const photoFilename = photo ? await uploadProfilePhoto(photo) : null;
      await api("/employees", { method: "POST", body: JSON.stringify({ ...form, photoFilename }) });
      formElement.reset();
      setForm({ code: "", name: "", phone: "", position: "", salary: "", hireDate: new Date().toISOString().slice(0, 10) });
      setPhoto(null);
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  const filtered = rows.filter((employee) =>
    `${employee.code} ${employee.name} ${employee.phone || ""} ${employee.position || ""}`
      .toLowerCase().includes(search.toLowerCase()));
  return (
    <div className="page">
      <header className="page-header"><div><p className="eyebrow">Human resources</p><h1>Employees</h1></div><button className="text-button profile-archive-toggle" type="button" onClick={() => setShowArchived((value) => !value)}>{showArchived ? "Hide archived" : "Show archived"}</button></header>
      {error && <p className="form-error">{error}</p>}
      <div className="two-column">
        <form className="panel simple-form" onSubmit={submit}>
          <h3>Add employee</h3>
          <label>Employee code<input required value={form.code} onChange={(event) => setForm({ ...form, code: event.target.value })} /></label>
          <label>Full name<input required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
          <label>Phone<input value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} /></label>
          <label>Position<input value={form.position} onChange={(event) => setForm({ ...form, position: event.target.value })} /></label>
          <label>Hire date<input required type="date" value={form.hireDate} onChange={(event) => setForm({ ...form, hireDate: event.target.value })} /></label>
          <label>Basic salary<input type="number" min="0" step="0.01" value={form.salary} onChange={(event) => setForm({ ...form, salary: event.target.value })} /></label>
          <PhotoUploadField onChange={setPhoto} />
          <button className="primary-button">Save employee</button>
        </form>
        <section>
          <div className="search-box profile-search"><Search size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Find by code, name, phone, or position" /></div>
          <article className="panel table-panel profile-table employee-profile-table">
            {filtered.length ? <table><thead><tr><th>Code</th><th>Employee</th><th>Phone</th><th>Position</th><th>Hire date</th><th>Salary</th><th>Photo</th><th>Actions</th></tr></thead>
              <tbody>{filtered.map((employee) => <tr key={employee.id}>
                <td>{employee.code}</td>
                <td><div className="profile-name"><ProfilePhoto filename={employee.photoFilename} name={employee.name} /><strong>{employee.name}</strong>{!employee.isActive && <span className="profile-archived-badge">Archived</span>}</div></td>
                <td>{employee.phone || "—"}</td><td>{employee.position || "—"}</td><td>{displayDate(employee.hireDate)}</td><td>${employee.salary.toFixed(2)}</td>
                <td><ChangeProfilePhoto resource="employees" record={employee} onSaved={load} onError={setError} /></td>
                <td><DeleteProfileButton resource="employees" record={employee} onDeleted={load} onError={setError} /></td>
              </tr>)}</tbody>
            </table> : <div className="empty-state"><Users size={28} /><h3>{rows.length ? "No matching employees" : "No employees yet"}</h3><p>{rows.length ? "Try another search." : "Saved employees will appear here."}</p></div>}
          </article>
        </section>
      </div>
    </div>
  );
}

function Utilities() {
  const [rows,setRows]=useState([]);
  const [form,setForm]=useState({type:"Electricity",previous:"",current:"",rate:"",month:"2026-12",status:"unpaid"});
  useEffect(()=>{api("/utilities").then(setRows).catch(()=>{});},[]);
  async function submit(event){event.preventDefault();await api("/utilities",{method:"POST",body:JSON.stringify(form)});setRows(await api("/utilities"));setForm({...form,previous:"",current:"",rate:""});}
  return <div className="page"><header className="page-header"><div><p className="eyebrow">Operations</p><h1>Utilities</h1></div></header><div className="two-column"><form className="panel simple-form" onSubmit={submit}><h3>Record utility bill</h3><label>Utility type<select value={form.type} onChange={e=>setForm({...form,type:e.target.value})}><option>Electricity</option><option>Water</option><option>Internet</option></select></label><label>Previous reading<input type="number" step="0.001" value={form.previous} onChange={e=>setForm({...form,previous:e.target.value})}/></label><label>Current reading<input type="number" step="0.001" value={form.current} onChange={e=>setForm({...form,current:e.target.value})}/></label><label>Rate per unit<input type="number" step="0.0001" value={form.rate} onChange={e=>setForm({...form,rate:e.target.value})}/></label><label>Billing month<input value={form.month} onChange={e=>setForm({...form,month:e.target.value})}/></label><button className="primary-button">Save bill</button></form><article className="panel table-panel"><table><thead><tr><th>Type</th><th>Month</th><th>Units</th><th>Amount</th><th>Status</th></tr></thead><tbody>{rows.map(r=><tr key={r.id}><td>{r.type}</td><td>{r.month}</td><td>{r.units}</td><td>${r.amount.toFixed(2)}</td><td><span className="stock">{r.status}</span></td></tr>)}</tbody></table></article></div></div>;
}

function Taxes() {
  const [rows,setRows]=useState([]);
  const [form,setForm]=useState({type:"VAT",period:"2026-12",taxable:"",tax:"",paid:"",status:"outstanding"});
  useEffect(()=>{api("/taxes").then(setRows).catch(()=>{});},[]);
  async function submit(event){event.preventDefault();await api("/taxes",{method:"POST",body:JSON.stringify(form)});setRows(await api("/taxes"));setForm({...form,taxable:"",tax:"",paid:""});}
  return <div className="page"><header className="page-header"><div><p className="eyebrow">Compliance</p><h1>Tax records</h1></div></header><div className="two-column"><form className="panel simple-form" onSubmit={submit}><h3>Add tax record</h3><label>Tax type<select value={form.type} onChange={e=>setForm({...form,type:e.target.value})}><option>VAT</option><option>Patent Tax</option><option>Tax on Income</option><option>Tax on Salary</option><option>Withholding Tax</option></select></label><label>Period<input value={form.period} onChange={e=>setForm({...form,period:e.target.value})}/></label><label>Taxable amount<input type="number" step="0.01" value={form.taxable} onChange={e=>setForm({...form,taxable:e.target.value})}/></label><label>Tax amount<input type="number" step="0.01" required value={form.tax} onChange={e=>setForm({...form,tax:e.target.value})}/></label><label>Paid amount<input type="number" step="0.01" value={form.paid} onChange={e=>setForm({...form,paid:e.target.value})}/></label><button className="primary-button">Save record</button></form><article className="panel table-panel"><table><thead><tr><th>Type</th><th>Period</th><th>Tax</th><th>Paid</th><th>Status</th></tr></thead><tbody>{rows.map(r=><tr key={r.id}><td>{r.type}</td><td>{r.period}</td><td>${r.tax.toFixed(2)}</td><td>${r.paid.toFixed(2)}</td><td><span className="stock">{r.status}</span></td></tr>)}</tbody></table></article></div></div>;
}

function Orders() {
  const [rows,setRows]=useState([]);
  const [message,setMessage]=useState("");
  const [messageType,setMessageType]=useState("error");
  async function load(){setRows(await api("/orders"));}
  useEffect(() => {
    let active = true;
    api("/orders")
      .then((orders) => { if (active) setRows(orders); })
      .catch((err) => { if (active) setMessage(err.message); });
    return () => { active = false; };
  }, []);
  const nextStatus={pending:"confirmed",confirmed:"preparing",preparing:"ready",ready:"out_for_delivery",out_for_delivery:"delivered"};
  async function update(row,status){setMessage("");setMessageType("error");try{await api(`/orders/${row.id}/status`,{method:"PATCH",body:JSON.stringify({status})});await load();}catch(err){setMessage(err.message);}}
  async function confirmPayment(row){setMessage("");try{await api(`/orders/${row.id}/payment`,{method:"PATCH"});setMessageType("success");setMessage(`Payment received for ${row.number}.`);await load();}catch(err){setMessageType("error");setMessage(err.message);}}
  function deliveryMapUrl(order){
    const query=order.latitude!=null&&order.longitude!=null?`${order.latitude},${order.longitude}`:order.address;
    return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`;
  }
  return <div className="page"><header className="page-header"><div><p className="eyebrow">E-commerce · delivery</p><h1>Online orders</h1></div></header>{message&&<p className={messageType==="success"?"form-success":"form-error"}>{message}</p>}<article className="panel table-panel">{rows.length ? <table><thead><tr><th>Order</th><th>Customer / delivery</th><th>Order value</th><th>Payment received</th><th>Delivery status</th><th>Update</th></tr></thead><tbody>{rows.map(r=><tr key={r.id}><td><strong>{r.number}</strong><small className="table-subtext">{(r.items||[]).map(item=>`${item.name} × ${item.quantity}`).join(", ")}</small></td><td>{r.customer}<small className="table-subtext">{r.phone} · {r.address}</small><a className="delivery-map-link" href={deliveryMapUrl(r)} target="_blank" rel="noreferrer"><MapPin size={13}/> Open delivery location</a></td><td>${r.total.toFixed(2)}<small className="table-subtext">{r.paymentMethod==="khqr"?"KHQR":"Cash on delivery"}</small></td><td><strong>${r.paidAmount.toFixed(2)}</strong><small className="table-subtext">{r.paymentStatus==="demo_paid"?"DEMO PAID · excluded from revenue":r.paymentStatus==="paid"?"Paid":"Not received"}</small></td><td><span className="stock">{r.status.replaceAll("_"," ")}</span></td><td>{r.paymentStatus==="unpaid"&&r.paymentMethod==="khqr"&&r.status!=="cancelled"&&<button className="text-button" onClick={()=>confirmPayment(r)}>Confirm payment received</button>}{nextStatus[r.status]&&<button className="text-button" onClick={()=>update(r,nextStatus[r.status])}>Mark {nextStatus[r.status].replaceAll("_"," ")}</button>}{["pending","confirmed","preparing","ready"].includes(r.status)&&<button className="text-button danger-text" onClick={()=>update(r,"cancelled")}>Cancel</button>}</td></tr>)}</tbody></table> : <div className="empty-state"><ShoppingCart size={28}/><h3>No online orders yet</h3><p>New customer orders will appear here. Payments are added to sales when confirmed; cash on delivery is recorded when marked delivered. Demo payments are labeled and excluded from sales reports.</p></div>}</article></div>;
}

function CustomerWebsite() {
  const [products,setProducts]=useState([]);
  const [cart,setCart]=useState([]);
  const [search,setSearch]=useState("");
  const [category,setCategory]=useState("All");
  const [form,setForm]=useState({customerName:"",phone:"",address:"",deliveryNote:"",paymentMethod:"cash_on_delivery"});
  const [orderResult,setOrderResult]=useState(null);
  const [error,setError]=useState("");
  const [khqrImageError,setKhqrImageError]=useState(false);
  const [deliveryLocation,setDeliveryLocation]=useState(null);
  const [locationMessage,setLocationMessage]=useState("");
  const [locating,setLocating]=useState(false);
  const [mapQuery,setMapQuery]=useState("Phnom Penh, Cambodia");
  const [track,setTrack]=useState({number:"",phone:""});
  const [tracking,setTracking]=useState(null);
  const [trackingError,setTrackingError]=useState("");
  useEffect(()=>{api("/shop/products").then(setProducts).catch(err=>setError(err.message));},[]);
  const total=cart.reduce((sum,item)=>sum+item.sellingPrice*item.quantity,0);
  const cartCount=cart.reduce((sum,item)=>sum+item.quantity,0);
  const categories=[...new Set(products.map(product=>product.category).filter(Boolean))].sort();
  const categoryIcons={"Beverages":"🥤","Snacks":"🍿","Dairy":"🥛","Bakery":"🥐","Produce":"🥬","Pantry":"🛒","Household":"🧹","Personal care":"🧴","Frozen":"🧊","Baby care":"🧸"};
  function addToCart(product){
    const currentQuantity=cart.find(item=>item.id===product.id)?.quantity??0;
    if(currentQuantity>=product.stock){setError(`Only ${product.stock} ${product.name} available.`);return;}
    setError("");
    setCart(current=>{const found=current.find(item=>item.id===product.id);if(found)return current.map(item=>item.id===product.id?{...item,quantity:item.quantity+1}:item);return [...current,{...product,quantity:1}];});
    setOrderResult(null);
  }
  async function checkout(event){
    event.preventDefault();setError("");setOrderResult(null);
    try {
      const result=await api("/shop/orders",{method:"POST",body:JSON.stringify({...form,demoPayment:import.meta.env.DEV&&form.paymentMethod==="khqr",latitude:deliveryLocation?.latitude??null,longitude:deliveryLocation?.longitude??null,items:cart.map(item=>({productId:item.id,quantity:item.quantity}))})});
      setOrderResult({...result,paymentMethod:form.paymentMethod});setCart([]);setProducts(await api("/shop/products"));
    } catch(err){setError(err.message);}
  }
  function useCurrentLocation(){
    setLocationMessage("");
    if(!navigator.geolocation){setLocationMessage("Location sharing is not available in this browser. Enter the delivery address instead.");return;}
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      ({coords})=>{
        const selected={latitude:Number(coords.latitude.toFixed(7)),longitude:Number(coords.longitude.toFixed(7))};
        setDeliveryLocation(selected);
        setMapQuery(`${selected.latitude},${selected.longitude}`);
        setLocationMessage("Your current location is pinned for the delivery driver.");
        setLocating(false);
      },
      (geoError)=>{
        setLocationMessage(geoError.code===geoError.PERMISSION_DENIED?"Location permission was denied. You can still enter the delivery address manually.":"Could not get your location. Check your device location settings or enter the address manually.");
        setLocating(false);
      },
      {enableHighAccuracy:true,timeout:12000,maximumAge:60000},
    );
  }
  function findDeliveryAddress(){
    const address=form.address.trim();
    if(!address){setLocationMessage("Enter a delivery address first.");return;}
    setDeliveryLocation(null);
    setMapQuery(address);
    setLocationMessage("Map preview updated. Add a clear address or landmark for the driver.");
  }
  async function checkOrder(event){
    event.preventDefault();setTracking(null);setTrackingError("");
    try{setTracking(await api(`/shop/orders/${encodeURIComponent(track.number)}?phone=${encodeURIComponent(track.phone)}`));}
    catch(err){setTrackingError(err.message);}
  }
  return <main className="storefront">
    <div className="store-announcement">Fresh favorites, everyday essentials, right around the corner <span>·</span> Phnom Penh delivery</div>
    <header className="store-header">
      <a className="store-brand" href="/shop"><img className="store-logo" src="/quickmart-logo.png" alt="QuickMart — Shop Easy. Live Better." /></a>
      <nav className="store-nav"><a href="#shop-products">Shop all</a><a href="#store-categories">Categories</a><a href="#track-order">Track order</a></nav>
      <div className="store-header-actions"><a className="store-staff-link" href="/admin" title="Sign in to the management system"><LayoutDashboard size={15}/><span>Staff / CEO login</span></a><a className="store-cart-link" href="#store-cart"><ShoppingCart size={17}/><span className="store-cart-label">Your basket</span><span className="store-cart-count" key={cartCount}>{cartCount}</span></a></div>
    </header>
    <section className="store-hero"><div className="store-hero-inner"><div className="store-hero-copy"><span className="store-hero-kicker">YOUR NEIGHBORHOOD MINI MART</span><h1>Little things.<br/><em>Better days.</em></h1><p>Grab your everyday favorites and let us bring the good stuff to your door.</p><div className="store-hero-actions"><a className="primary-button" href="#shop-products">Shop the shelves <span>→</span></a><span className="store-delivery-note">Quick, friendly local delivery</span></div></div><div className="store-hero-photo"><img src="/quickmart-hero-promo.png" alt="QuickMart promotional banner with its logo, shop features, and Shop Now button"/></div></div></section>
    <div className="store-benefits"><span>✓ Everyday essentials</span><span>✓ Simple local delivery</span><span>✓ Friendly neighborhood service</span></div>
    {orderResult&&<section className="order-confirmation" role="status"><strong>Order placed successfully!</strong><span>Order number: <b>{orderResult.orderNumber}</b> · Total ${orderResult.total.toFixed(2)} · Status: {orderResult.status}</span><small>{orderResult.paymentStatus==="demo_paid"?"DEMO payment recorded. No real money was charged; this is excluded from sales reports.":orderResult.paymentStatus==="paid"?"Payment confirmed.":orderResult.paymentMethod==="khqr"?"Payment is awaiting store verification.":"Pay cash when your order is delivered."} Keep your order number and phone number to track delivery.</small></section>}
    {error&&<p className="form-error store-message">{error}</p>}
    <section id="store-categories" className="store-category-section"><div className="store-section-heading"><div><p className="eyebrow">A little bit of everything</p><h2>Shop by aisle</h2></div><a href="#shop-products">See all products →</a></div><div className="store-category-list">{categories.map(name=><button key={name} aria-pressed={category===name} className={`store-category-tile ${category===name?"selected":""}`} onClick={()=>{setCategory(name);document.getElementById("shop-products")?.scrollIntoView({behavior:"smooth"});}}><span>{categoryIcons[name]||"🛍️"}</span><strong>{name}</strong><small>{products.filter(product=>product.category===name).length} favorites</small></button>)}</div></section>
    <section id="shop-products" className="store-layout"><div><div className="store-section-heading"><div><p className="eyebrow">Your local favorites</p><h2>{category==="All"?"Good things for every day":category}</h2></div><span>{products.length} products</span></div>
      <div className="store-catalog-tools"><div className="search-box"><Search size={17}/><input aria-label="Search products" value={search} onChange={e=>setSearch(e.target.value)} placeholder="Find something good…"/></div><div className="category-filters">{["All",...categories].map(name=><button key={name} aria-pressed={category===name} className={category===name?"selected":""} onClick={()=>setCategory(name)}>{name}</button>)}</div></div>
      <div className="store-product-grid">{products.filter(product=>(category==="All"||product.category===category)&&`${product.name} ${product.category}`.toLowerCase().includes(search.toLowerCase())).map((product,index)=><article className="store-product" key={product.id} style={{"--card-delay":`${Math.min(index,8)*45}ms`}}><ProductImage src={product.imageUrl} alt={product.name} className="store-product-art"/><small>{product.category||"Everyday goods"}</small><h3>{product.name}</h3><div className="store-product-buy"><p>${product.sellingPrice.toFixed(2)}</p><button aria-label={`Add ${product.name} to basket`} disabled={cart.find(item=>item.id===product.id)?.quantity>=product.stock} onClick={()=>addToCart(product)}>+</button></div></article>)}</div>
      {!products.length&&<div className="empty-state"><Boxes size={28}/><h3>Products are loading</h3><p>Please refresh in a moment.</p></div>}
      {products.length>0&&products.filter(product=>(category==="All"||product.category===category)&&`${product.name} ${product.category}`.toLowerCase().includes(search.toLowerCase())).length===0&&<div className="empty-state"><Search size={26}/><h3>No matching products</h3><p>Try a different search or aisle.</p></div>}
    </div>
      <aside id="store-cart" className="panel store-cart">
        <div className="store-cart-heading">
          <div><p className="eyebrow">Ready when you are</p><h2>Your basket</h2></div>
          <span className="store-cart-count" key={cartCount}>{cartCount}</span>
        </div>
        {!cart.length
          ? <div className="store-cart-empty"><span>{orderResult?"✓":"🛍️"}</span><p>{orderResult?orderResult.paymentStatus==="demo_paid"?`Demo order ${orderResult.orderNumber} paid successfully — no money was charged.`:orderResult.paymentMethod==="khqr"?`Order ${orderResult.orderNumber} placed. Pay $${orderResult.total.toFixed(2)} using the KHQR below.`:`Order ${orderResult.orderNumber} placed. Pay when your order is delivered.`:"Your basket is waiting for something good."}</p></div>
          : <div className="store-cart-items">{cart.map(item=><div key={item.id} className="store-cart-row"><div><strong>{item.name}</strong><small>${item.sellingPrice.toFixed(2)} each</small></div><div><button aria-label={`Remove one ${item.name}`} onClick={()=>setCart(current=>current.map(p=>p.id===item.id?{...p,quantity:p.quantity-1}:p).filter(p=>p.quantity>0))}>−</button><span>{item.quantity}</span><button aria-label={`Add one ${item.name}`} disabled={item.quantity>=item.stock} onClick={()=>addToCart(item)}>+</button></div></div>)}</div>}
        <div className="cart-total"><span>{orderResult?"Order total":"Basket total"}</span><strong>${(orderResult?.total??total).toFixed(2)}</strong></div>
        <form className="checkout-form" onSubmit={checkout}>
          <label>Your name<input required value={form.customerName} onChange={e=>setForm({...form,customerName:e.target.value})}/></label>
          <label>Phone<input required value={form.phone} onChange={e=>setForm({...form,phone:e.target.value})}/></label>
          <label>Delivery address<textarea required rows="2" placeholder="Street, neighborhood, building or landmark" value={form.address} onChange={e=>{setForm({...form,address:e.target.value});if(deliveryLocation){setDeliveryLocation(null);setLocationMessage("Address changed. Preview it on the map or pin your current location.");}}} onBlur={findDeliveryAddress}/></label>
          <div className="delivery-location">
            <div className="delivery-location-heading"><strong><MapPin size={15}/> Delivery location</strong><small>Help your driver find the right place</small></div>
            <div className="location-actions">
              <button type="button" className="location-button" onClick={useCurrentLocation} disabled={locating}><LocateFixed size={15}/>{locating?"Finding you…":"Use my location"}</button>
              <button type="button" className="location-link-button" onClick={findDeliveryAddress}>Find address on map</button>
            </div>
            {locationMessage&&<p className={deliveryLocation?"location-success":"location-message"}>{locationMessage}</p>}
            {deliveryLocation&&<small className="location-coordinates">{deliveryLocation.latitude}, {deliveryLocation.longitude}</small>}
            <iframe className="delivery-map" title="Google Maps delivery location preview" src={`https://maps.google.com/maps?q=${encodeURIComponent(mapQuery)}&z=15&output=embed`} loading="lazy" referrerPolicy="no-referrer-when-downgrade"/>
          </div>
          <label>Payment method<select disabled={Boolean(orderResult)} value={form.paymentMethod} onChange={e=>setForm({...form,paymentMethod:e.target.value})}><option value="cash_on_delivery">Cash on delivery</option><option value="khqr">KHQR</option></select></label>
          {form.paymentMethod==="khqr"&&<div className="khqr-payment">
            <strong>Scan to pay the exact order total</strong>
            <span className="khqr-amount">${(orderResult?.total??total).toFixed(2)} USD</span>
            {!khqrImageError&&<img src="/khqr.png" alt="Store KHQR payment code" onError={()=>setKhqrImageError(true)}/>}
            <p>{khqrImageError?"KHQR image is missing. Add the merchant image at frontend/public/khqr.png.":import.meta.env.DEV?"DEMO MODE: Place the order to simulate payment. No money moves and demo payments are excluded from sales reports. Do not scan this real QR for the demo.":"Scan with your banking app and enter the exact amount shown above. This static KHQR does not prefill the amount; staff will confirm payment in the management system."}</p>
            {orderResult?.paymentMethod==="khqr"&&<small>Payment reference: {orderResult.orderNumber}</small>}
          </div>}
          <button className="primary-button" disabled={!cart.length}>{import.meta.env.DEV&&form.paymentMethod==="khqr"?"Place demo order & simulate payment":"Place delivery order"}</button>
        </form>
      </aside>
    </section>
    <section id="track-order" className="track-panel"><div><p className="eyebrow">We're on our way</p><h2>Order placed? Track it here.</h2><p>Use your order number and checkout phone to see the latest update.</p></div><form onSubmit={checkOrder}><input required aria-label="Order number" placeholder="Order number" value={track.number} onChange={e=>setTrack({...track,number:e.target.value})}/><input required aria-label="Phone number" placeholder="Phone number" value={track.phone} onChange={e=>setTrack({...track,phone:e.target.value})}/><button className="primary-button">Track order</button>{tracking&&<p className="form-success">{tracking.orderNumber}: {tracking.status.replaceAll("_"," ")} · ${tracking.total.toFixed(2)} · Payment {tracking.paymentStatus==="demo_paid"?"demo paid (not real money)":tracking.paymentStatus}</p>}{trackingError&&<p className="form-error">{trackingError}</p>}</form></section>
    <footer className="store-footer"><a className="store-brand" href="/shop"><img className="store-logo" src="/quickmart-logo.png" alt="QuickMart — Shop Easy. Live Better." /></a><span>Neighborhood essentials · Phnom Penh, Cambodia</span><a href="#track-order">Track an order</a></footer>
  </main>;
}

export default function App() {
  if (window.location.pathname === "/admin") return <ManagementApp />;
  return <CustomerWebsite />;
}

function ManagementApp() {
  const [session, setSession] = useState(null);
  const [checkingSession, setCheckingSession] = useState(() => Boolean(localStorage.getItem("miniMartToken")));
  const [active, setActive] = useState("Dashboard");
  const [apiError, setApiError] = useState("");
  const [authNotice, setAuthNotice] = useState("");
  useEffect(() => {
    function handleApiError(event) {
      setApiError(event.detail);
    }
    function handleApiSuccess() {
      setApiError("");
    }
    function handleSessionExpired() {
      setSession(null);
      setApiError("");
      setAuthNotice("Your staff session expired. Please sign in again.");
    }
    window.addEventListener("mini-mart-api-error", handleApiError);
    window.addEventListener("mini-mart-api-success", handleApiSuccess);
    window.addEventListener("mini-mart-session-expired", handleSessionExpired);
    return () => {
      window.removeEventListener("mini-mart-api-error", handleApiError);
      window.removeEventListener("mini-mart-api-success", handleApiSuccess);
      window.removeEventListener("mini-mart-session-expired", handleSessionExpired);
    };
  }, []);
  useEffect(() => {
    let activeRequest = true;
    if (!localStorage.getItem("miniMartToken")) {
      return () => { activeRequest = false; };
    }
    api("/auth/me")
      .then((data) => { if (activeRequest) setSession(data); })
      .catch((err) => { if (activeRequest) setAuthNotice(err.message); })
      .finally(() => { if (activeRequest) setCheckingSession(false); });
    return () => { activeRequest = false; };
  }, []);
  if (checkingSession) return <main className="login-page"><p className="muted">Checking staff session…</p></main>;
  if (!session) return <Login notice={authNotice} onNoticeClear={()=>setAuthNotice("")} onLogin={(data)=>{setAuthNotice("");setSession(data);}}/>;
  const accessibleItems = navItems.filter(([label]) => roleNavItems[session.role]?.includes(label));
  const visiblePage = accessibleItems.some(([label]) => label === active) ? active : accessibleItems[0]?.[0];
  const pages = {
    Dashboard:<Dashboard/>, POS:<POS/>, Products:<Products readOnly={session.role === "seller"}/>, Purchases:<Purchases/>, Inventory:<InventoryPage/>, Suppliers:<Suppliers/>,
    Customers:<Customers/>, Employees:<Employees/>, Expenses:<Expenses/>, Utilities:<Utilities/>,
    Taxes:<Taxes/>, Orders:<Orders/>, Reports:<Reports/>, "Staff access":<StaffAccounts currentUser={session.username}/>,
  };
  return <div className="app-shell"><Sidebar active={visiblePage} setActive={(page)=>{setActive(page);setApiError("");}} onLogout={()=>{localStorage.removeItem("miniMartToken");setSession(null);}} session={session}/><main className="main-content">{apiError&&<div className="api-error-banner" role="alert"><span>{apiError}</span><button aria-label="Dismiss error" onClick={()=>setApiError("")}>×</button></div>}{pages[visiblePage]}</main></div>;
}
