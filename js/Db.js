/**
 * Shrivo client — talks to Flask SQLite API (/api/*)
 * Session stays in localStorage. Currency: AED.
 */
const SV_CURRENCY = "AED";
const SV_CURRENCY_SYMBOL = "AED";

async function svApi(path, opts = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  let data = null;
  try {
    data = await res.json();
  } catch (e) {
    data = null;
  }
  if (!res.ok) {
    const err = (data && data.error) || res.statusText || "Request failed";
    return { ok: false, error: err, ...((data && typeof data === "object") ? data : {}) };
  }
  return data;
}

function svSaveSession(user) {
  const session = {
    email: user.email,
    name: user.name,
    role: user.role,
    at: Date.now(),
  };
  localStorage.setItem("sv_session", JSON.stringify(session));
  return session;
}

function svGetSession() {
  try {
    const raw = localStorage.getItem("sv_session");
    return raw ? JSON.parse(raw) : null;
  } catch (e) {
    return null;
  }
}

function svClearSession() {
  localStorage.removeItem("sv_session");
}

async function svLogin(email, password) {
  email = (email || "").trim().toLowerCase();
  const data = await svApi("/api/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  if (!data || data.ok === false) {
    return { ok: false, error: (data && data.error) || "Invalid credentials." };
  }
  const session = svSaveSession(data.user);
  return { ok: true, user: session };
}

function svLogout() {
  svClearSession();
}

function svRequireRole(...roles) {
  const session = svGetSession();
  if (!session) {
    window.location.replace("/login");
    return null;
  }
  if (roles.length && !roles.includes(session.role)) {
    window.location.replace(svRoleHome(session.role));
    return null;
  }
  return session;
}

function svRoleHome(role) {
  if (role === "console") return "/console";
  if (role === "accountant") return "/accountant";
  return "/billing";
}

async function svListUsers() {
  const data = await svApi("/api/users");
  return Array.isArray(data) ? data : [];
}

async function svCreateUser({ email, name, password, role }) {
  return svApi("/api/users", {
    method: "POST",
    body: JSON.stringify({ email, name, password, role }),
  });
}

async function svUpdateUser(email, patch) {
  return svApi("/api/users/" + encodeURIComponent(email), {
    method: "PATCH",
    body: JSON.stringify(patch || {}),
  });
}

async function svDeleteUser(email) {
  return svApi("/api/users/" + encodeURIComponent(email), { method: "DELETE" });
}

async function svListProducts() {
  const data = await svApi("/api/products");
  return Array.isArray(data) ? data : [];
}

async function svSaveProduct(body) {
  return svApi("/api/products", {
    method: "POST",
    body: JSON.stringify(body || {}),
  });
}

function round2(n) {
  return Math.round((Number(n) || 0) * 100) / 100;
}

function svCalcTotals(items, discount) {
  let subtotal = 0;
  let tax = 0;
  (items || []).forEach((it) => {
    const qty = Number(it.qty) || 0;
    const price = Number(it.price) || 0;
    const lineDisc = Number(it.discount) || 0;
    const line = Math.max(0, price * qty - lineDisc);
    subtotal += line;
    tax += line * ((Number(it.tax_percent) || 0) / 100);
  });
  discount = Number(discount) || 0;
  const total = Math.max(0, subtotal + tax - discount);
  return {
    subtotal: round2(subtotal),
    tax: round2(tax),
    tax_amount: round2(tax),
    discount: round2(discount),
    total: round2(total),
  };
}

function svFormatMoney(n) {
  const v = Number(n);
  if (!isFinite(v)) return "AED 0.00";
  return "AED " + v.toFixed(2);
}

async function svCreateInvoice(body) {
  const data = await svApi("/api/invoices", {
    method: "POST",
    body: JSON.stringify(body || {}),
  });
  if (!data || data.ok === false) {
    return { ok: false, error: (data && data.error) || "Failed" };
  }
  return data;
}

async function svListInvoices(limit) {
  const data = await svApi("/api/invoices?limit=" + (limit || 100));
  return Array.isArray(data) ? data : [];
}

async function svListClients() {
  const data = await svApi("/api/clients");
  return Array.isArray(data) ? data : [];
}

async function svSaveClient(body) {
  return svApi("/api/clients", {
    method: "POST",
    body: JSON.stringify(body || {}),
  });
}

function svDefaultTableLayout() {
  const levels = [
    { id: "lvl-1", name: "Ground Floor" },
    { id: "lvl-2", name: "First Floor" },
  ];
  const areas = [
    { id: "area-main", name: "Main Dining", levelId: "lvl-1" },
    { id: "area-patio", name: "Patio", levelId: "lvl-1" },
    { id: "area-up", name: "Upper Hall", levelId: "lvl-2" },
  ];
  const tables = [];
  for (let i = 1; i <= 12; i++) {
    const col = (i - 1) % 4;
    const row = Math.floor((i - 1) / 4);
    tables.push({
      id: "t-" + i,
      name: "Table " + i,
      levelId: "lvl-1",
      areaId: i <= 8 ? "area-main" : "area-patio",
      x: 40 + col * 160,
      y: 40 + row * 150,
      w: 140,
      h: 128,
      seats: 4,
      active: 1,
    });
  }
  for (let i = 13; i <= 16; i++) {
    const col = (i - 13) % 4;
    tables.push({
      id: "t-" + i,
      name: "Table " + i,
      levelId: "lvl-2",
      areaId: "area-up",
      x: 40 + col * 160,
      y: 40,
      w: 140,
      h: 128,
      seats: 4,
      active: 1,
    });
  }
  return { levels, areas, tables, version: 1 };
}

function svGetTableLayout() {
  try {
    const raw = localStorage.getItem("sv_table_layout");
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && Array.isArray(parsed.tables) && parsed.tables.length) return parsed;
    }
  } catch (e) {}
  // async hydrate from server without blocking
  fetch("/api/table-layout")
    .then((r) => r.json())
    .then((data) => {
      if (data && Array.isArray(data.tables) && data.tables.length) {
        localStorage.setItem("sv_table_layout", JSON.stringify(data));
      }
    })
    .catch(() => {});
  const def = svDefaultTableLayout();
  localStorage.setItem("sv_table_layout", JSON.stringify(def));
  fetch("/api/table-layout", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(def),
  }).catch(() => {});
  return def;
}

function svSaveTableLayout(layout) {
  localStorage.setItem("sv_table_layout", JSON.stringify(layout));
  fetch("/api/table-layout", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(layout),
  }).catch(() => {});
  return layout;
}

function svGetOpenTables() {
  try {
    return JSON.parse(localStorage.getItem("sv_open_tables") || "{}") || {};
  } catch (e) {
    return {};
  }
}

function svSaveOpenTables(map) {
  localStorage.setItem("sv_open_tables", JSON.stringify(map || {}));
  fetch("/api/open-tables", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(map || {}),
  }).catch(() => {});
}

async function svSeedDefaults() {
  // server seeds on startup
  return true;
}

// Compatibility stubs for old IndexedDB helpers used by some pages
async function svGetAll() { return []; }
async function svGet() { return null; }
async function svPut() { return null; }
async function svAdd() { return null; }
async function svDelete() { return null; }

window.SV_CURRENCY = SV_CURRENCY;
window.svFormatMoney = svFormatMoney;
window.svCalcTotals = svCalcTotals;
window.svSeedDefaults = svSeedDefaults;
window.svLogin = svLogin;
window.svLogout = svLogout;
window.svGetSession = svGetSession;
window.svRequireRole = svRequireRole;
window.svRoleHome = svRoleHome;
window.svListUsers = svListUsers;
window.svCreateUser = svCreateUser;
window.svUpdateUser = svUpdateUser;
window.svDeleteUser = svDeleteUser;
window.svListProducts = svListProducts;
window.svSaveProduct = svSaveProduct;
window.svCreateInvoice = svCreateInvoice;
window.svListInvoices = svListInvoices;
window.svGetAll = svGetAll;
window.svGet = svGet;
window.svPut = svPut;
window.svAdd = svAdd;
window.svDelete = svDelete;
window.svGetTableLayout = svGetTableLayout;
window.svSaveTableLayout = svSaveTableLayout;
window.svGetOpenTables = svGetOpenTables;
window.svSaveOpenTables = svSaveOpenTables;
window.svDefaultTableLayout = svDefaultTableLayout;
window.svListClients = svListClients;
window.svSaveClient = svSaveClient;
