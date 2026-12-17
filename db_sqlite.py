"""Shrivo SQLite data layer — replaces browser IndexedDB for durable storage."""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, "data", "shrivo.db")


def _now() -> str:
    return datetime.utcnow().isoformat() + "Z"


def _connect() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def get_db():
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
              email TEXT PRIMARY KEY,
              name TEXT,
              password TEXT,
              role TEXT,
              active INTEGER DEFAULT 1,
              created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS products (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              name TEXT,
              price REAL,
              stock REAL,
              unit TEXT,
              tax_percent REAL DEFAULT 5,
              sku TEXT,
              category TEXT,
              kind TEXT DEFAULT 'finished',
              low_stock_limit REAL DEFAULT 10,
              expiry_date TEXT,
              active INTEGER DEFAULT 1,
              created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS clients (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              name TEXT,
              phone TEXT,
              email TEXT,
              notes TEXT,
              created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS invoices (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              invoice_number TEXT,
              table_no TEXT,
              client_name TEXT,
              items_json TEXT,
              subtotal REAL,
              tax_amount REAL,
              discount REAL,
              total REAL,
              payment_method TEXT,
              status TEXT,
              amount_paid REAL,
              notes TEXT,
              created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS settings (
              key TEXT PRIMARY KEY,
              value TEXT
            );
            CREATE TABLE IF NOT EXISTS tax_slabs (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              name TEXT,
              percentage REAL,
              is_default INTEGER DEFAULT 0,
              created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS table_layout (
              id INTEGER PRIMARY KEY CHECK (id = 1),
              data_json TEXT
            );
            CREATE TABLE IF NOT EXISTS open_tables (
              id INTEGER PRIMARY KEY CHECK (id = 1),
              data_json TEXT
            );
            """
        )
        _seed(conn)


def _seed(conn: sqlite3.Connection) -> None:
    cur = conn.execute("SELECT COUNT(*) AS c FROM users")
    if cur.fetchone()["c"] == 0:
        conn.execute(
            "INSERT INTO users (email, name, password, role, active, created_at) VALUES (?,?,?,?,?,?)",
            ("console@shrivo.com", "Console", "Shrivo@1234", "console", 1, _now()),
        )
    cur = conn.execute("SELECT COUNT(*) AS c FROM tax_slabs")
    if cur.fetchone()["c"] == 0:
        conn.execute(
            "INSERT INTO tax_slabs (name, percentage, is_default, created_at) VALUES (?,?,?,?)",
            ("VAT 5%", 5, 1, _now()),
        )
        conn.execute(
            "INSERT INTO tax_slabs (name, percentage, is_default, created_at) VALUES (?,?,?,?)",
            ("Zero", 0, 0, _now()),
        )
    cur = conn.execute("SELECT COUNT(*) AS c FROM products")
    if cur.fetchone()["c"] == 0:
        def in_days(n: int) -> str:
            return (datetime.utcnow() + timedelta(days=n)).strftime("%Y-%m-%d")

        demos = [
            ("Espresso", 12, 100, "pcs", 5, "ESP-001", "Coffee", "finished", 10, None),
            ("Cappuccino", 18, 80, "pcs", 5, "CAP-001", "Coffee", "finished", 10, None),
            ("Croissant", 9, 8, "pcs", 5, "CRO-001", "Bakery", "finished", 10, in_days(5)),
            ("Mineral Water 500ml", 4, 200, "pcs", 5, "WAT-001", "Beverages", "finished", 10, None),
            ("Sandwich Club", 28, 6, "pcs", 5, "SAN-001", "Food", "finished", 10, in_days(2)),
            ("Fresh Milk 1L", 7, 4, "L", 5, "MLK-001", None, "raw", 10, in_days(3)),
            ("Flour 1kg", 5, 12, "kg", 0, "FLR-001", None, "raw", 15, None),
            ("Espresso Beans 250g", 22, 9, "bag", 5, "BEAN-001", None, "raw", 10, None),
        ]
        for d in demos:
            conn.execute(
                """INSERT INTO products
                   (name, price, stock, unit, tax_percent, sku, category, kind, low_stock_limit, expiry_date, active, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,1,?)""",
                (*d, _now()),
            )
    cur = conn.execute("SELECT value FROM settings WHERE key='currency'")
    if not cur.fetchone():
        conn.execute("INSERT INTO settings (key, value) VALUES ('currency', 'AED')")


def row_to_dict(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    if row is None:
        return None
    return dict(row)


def list_users() -> List[Dict[str, Any]]:
    with get_db() as conn:
        rows = conn.execute("SELECT email, name, role, active, created_at FROM users ORDER BY email").fetchall()
        return [dict(r) for r in rows]


def get_user(email: str) -> Optional[Dict[str, Any]]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE email=?", (email.lower(),)).fetchone()
        return row_to_dict(row)


def create_user(email: str, name: str, password: str, role: str) -> Dict[str, Any]:
    email = email.strip().lower()
    with get_db() as conn:
        existing = conn.execute("SELECT email FROM users WHERE email=?", (email,)).fetchone()
        if existing:
            return {"ok": False, "error": "Email already exists"}
        conn.execute(
            "INSERT INTO users (email, name, password, role, active, created_at) VALUES (?,?,?,?,1,?)",
            (email, name, password, role, _now()),
        )
    return {"ok": True, "email": email}


def update_user(email: str, patch: Dict[str, Any]) -> Dict[str, Any]:
    email = email.strip().lower()
    allowed = {"name", "password", "role", "active"}
    fields = {k: v for k, v in patch.items() if k in allowed}
    if not fields:
        return {"ok": False, "error": "Nothing to update"}
    sets = ", ".join(f"{k}=?" for k in fields)
    vals = list(fields.values()) + [email]
    with get_db() as conn:
        conn.execute(f"UPDATE users SET {sets} WHERE email=?", vals)
    return {"ok": True}


def delete_user(email: str) -> Dict[str, Any]:
    with get_db() as conn:
        conn.execute("DELETE FROM users WHERE email=?", (email.lower(),))
    return {"ok": True}


def list_products() -> List[Dict[str, Any]]:
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM products ORDER BY id").fetchall()
        return [dict(r) for r in rows]


def save_product(body: Dict[str, Any]) -> Dict[str, Any]:
    with get_db() as conn:
        pid = body.get("id")
        fields = {
            "name": body.get("name") or "",
            "price": float(body.get("price") or 0),
            "stock": float(body.get("stock") or 0),
            "unit": body.get("unit") or "pcs",
            "tax_percent": float(body.get("tax_percent") if body.get("tax_percent") is not None else 5),
            "sku": body.get("sku") or "",
            "category": body.get("category"),
            "kind": body.get("kind") or "finished",
            "low_stock_limit": float(body.get("low_stock_limit") if body.get("low_stock_limit") is not None else 10),
            "expiry_date": body.get("expiry_date"),
            "active": int(body.get("active") if body.get("active") is not None else 1),
        }
        if pid:
            sets = ", ".join(f"{k}=?" for k in fields)
            conn.execute(f"UPDATE products SET {sets} WHERE id=?", (*fields.values(), pid))
            return {"ok": True, "id": pid}
        cur = conn.execute(
            """INSERT INTO products
               (name, price, stock, unit, tax_percent, sku, category, kind, low_stock_limit, expiry_date, active, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                fields["name"],
                fields["price"],
                fields["stock"],
                fields["unit"],
                fields["tax_percent"],
                fields["sku"],
                fields["category"],
                fields["kind"],
                fields["low_stock_limit"],
                fields["expiry_date"],
                fields["active"],
                _now(),
            ),
        )
        return {"ok": True, "id": cur.lastrowid}


def list_clients() -> List[Dict[str, Any]]:
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM clients ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def save_client(body: Dict[str, Any]) -> Dict[str, Any]:
    with get_db() as conn:
        cid = body.get("id")
        if cid:
            conn.execute(
                "UPDATE clients SET name=?, phone=?, email=?, notes=? WHERE id=?",
                (body.get("name"), body.get("phone"), body.get("email"), body.get("notes"), cid),
            )
            return {"ok": True, "id": cid}
        cur = conn.execute(
            "INSERT INTO clients (name, phone, email, notes, created_at) VALUES (?,?,?,?,?)",
            (body.get("name"), body.get("phone"), body.get("email"), body.get("notes"), _now()),
        )
        return {"ok": True, "id": cur.lastrowid}


def calc_totals(items: List[Dict[str, Any]], discount: float = 0) -> Dict[str, float]:
    subtotal = 0.0
    tax = 0.0
    for it in items:
        qty = float(it.get("qty") or 0)
        price = float(it.get("price") or 0)
        line_disc = float(it.get("discount") or 0)
        line = max(0.0, price * qty - line_disc)
        subtotal += line
        tax += line * (float(it.get("tax_percent") or 0) / 100.0)
    discount = float(discount or 0)
    total = max(0.0, subtotal + tax - discount)
    return {
        "subtotal": round(subtotal, 2),
        "tax": round(tax, 2),
        "tax_amount": round(tax, 2),
        "discount": round(discount, 2),
        "total": round(total, 2),
    }


def create_invoice(body: Dict[str, Any]) -> Dict[str, Any]:
    items = body.get("items") or []
    discount = float(body.get("discount") or 0)
    totals = calc_totals(items, discount)
    inv_no = "INV-" + datetime.utcnow().strftime("%Y%m%d%H%M%S")
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO invoices
               (invoice_number, table_no, client_name, items_json, subtotal, tax_amount, discount, total,
                payment_method, status, amount_paid, notes, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                inv_no,
                str(body.get("table_no") or ""),
                body.get("client_name") or "",
                json.dumps(items),
                totals["subtotal"],
                totals["tax_amount"],
                totals["discount"],
                totals["total"],
                body.get("payment_method") or "cash",
                body.get("status") or "paid",
                float(body.get("amount_paid") if body.get("amount_paid") is not None else totals["total"]),
                body.get("notes") or "",
                _now(),
            ),
        )
        # stock decrement for finished goods
        for it in items:
            pid = it.get("product_id")
            qty = float(it.get("qty") or 0)
            if pid and qty:
                conn.execute("UPDATE products SET stock = MAX(0, stock - ?) WHERE id=?", (qty, pid))
    return {
        "ok": True,
        "id": cur.lastrowid,
        "invoice_number": inv_no,
        "total": totals["total"],
        **totals,
    }


def list_invoices(limit: int = 100) -> List[Dict[str, Any]]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM invoices ORDER BY id DESC LIMIT ?", (int(limit),)
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["items"] = json.loads(d.pop("items_json") or "[]")
            except Exception:
                d["items"] = []
            out.append(d)
        return out


def get_table_layout() -> Dict[str, Any]:
    with get_db() as conn:
        row = conn.execute("SELECT data_json FROM table_layout WHERE id=1").fetchone()
        if row and row["data_json"]:
            try:
                return json.loads(row["data_json"])
            except Exception:
                pass
    return {"levels": [], "areas": [], "tables": [], "version": 1}


def save_table_layout(layout: Dict[str, Any]) -> Dict[str, Any]:
    with get_db() as conn:
        conn.execute(
            "INSERT INTO table_layout (id, data_json) VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET data_json=excluded.data_json",
            (json.dumps(layout),),
        )
    return layout


def get_open_tables() -> Dict[str, Any]:
    with get_db() as conn:
        row = conn.execute("SELECT data_json FROM open_tables WHERE id=1").fetchone()
        if row and row["data_json"]:
            try:
                return json.loads(row["data_json"])
            except Exception:
                pass
    return {}


def save_open_tables(data: Dict[str, Any]) -> Dict[str, Any]:
    with get_db() as conn:
        conn.execute(
            "INSERT INTO open_tables (id, data_json) VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET data_json=excluded.data_json",
            (json.dumps(data or {}),),
        )
    return data or {}
