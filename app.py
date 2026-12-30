import os
import sys
import signal
import atexit
import threading
import subprocess
import re
import math
import json
import hmac
import sqlite3
import hashlib
import secrets
import zipfile
import html
import urllib.request
from datetime import datetime, timedelta
from fastapi import FastAPI, Request, Form, File, UploadFile, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
import uvicorn

try:
    from famgateway import FamGateway, FamGatewayError
except ImportError:
    FamGateway = None
    FamGatewayError = Exception

DB = "hosting.db"
UPLOAD_DIR = "uploads"
MAX_UPLOAD = 25 * 1024 * 1024  # 25MB
MAX_PREVIEW_BYTES = 60 * 1024  # 60KB preview

# ================= DEFAULT ADMIN =================
DEFAULT_ADMIN_EMAIL = "deepchomal8@gmail.com"
DEFAULT_ADMIN_PASSWORD = "123456"

FAM_DEFAULT_KEY = "fam_d3a34f26cdc0b0ac770522592aaa4cc0648491cd"

DEFAULT_SETTINGS = {
    "site_name": "HostX",
    "telegram_username": os.getenv("TELEGRAM_USERNAME", ""),
    "fam_api_key": os.getenv("FAM_API_KEY", FAM_DEFAULT_KEY),
    "base_url": os.getenv("BASE_URL", "http://127.0.0.1:8000").rstrip("/"),
    "admin_email": DEFAULT_ADMIN_EMAIL,
}

DEFAULT_PLANS = {
    "starter": {
        "name": "Starter",
        "price": 49,
        "days": 30,
        "projects": 2,
        "popular": False,
        "features": [
            "30 days validity",
            "2 Projects",
            "Free SSL",
            "Auto Deploy",
            "Live Logs",
            "24×7 Support",
        ],
    },
    "pro": {
        "name": "Pro",
        "price": 99,
        "days": 30,
        "projects": 4,
        "popular": True,
        "features": [
            "30 days validity",
            "4 Projects",
            "Custom Domains",
            "Priority Support",
            "Everything in Starter",
        ],
    },
    "business": {
        "name": "Business",
        "price": 149,
        "days": 30,
        "projects": 12,
        "popular": False,
        "features": [
            "30 days validity",
            "12 Projects",
            "Team Access",
            "Fast Support",
            "Everything in Pro",
        ],
    },
    "unlimited": {
        "name": "Unlimited",
        "price": 199,
        "days": 30,
        "projects": 999999,
        "popular": True,
        "features": [
            "30 days validity",
            "Unlimited Projects",
            "Unlimited Storage",
            "VIP Support",
            "Everything in Business",
        ],
    },
}

FREE_PLAN = {
    "name": "No Plan",
    "price": 0,
    "days": 0,
    "projects": 0,
    "popular": False,
    "features": [],
}

app = FastAPI(title="HostX")

CSS = """
*{box-sizing:border-box}
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,Arial;margin:0;background:#f6f6fb;color:#111827}
header{background:#fff;border-bottom:1px solid #e5e7eb;padding:12px 16px;display:flex;justify-content:space-between;align-items:center;position:sticky;top:0;z-index:10}
.brand{display:flex;align-items:center;gap:10px;font-weight:800;font-size:20px;text-decoration:none;color:#111827}
.logo{width:38px;height:38px;border-radius:10px;background:linear-gradient(135deg,#8b5cf6,#6366f1);display:flex;align-items:center;justify-content:center;color:#fde047;font-size:20px;box-shadow:0 4px 12px rgba(109,40,217,.3)}
.btn{display:inline-block;padding:10px 18px;border-radius:12px;border:0;font-weight:700;font-size:14px;cursor:pointer;text-decoration:none;text-align:center}
.btn-purple{background:linear-gradient(135deg,#7c3aed,#6366f1);color:#fff;box-shadow:0 4px 12px rgba(109,40,217,.25)}
.btn-purple:hover{opacity:.92}
.btn-sm{padding:7px 12px;font-size:12px}
.btn-outline{background:#fff;border:1px solid #d1d5db;color:#374151}
.btn-danger{background:#dc2626;color:#fff}
.btn-block{display:block;width:100%;padding:13px;font-size:15px}
main{max-width:460px;margin:16px auto 40px;padding:0 12px}
main.wide{max-width:1100px}
.plan-card{background:#fff;border:1.5px solid #e5e7eb;border-radius:18px;padding:20px;margin:16px 0;position:relative;box-shadow:0 2px 10px rgba(0,0,0,.03)}
.plan-card.popular{border-color:#8b5cf6;box-shadow:0 6px 20px rgba(124,58,237,.12)}
.popular-badge{position:absolute;top:-13px;right:16px;background:linear-gradient(135deg,#7c3aed,#6366f1);color:#fff;font-size:11px;font-weight:800;padding:5px 12px;border-radius:999px;letter-spacing:.4px;box-shadow:0 4px 10px rgba(109,40,217,.3)}
.plan-title{font-size:19px;font-weight:800;margin:0 0 14px}
.price-box{background:#f8f7fc;border-radius:14px;padding:14px 16px;margin-bottom:16px}
.price{font-size:32px;font-weight:900;color:#7c3aed}
.per{font-size:14px;color:#6b7280;font-weight:500}
.features{list-style:none;padding:0;margin:0 0 20px}
.features li{padding:7px 0;font-size:15px;color:#374151;display:flex;gap:10px;align-items:center}
.features li::before{content:"✓";color:#10b981;font-weight:900;font-size:16px}
.card{background:#fff;border:1px solid #e5e7eb;border-radius:16px;padding:18px;margin:14px 0}
input,select,textarea{padding:11px 12px;border-radius:10px;border:1px solid #d1d5db;background:#fff;color:#111827;width:100%;margin:6px 0 12px;font-size:14px;font-family:inherit}
label{font-size:13px;font-weight:600;color:#374151}
table{width:100%;border-collapse:collapse;font-size:14px}
td,th{border-bottom:1px solid #e5e7eb;padding:10px 6px;text-align:left;vertical-align:top}
.badge{padding:3px 9px;border-radius:999px;background:#ede9fe;color:#6d28d9;font-size:12px;font-weight:700}
.ok{color:#059669;font-weight:700}
.err{color:#dc2626;font-weight:700}
.cta-box{text-align:center;padding:28px 16px;background:#fff;border-radius:18px;margin-top:18px;border:1px solid #e5e7eb}
.cta-box h2{font-size:24px;font-weight:900;margin:0 0 14px;color:#1e1b4b}
nav.sub{display:flex;gap:14px;margin-bottom:10px;flex-wrap:wrap}
nav.sub a{color:#6d28d9;font-weight:700;text-decoration:none;font-size:14px}
.qr-box{text-align:center;padding:16px;background:#f8f7fc;border-radius:14px;margin:14px 0}
.qr-box img{width:230px;height:230px;border-radius:12px;border:1px solid #e5e7eb;background:#fff}
.pay-actions{display:flex;flex-direction:column;gap:10px;margin-top:14px}
.admin-tabs{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0 18px}
.admin-tabs a{padding:8px 14px;border-radius:999px;background:#fff;border:1px solid #d1d5db;color:#374151;font-weight:700;text-decoration:none;font-size:13px}
.admin-tabs a.active{background:#7c3aed;color:#fff;border-color:#7c3aed}
pre.code{background:#0f172a;color:#e2e8f0;padding:12px;border-radius:12px;overflow:auto;max-height:360px;font-size:12px}
.grid2{display:grid;grid-template-columns:1fr;gap:12px}
@media(min-width:800px){.grid2{grid-template-columns:1fr 1fr}}
"""


def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120000).hex()
    return f"{salt}${h}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, h = stored.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120000).hex()
        return secrets.compare_digest(calc, h)
    except Exception:
        return False


def init_db():
    conn = db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS settings(
        key TEXT PRIMARY KEY,
        value TEXT
    );
    CREATE TABLE IF NOT EXISTS plans(
        plan_key TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        price INTEGER NOT NULL,
        days INTEGER NOT NULL,
        projects INTEGER NOT NULL,
        popular INTEGER NOT NULL DEFAULT 0,
        features TEXT NOT NULL,
        active INTEGER NOT NULL DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        plan TEXT NOT NULL DEFAULT 'starter',
        plan_expires_at TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS sessions(
        token TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS bots(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        filename TEXT NOT NULL,
        original_name TEXT,
        status TEXT NOT NULL DEFAULT 'uploaded',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS payments(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        plan TEXT NOT NULL,
        amount INTEGER NOT NULL,
        status TEXT NOT NULL,
        order_id TEXT,
        utr TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS orders(
        order_id TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        plan TEXT NOT NULL,
        amount REAL NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        qr_url TEXT,
        upi_intent TEXT,
        utr TEXT,
        sender_name TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    ucols = [r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
    if "plan_expires_at" not in ucols:
        conn.execute("ALTER TABLE users ADD COLUMN plan_expires_at TEXT")
    bcols = [r["name"] for r in conn.execute("PRAGMA table_info(bots)").fetchall()]
    if "original_name" not in bcols:
        conn.execute("ALTER TABLE bots ADD COLUMN original_name TEXT")

    # Seed default settings
    for k, v in DEFAULT_SETTINGS.items():
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (k,)).fetchone()
        if not row:
            conn.execute("INSERT INTO settings(key, value) VALUES(?, ?)", (k, v))

    # Seed default plans
    count = conn.execute("SELECT COUNT(*) AS c FROM plans").fetchone()["c"]
    if count == 0:
        for key, p in DEFAULT_PLANS.items():
            conn.execute(
                "INSERT INTO plans(plan_key, name, price, days, projects, popular, features, active) VALUES(?, ?, ?, ?, ?, ?, ?, 1)",
                (
                    key, p["name"], p["price"], p["days"], p["projects"],
                    1 if p["popular"] else 0,
                    "\n".join(p["features"])
                )
            )

    # Create the configured admin account if it does not exist.
    admin_row = conn.execute(
        "SELECT id FROM users WHERE email = ?",
        (DEFAULT_ADMIN_EMAIL.lower(),)
    ).fetchone()
    if not admin_row:
        conn.execute(
            "INSERT INTO users(email, password_hash, plan, plan_expires_at) VALUES(?, ?, ?, ?)",
            (
                DEFAULT_ADMIN_EMAIL.lower(),
                hash_password(DEFAULT_ADMIN_PASSWORD),
                "unlimited",
                (datetime.utcnow() + timedelta(days=3650)).isoformat()
            )
        )

    # Update the seeded admin email on databases created with the previous default.
    old_admin = "admin@gmail.com"
    current_admin_setting = conn.execute(
        "SELECT value FROM settings WHERE key = 'admin_email'"
    ).fetchone()
    if current_admin_setting and (current_admin_setting["value"] or "").strip().lower() == old_admin:
        conn.execute(
            "UPDATE settings SET value = ? WHERE key = 'admin_email'",
            (DEFAULT_ADMIN_EMAIL.lower(),)
        )

    conn.commit()
    conn.close()


init_db()


def get_settings():
    conn = db()
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    conn.close()
    s = dict(DEFAULT_SETTINGS)
    for r in rows:
        s[r["key"]] = r["value"] or ""

    # Render environment variables take priority over saved DB values.
    # This lets the owner rotate/configure gateway credentials without
    # editing source code or relying on an old blank database setting.
    env_api_key = os.getenv("FAM_API_KEY", "").strip()
    env_base_url = os.getenv("BASE_URL", "").strip().rstrip("/")
    if env_api_key:
        s["fam_api_key"] = env_api_key
    # DB me blank save ho to bhi default key chale
    if not s.get("fam_api_key"):
        s["fam_api_key"] = FAM_DEFAULT_KEY
    if env_base_url:
        s["base_url"] = env_base_url

    if not s.get("site_name"):
        s["site_name"] = "HostX"
    s["admin_email"] = (s.get("admin_email") or DEFAULT_ADMIN_EMAIL).strip().lower()
    s["base_url"] = (s.get("base_url") or "").rstrip("/")
    return s


def set_setting(key: str, value: str):
    conn = db()
    conn.execute(
        "INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value)
    )
    conn.commit()
    conn.close()


def get_plans(include_inactive=False):
    conn = db()
    if include_inactive:
        rows = conn.execute("SELECT * FROM plans ORDER BY price ASC").fetchall()
    else:
        rows = conn.execute("SELECT * FROM plans WHERE active = 1 ORDER BY price ASC").fetchall()
    conn.close()
    out = {}
    for r in rows:
        feats = [f.strip() for f in (r["features"] or "").splitlines() if f.strip()]
        out[r["plan_key"]] = {
            "name": r["name"],
            "price": int(r["price"]),
            "days": int(r["days"]),
            "projects": int(r["projects"]),
            "popular": bool(r["popular"]),
            "features": feats,
            "active": bool(r["active"]),
        }
    return out


def get_plan(key: str, include_inactive=False):
    return get_plans(include_inactive=include_inactive).get(key)


def get_effective_plan(user):
    if not user:
        return FREE_PLAN, "no"
    plan_key = user["plan"]
    p = get_plan(plan_key, include_inactive=True) if plan_key else None
    if not p:
        return FREE_PLAN, "no"
    expires = user["plan_expires_at"]
    if expires:
        try:
            exp_dt = datetime.fromisoformat(expires)
            if datetime.utcnow() > exp_dt:
                return FREE_PLAN, "expired"
            left = math.ceil((exp_dt - datetime.utcnow()).total_seconds() / 86400)
            return p, f"{left} days left"
        except Exception:
            pass
    return p, "Active"


def current_user(request: Request):
    token = request.cookies.get("session")
    if not token:
        return None
    conn = db()
    row = conn.execute("""
        SELECT u.* FROM sessions s
        JOIN users u ON u.id = s.user_id
        WHERE s.token = ?
    """, (token,)).fetchone()
    conn.close()
    return row


def create_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    conn = db()
    conn.execute("INSERT INTO sessions(token, user_id) VALUES(?, ?)", (token, user_id))
    conn.commit()
    conn.close()
    return token


def is_admin(user):
    if not user:
        return False
    admin_email = get_settings()["admin_email"]
    return bool(admin_email) and user["email"].strip().lower() == admin_email


def public_base_url(request, saved: str) -> str:
    # FamGateway localhost/private webhook URL reject karta hai
    def is_local(url):
        return not url or "127.0.0.1" in url or "localhost" in url or "0.0.0.0" in url

    for url in (saved, os.getenv("RENDER_EXTERNAL_URL", "")):
        url = url.strip().rstrip("/")
        if not is_local(url):
            return url if url.startswith("http") else "https://" + url
    url = str(request.base_url).rstrip("/")
    return url if is_local(url) else url.replace("http://", "https://", 1)


def fam_client():
    settings = get_settings()
    api_key = settings["fam_api_key"]
    if not FamGateway or not api_key:
        return None
    return FamGateway(api_key=api_key)


def fam_server_verify(order_id: str):
    api_key = get_settings()["fam_api_key"]
    if not api_key:
        return None
    url = f"https://famgateway.in/api/verify-order.php?api_key={api_key}&order_id={order_id}"
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def fulfill_order(order_id: str, utr: str = "", sender_name: str = ""):
    conn = db()
    order = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
    if not order:
        conn.close()
        return False
    if order["status"] == "paid":
        conn.close()
        return True
    plan_key = order["plan"]
    p = get_plan(plan_key, include_inactive=True)
    if not p:
        conn.close()
        return False
    expires = (datetime.utcnow() + timedelta(days=p["days"])).isoformat()
    conn.execute(
        "UPDATE orders SET status = ?, utr = ?, sender_name = ? WHERE order_id = ?",
        ("paid", utr, sender_name, order_id)
    )
    conn.execute(
        "UPDATE users SET plan = ?, plan_expires_at = ? WHERE id = ?",
        (plan_key, expires, order["user_id"])
    )
    conn.execute(
        "INSERT INTO payments(user_id, plan, amount, status, order_id, utr) VALUES(?, ?, ?, ?, ?, ?)",
        (order["user_id"], plan_key, int(order["amount"]), "paid_verified", order_id, utr)
    )
    conn.commit()
    conn.close()
    return True


def telegram_button(username: str) -> str:
    username = re.sub(r"[^A-Za-z0-9_]", "", (username or "").split("t.me/")[-1])
    if not username:
        return ""
    return (
        f'<a href="https://t.me/{username}" target="_blank" rel="noopener" aria-label="Telegram par message karo" '
        'style="position:fixed;right:16px;bottom:16px;width:48px;height:48px;border-radius:50%;background:#229ED9;'
        'display:flex;align-items:center;justify-content:center;box-shadow:0 4px 12px rgba(0,0,0,.25);z-index:999">'
        '<svg width="24" height="24" viewBox="0 0 24 24" fill="#fff"><path d="M21.9 4.3 18.6 19.8c-.2 1.1-.9 1.4-1.8.9'
        'l-5-3.7-2.4 2.3c-.3.3-.5.5-1 .5l.4-5.1 9.3-8.4c.4-.4-.1-.6-.6-.2L6 13.3 1.1 11.8c-1.1-.3-1.1-1.1.2-1.6'
        'L20.500 2.800c.9-.3 1.700.2 1.400 1.500z"/></svg></a>'
    )


def page(title: str, body: str, user=None, wide=False, script: str = "") -> HTMLResponse:
    settings = get_settings()
    site_name = settings["site_name"] or "HostX"
    if user:
        admin_link = '<a class="btn btn-sm btn-purple" href="/admin">Admin</a>' if is_admin(user) else ""
        right_nav = f"""
        <div style="display:flex;gap:8px;align-items:center">
            {admin_link}
            <a class="btn btn-sm btn-outline" href="/dashboard">Dashboard</a>
            <a class="btn btn-sm btn-purple" href="/logout">Logout</a>
        </div>
        """
    else:
        right_nav = '<a class="btn btn-sm btn-purple" href="/login">Sign In</a>'

    main_cls = "wide" if wide else ""
    return HTMLResponse(f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} · {html.escape(site_name)}</title>
<style>{CSS}</style>
</head>
<body>
<header>
    <a class="brand" href="/"><span class="logo">⚡</span> {html.escape(site_name)}</a>
    {right_nav}
</header>
<main class="{main_cls}">
{body}
</main>
{telegram_button(settings.get("telegram_username", ""))}
{script}
</body>
</html>""")


def render_plan_cards(logged_in: bool) -> str:
    plans = get_plans()
    if not plans:
        return "<div class='card'>No plans available right now.</div>"
    out = ""
    for key, p in plans.items():
        pop_cls = " popular" if p["popular"] else ""
        badge = '<div class="popular-badge">⭐ POPULAR</div>' if p["popular"] else ""
        feats = "".join(f"<li>{html.escape(f)}</li>" for f in p["features"])
        if logged_in:
            action = f"""
            <form method="post" action="/buy/{key}">
                <button class="btn btn-purple btn-block" type="submit">Buy Now → ₹{p['price']}</button>
            </form>
            """
        else:
            action = f'<a class="btn btn-purple btn-block" href="/login">Buy Now → ₹{p["price"]}</a>'
        out += f"""
        <div class="plan-card{pop_cls}">
            {badge}
            <div class="plan-title">{html.escape(p["name"])}</div>
            <div class="price-box">
                <span class="price">₹{p["price"]}</span>
                <span class="per">/ {p["days"]} days</span>
            </div>
            <ul class="features">{feats}</ul>
            {action}
        </div>
        """
    return out


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    user = current_user(request)
    body = f"""
    {render_plan_cards(bool(user))}
    <div class="cta-box">
        <h2>Ready to Deploy?</h2>
        <p style="color:#6b7280;margin:0 0 16px">Python Telegram Bot & Web App Hosting with FamGateway UPI Auto-Payment.</p>
        <a class="btn btn-purple" href="/register">Get Started</a>
    </div>
    """
    return page("Pricing", body, user)


@app.get("/plans", response_class=HTMLResponse)
def plans_page(request: Request):
    user = current_user(request)
    body = f"<h1 style='font-size:22px'>Choose a Plan</h1>{render_plan_cards(bool(user))}"
    return page("Plans", body, user)


@app.get("/register", response_class=HTMLResponse)
def register_page():
    body = """
    <div class="card">
        <h1 style="margin-top:0">Create Account</h1>
        <form method="post" action="/register">
            <label>Email</label>
            <input name="email" type="email" placeholder="you@example.com" required>
            <label>Password (min 6 chars)</label>
            <input name="password" type="password" minlength="6" required>
            <button class="btn btn-purple btn-block" type="submit">Sign Up</button>
        </form>
        <p style="text-align:center;font-size:14px">Already have account? <a href="/login" style="color:#6d28d9;font-weight:700">Sign In</a></p>
    </div>
    """
    return page("Register", body)


@app.post("/register")
def register(email: str = Form(...), password: str = Form(...)):
    email = email.strip().lower()
    if len(password) < 6:
        return page("Error", "<div class='card err'>Password min 6 characters.</div>")
    conn = db()
    try:
        conn.execute(
            "INSERT INTO users(email, password_hash, plan) VALUES(?, ?, ?)",
            (email, hash_password(password), "none")
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return page("Error", "<div class='card err'>Email already registered.</div>")
    conn.close()
    # Sign the new user in immediately and send them to the dashboard.
    conn = db()
    new_user = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    token = create_session(new_user["id"])
    resp = RedirectResponse("/dashboard", status_code=303)
    resp.set_cookie("session", token, httponly=True, samesite="lax")
    return resp


@app.get("/login", response_class=HTMLResponse)
def login_page():
    body = """
    <div class="card">
        <h1 style="margin-top:0">Sign In</h1>
        <form method="post" action="/login">
            <label>Email</label>
            <input name="email" type="email" required>
            <label>Password</label>
            <input name="password" type="password" required>
            <button class="btn btn-purple btn-block" type="submit">Sign In</button>
        </form>
        <p style="text-align:center;font-size:14px">New here? <a href="/register" style="color:#6d28d9;font-weight:700">Create Account</a></p>
    </div>
    """
    return page("Login", body)


@app.post("/login")
def login(email: str = Form(...), password: str = Form(...)):
    conn = db()
    user = conn.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()
    conn.close()
    if not user or not verify_password(password, user["password_hash"]):
        return page("Error", "<div class='card err'>Invalid email or password.</div>")
    token = create_session(user["id"])
    resp = RedirectResponse("/dashboard", status_code=303)
    resp.set_cookie("session", token, httponly=True, samesite="lax")
    return resp


@app.get("/logout")
def logout(request: Request):
    token = request.cookies.get("session")
    if token:
        conn = db()
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()
        conn.close()
    resp = RedirectResponse("/", status_code=303)
    resp.delete_cookie("session")
    return resp


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)

    plan, validity = get_effective_plan(user)
    conn = db()
    bots = conn.execute("SELECT * FROM bots WHERE user_id = ? ORDER BY id DESC", (user["id"],)).fetchall()
    conn.close()

    limit = plan["projects"]
    rows = ""
    for b in bots:
        rows += f"""
        <tr>
            <td>{b["id"]}</td>
            <td><b>{html.escape(b["name"])}</b><br><span style="font-size:11px;color:#6b7280">{html.escape(b["original_name"] or "")}</span></td>
            <td><span class="badge">{html.escape(b["status"])}</span></td>
            <td>
                <form method="post" action="/bot/{b['id']}/start" style="display:inline">
                    <button class="btn btn-sm btn-purple">Start</button>
                </form>
                <form method="post" action="/bot/{b['id']}/stop" style="display:inline">
                    <button class="btn btn-sm btn-outline">Stop</button>
                </form>
                <a class="btn btn-sm btn-outline" href="/bot/{b['id']}/logs">Logs</a>
            </td>
        </tr>
        """
    if not rows:
        rows = "<tr><td colspan='4' style='color:#6b7280'>No projects uploaded yet.</td></tr>"

    limit_text = "Unlimited" if limit > 100000 else str(limit)
    has_active_plan = limit > 0 and validity != "expired"
    if has_active_plan:
        plan_section = f"""
        <div class="plan-card popular">
            <div class="popular-badge">✓ ACTIVE PLAN</div>
            <div class="plan-title">{html.escape(plan["name"])}</div>
            <p style="color:#6b7280">Status: <span class="badge">Active</span> · {html.escape(validity)}</p>
            <p>Projects used: {len(bots)} / {limit_text}</p>
            <a class="btn btn-purple btn-block" href="/hosting">Open Hosting →</a>
        </div>
        <h2 style="font-size:20px;margin:22px 0 12px">Other Plans</h2>
        <div class="plans-grid">{render_plan_cards(True)}</div>
        """
    else:
        plan_section = f"""
        <div class="card"><h2 style="margin-top:0">No Active Plan</h2>
        <p>Hosting start karne ke liye pehle plan select karein.</p>
        <a class="btn btn-purple" href="/plans">View Plans</a></div>
        <div class="plans-grid">{render_plan_cards(True)}</div>
        """

    body = f"""
    <nav class="sub">
        <a href="/dashboard">Dashboard</a>
        <a href="/plans">Plans</a>
        {('<a href="/admin">Admin Panel</a>' if is_admin(user) else '')}
    </nav>
    <div class="card">
        <b>Email:</b> {html.escape(user["email"])}<br>
        <b>Plan:</b> <span class="badge">{html.escape(plan["name"])}</span> ({html.escape(validity)})<br>
        <b>Projects Used:</b> {len(bots)} / {limit_text}
    </div>
    <h2 style="font-size:20px;margin:22px 0 12px">My Subscription</h2>
    {plan_section}
    """
    return page("Dashboard", body, user, wide=True)


@app.get("/hosting", response_class=HTMLResponse)
def hosting_page(request: Request):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    plan, validity = get_effective_plan(user)
    if plan["projects"] == 0 or validity == "expired":
        return RedirectResponse("/plans", status_code=303)
    conn = db()
    bots = conn.execute("SELECT * FROM bots WHERE user_id = ? ORDER BY id DESC", (user["id"],)).fetchall()
    conn.close()
    rows = ""
    for b in bots:
        rows += f"""<tr><td>{b['id']}</td><td><b>{html.escape(b['name'])}</b><br><span style="font-size:11px;color:#6b7280">{html.escape(b['original_name'] or '')}</span></td><td><span class="badge">{html.escape(b['status'])}</span></td><td><form method="post" action="/bot/{b['id']}/start" style="display:inline"><button class="btn btn-sm btn-purple">Start</button></form> <form method="post" action="/bot/{b['id']}/stop" style="display:inline"><button class="btn btn-sm btn-outline">Stop</button></form> <a class="btn btn-sm btn-outline" href="/bot/{b['id']}/logs">Logs</a></td></tr>"""
    if not rows:
        rows = "<tr><td colspan='4' style='color:#6b7280'>No projects uploaded yet.</td></tr>"
    used = len(bots)
    cap = "Unlimited" if plan["projects"] > 100000 else str(plan["projects"])
    body = f"""
    <nav class="sub"><a href="/dashboard">Dashboard</a><a href="/plans">Plans</a></nav>
    <div class="card"><h2 style="margin-top:0">✓ {html.escape(plan['name'])} — Active</h2><p>Validity: {html.escape(validity)} · Projects: {used} / {cap}</p></div>
    <div class="card"><h2 style="margin-top:0;font-size:18px">Host Your Python Telegram Bot</h2>
    <form method="post" action="/upload" enctype="multipart/form-data">
      <label>Project Name</label><input name="name" placeholder="My Telegram Bot" required>
      <label>ZIP File (main.py inside)</label><input name="file" type="file" accept=".zip" required>
      <button class="btn btn-purple" type="submit">Upload & Deploy</button>
    </form></div>
    <div class="card"><h2 style="margin-top:0;font-size:18px">My Projects</h2><table><tr><th>ID</th><th>Name</th><th>Status</th><th>Action</th></tr>{rows}</table></div>
    """
    return page("Hosting", body, user, wide=True)


@app.post("/upload")
async def upload_bot(request: Request, name: str = Form(...), file: UploadFile = File(...)):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)

    plan, _ = get_effective_plan(user)
    limit = plan["projects"]
    if limit == 0:
        return page("Upgrade", "<div class='card err'>Koi active plan nahi hai. <a href='/plans'>Buy a plan</a></div>", user)

    conn = db()
    count = conn.execute("SELECT COUNT(*) AS c FROM bots WHERE user_id = ?", (user["id"],)).fetchone()["c"]
    conn.close()

    if count >= limit:
        return page("Limit", f"<div class='card err'>Aapke {plan['name']} plan me max {limit} projects allowed hain. <a href='/plans'>Upgrade</a></div>", user)

    filename = file.filename or "bot.zip"
    if not filename.lower().endswith(".zip"):
        return page("Error", "<div class='card err'>Only .zip files allowed.</div>", user)

    data = await file.read()
    if len(data) > MAX_UPLOAD:
        return page("Error", "<div class='card err'>Max upload size 25MB.</div>", user)

    folder = os.path.join(UPLOAD_DIR, str(user["id"]))
    os.makedirs(folder, exist_ok=True)
    safe_orig = os.path.basename(filename)
    path = os.path.join(folder, f"{secrets.token_hex(8)}_{safe_orig}")
    with open(path, "wb") as f:
        f.write(data)

    conn = db()
    conn.execute(
        "INSERT INTO bots(user_id, name, filename, original_name, status) VALUES(?, ?, ?, ?, ?)",
        (user["id"], name.strip(), path, safe_orig, "deployed")
    )
    conn.commit()
    conn.close()
    return RedirectResponse("/dashboard", status_code=303)


# ================= BOT RUNNER =================
PROCS = {}
PROC_LOCK = threading.RLock()


def bot_dir(bot_id: int) -> str:
    return os.path.abspath(os.path.join(UPLOAD_DIR, "run", str(bot_id)))


def set_bot_status(bot_id: int, status: str):
    conn = db()
    conn.execute("UPDATE bots SET status = ? WHERE id = ?", (status, bot_id))
    conn.commit()
    conn.close()


def read_log(bot_id: int) -> str:
    try:
        with open(os.path.join(bot_dir(bot_id), "bot.log"), "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 8000))
            return f.read().decode("utf-8", errors="replace")
    except OSError:
        return "Abhi koi log nahi hai."


def stop_process(bot_id: int):
    with PROC_LOCK:
        job = PROCS.pop(bot_id, None)
    if not job or not job.get("proc") or job["proc"].poll() is not None:
        return
    try:
        if os.name == "posix":
            os.killpg(job["proc"].pid, signal.SIGKILL)
        else:
            job["proc"].kill()
        job["proc"].wait(timeout=10)
    except Exception as e:
        print(f"stop failed: {e}")


def _run_bot(bot_id: int, zip_path: str, job: dict):
    folder = bot_dir(bot_id)
    os.makedirs(folder, exist_ok=True)
    # server ke secrets (FAM_API_KEY waghera) bot ko nahi milte
    env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "TZ", "SYSTEMROOT") if k in os.environ}
    env["PYTHONUNBUFFERED"] = "1"
    try:
        with open(os.path.join(folder, "bot.log"), "w", encoding="utf-8") as log:
            with zipfile.ZipFile(zip_path) as z:
                for name in z.namelist():
                    # purana database overwrite nahi karna
                    if name.endswith(".db") and os.path.exists(os.path.join(folder, name)):
                        continue
                    z.extract(name, folder)

            found = []
            for root, dirs, files in os.walk(folder):
                dirs[:] = [d for d in dirs if d not in ("_deps", "__MACOSX")]
                for f in files:
                    if f in ("main.py", "bot.py"):
                        found.append((root.count(os.sep), f != "main.py", root, f))
            if not found:
                log.write("ERROR: ZIP me main.py ya bot.py nahi mila.\n")
                set_bot_status(bot_id, "crashed")
                return
            _, _, root, script = min(found)

            def launch(cmd):
                with PROC_LOCK:
                    if PROCS.get(bot_id) is not job:  # beech me Stop dabaya gaya
                        return None
                    job["proc"] = subprocess.Popen(
                        cmd, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT,
                        start_new_session=True,
                    )
                    return job["proc"]

            if os.path.exists(os.path.join(root, "requirements.txt")):
                log.write("Installing requirements...\n")
                log.flush()
                deps = os.path.join(folder, "_deps")
                pip = launch([sys.executable, "-m", "pip", "install", "-r", "requirements.txt", "--target", deps, "--upgrade"])
                if not pip:
                    return
                if pip.wait() != 0:
                    if PROCS.get(bot_id) is job:
                        set_bot_status(bot_id, "crashed")
                    return
                env["PYTHONPATH"] = deps

            log.write(f"Starting {script}...\n")
            log.flush()
            proc = launch([sys.executable, script])
            if not proc:
                return
            code = proc.wait()
            log.write(f"\nBot band ho gaya (exit code {code}).\n")
            if PROCS.get(bot_id) is job:
                set_bot_status(bot_id, "crashed")
    except Exception as e:
        with open(os.path.join(folder, "bot.log"), "a", encoding="utf-8") as log:
            log.write(f"ERROR: {e}\n")
        set_bot_status(bot_id, "crashed")


def start_process(bot_id: int, zip_path: str):
    stop_process(bot_id)  # ek bot ki do copy = Telegram 409 error
    job = {}
    with PROC_LOCK:
        PROCS[bot_id] = job
    set_bot_status(bot_id, "running")
    threading.Thread(target=_run_bot, args=(bot_id, zip_path, job), daemon=True).start()


def can_run_code(user) -> bool:
    # customers ka code isolate nahi hota, isliye default sirf admin
    return bool(is_admin(user)) or os.getenv("ALLOW_USER_BOTS") == "1"


@app.on_event("startup")
def resume_bots():
    conn = db()
    rows = conn.execute("SELECT id, filename FROM bots WHERE status = 'running'").fetchall()
    conn.close()
    for r in rows:
        start_process(r["id"], r["filename"])


@atexit.register
def kill_all_bots():
    for bot_id in list(PROCS):
        stop_process(bot_id)


@app.get("/bot/{bot_id}/logs", response_class=HTMLResponse)
def bot_logs(request: Request, bot_id: int):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    conn = db()
    bot = conn.execute("SELECT * FROM bots WHERE id = ? AND user_id = ?", (bot_id, user["id"])).fetchone()
    conn.close()
    if not bot:
        raise HTTPException(404, "Bot not found")
    body = (
        f"<div class='card'><h2 style='margin-top:0'>Logs: {html.escape(bot['name'])} ({html.escape(bot['status'])})</h2>"
        f"<pre style='white-space:pre-wrap;word-break:break-all;font-size:12px'>{html.escape(read_log(bot_id))}</pre>"
        f"<a class='btn btn-purple' href='/bot/{bot_id}/logs'>Refresh</a> <a class='btn btn-outline' href='/dashboard'>Back</a></div>"
    )
    return page("Logs", body, user, wide=True)


@app.post("/bot/{bot_id}/start")
def start_bot(request: Request, bot_id: int):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    plan, _ = get_effective_plan(user)
    if plan["projects"] == 0:
        return page("Upgrade", "<div class='card err'>Active plan required to run bot. <a href='/plans'>Buy Plan</a></div>", user)
    conn = db()
    bot = conn.execute("SELECT * FROM bots WHERE id = ? AND user_id = ?", (bot_id, user["id"])).fetchone()
    if not bot:
        conn.close()
        raise HTTPException(404, "Bot not found")
    conn.close()
    if not can_run_code(user):
        return page("Not available", "<div class='card err'>Bot run karna abhi band hai. Admin se contact karo.</div>", user)
    start_process(bot_id, bot["filename"])
    return RedirectResponse(f"/bot/{bot_id}/logs", status_code=303)


@app.post("/bot/{bot_id}/stop")
def stop_bot(request: Request, bot_id: int):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    conn = db()
    bot = conn.execute("SELECT * FROM bots WHERE id = ? AND user_id = ?", (bot_id, user["id"])).fetchone()
    if not bot:
        conn.close()
        raise HTTPException(404, "Bot not found")
    stop_process(bot_id)
    conn.execute("UPDATE bots SET status = ? WHERE id = ?", ("stopped", bot_id))
    conn.commit()
    conn.close()
    return RedirectResponse("/dashboard", status_code=303)


@app.post("/buy/{plan_key}")
def buy_plan(request: Request, plan_key: str):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    p = get_plan(plan_key)
    if not p:
        raise HTTPException(404, "Plan not found")

    fg = fam_client()
    if not fg:
        return page(
            "FamGateway Missing",
            "<div class='card err'>FAM_API_KEY set nahi hai. Admin panel se API key set karo.</div>",
            user
        )

    settings = get_settings()
    base_url = public_base_url(request, settings["base_url"])

    try:
        order = fg.create_order(
            amount=float(p["price"]),
            customer_name=user["email"],
            customer_email=user["email"],
            webhook_url=f"{base_url}/api/fam-webhook"
        )
    except FamGatewayError as e:
        return page("Payment Error", f"<div class='card err'>Order create failed: {html.escape(str(e))}</div>", user)
    except Exception as e:
        return page("Payment Error", f"<div class='card err'>Network error: {html.escape(str(e))}</div>", user)

    order_id = order.order_id
    qr_url = order.qr_url
    upi_intent = getattr(order, "upi_intent", "")

    conn = db()
    conn.execute(
        "INSERT OR REPLACE INTO orders(order_id, user_id, plan, amount, status, qr_url, upi_intent) VALUES(?, ?, ?, ?, ?, ?, ?)",
        (order_id, user["id"], plan_key, p["price"], "pending", qr_url, upi_intent)
    )
    conn.commit()
    conn.close()
    return RedirectResponse(f"/checkout/{order_id}", status_code=303)


@app.get("/checkout/{order_id}", response_class=HTMLResponse)
def checkout_page(request: Request, order_id: str):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    conn = db()
    order = conn.execute("SELECT * FROM orders WHERE order_id = ? AND user_id = ?", (order_id, user["id"])).fetchone()
    conn.close()
    if not order:
        raise HTTPException(404, "Order not found")
    if order["status"] == "paid":
        return RedirectResponse("/dashboard", status_code=303)
    p = get_plan(order["plan"], include_inactive=True)
    plan_name = p["name"] if p else order["plan"]
    upi_href = order["upi_intent"] or "#"
    body = f"""
    <div class="card">
        <h2 style="margin-top:0">Complete Payment — {html.escape(plan_name)} Plan</h2>
        <p><b>Order ID:</b> <code>{html.escape(order_id)}</code></p>
        <p><b>Amount:</b> <span class="price" style="font-size:26px">₹{int(order["amount"])}</span></p>
        <div class="qr-box">
            <img src="{html.escape(order["qr_url"])}" alt="UPI QR Code">
            <p style="color:#6b7280;font-size:13px">Scan QR or tap UPI App button. Expires in 10 minutes.</p>
        </div>
        <div class="pay-actions">
            <a class="btn btn-purple btn-block" href="{html.escape(upi_href)}">📲 Pay via UPI App</a>
            <a class="btn btn-outline btn-block" href="/dashboard">Cancel / Back to Dashboard</a>
        </div>
        <p id="pay-status" style="text-align:center;margin-top:16px;font-weight:700;color:#6d28d9">⏳ Waiting for UPI payment...</p>
    </div>
    """
    script = f"""
    <script>
    const orderId = "{order_id}";
    async function poll() {{
        try {{
            const res = await fetch("https://famgateway.in/api/checkout-status.php?order_id=" + orderId);
            const data = await res.json();
            if (data.status === "success") {{
                document.getElementById("pay-status").innerText = "✅ Payment received! Activating plan...";
                window.location.href = "/payment-success?order_id=" + orderId;
                return;
            }}
            if (data.status === "expired") {{
                document.getElementById("pay-status").innerText = "⌛ Order expired. Please create a new order.";
                document.getElementById("pay-status").style.color = "#dc2626";
                return;
            }}
        }} catch (e) {{}}
        setTimeout(poll, 3000);
    }}
    poll();
    </script>
    """
    return page("UPI Checkout", body, user, script=script)


@app.get("/payment-success", response_class=HTMLResponse)
def payment_success(request: Request, order_id: str = ""):
    user = current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    if not order_id:
        return page("Error", "<div class='card err'>Missing order_id.</div>", user)

    verified = fam_server_verify(order_id)
    status_val = ""
    utr = ""
    sender = ""
    if isinstance(verified, dict):
        data = verified.get("data", verified)
        status_val = str(data.get("status", "")).lower()
        utr = str(data.get("utr", "") or "")
        sender = str(data.get("sender_name", "") or "")

    if status_val != "success" and get_settings()["fam_api_key"]:
        try:
            url = f"https://famgateway.in/api/checkout-status.php?order_id={order_id}"
            with urllib.request.urlopen(url, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                status_val = str(data.get("status", "")).lower()
                utr = str(data.get("utr", "") or utr)
                sender = str(data.get("sender_name", "") or sender)
        except Exception:
            pass

    if status_val == "success":
        fulfill_order(order_id, utr, sender)
        return RedirectResponse("/dashboard", status_code=303)

    body = f"""
    <div class="card">
        <h2 style="margin-top:0">Payment Not Confirmed Yet</h2>
        <p>Order <code>{html.escape(order_id)}</code> status: <b>{html.escape(status_val or "pending")}</b>.</p>
        <a class="btn btn-purple btn-block" href="/checkout/{html.escape(order_id)}">Try Again / Re-check</a>
        <a class="btn btn-outline btn-block" href="/dashboard" style="margin-top:8px">Back to Dashboard</a>
    </div>
    """
    return page("Payment Status", body, user)


@app.post("/api/fam-webhook")
async def fam_webhook(request: Request):
    raw_body = await request.body()
    signature = request.headers.get("x-famgateway-signature", "")
    api_key = get_settings()["fam_api_key"]
    if not api_key or not signature:
        raise HTTPException(401, "Missing signature or API key")
    expected = hmac.new(api_key.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise HTTPException(401, "Invalid signature")

    payload = json.loads(raw_body.decode("utf-8"))
    if payload.get("event") == "payment.success":
        order_id = payload.get("order_id", "")
        utr = payload.get("utr", "")
        sender = payload.get("sender_name", "")
        if order_id:
            fulfill_order(order_id, utr, sender)
        return {"status": "success", "message": "Order fulfilled"}
    return {"status": "ignored"}


# ================== SUPER ADMIN ==================

def admin_guard(request: Request):
    user = current_user(request)
    if not user or not is_admin(user):
        raise HTTPException(403, "Admin only")
    return user


def admin_nav(active: str) -> str:
    tabs = [
        ("overview", "/admin", "Overview"),
        ("settings", "/admin/settings", "Site & FamPay Settings"),
        ("plans", "/admin/plans", "Plans / Products"),
        ("users", "/admin/users", "Users"),
        ("files", "/admin/files", "User Uploaded Files"),
        ("orders", "/admin/orders", "Orders & Payments"),
    ]
    out = '<div class="admin-tabs">'
    for key, href, label in tabs:
        cls = "active" if key == active else ""
        out += f'<a class="{cls}" href="{href}">{label}</a>'
    out += '</div>'
    return out


@app.get("/admin", response_class=HTMLResponse)
def admin_home(request: Request):
    user = admin_guard(request)
    conn = db()
    users_c = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    bots_c = conn.execute("SELECT COUNT(*) AS c FROM bots").fetchone()["c"]
    orders_c = conn.execute("SELECT COUNT(*) AS c FROM orders").fetchone()["c"]
    paid_c = conn.execute("SELECT COUNT(*) AS c FROM payments WHERE status LIKE 'paid%'").fetchone()["c"]
    rev = conn.execute("SELECT COALESCE(SUM(amount),0) AS s FROM payments WHERE status LIKE 'paid%'").fetchone()["s"]
    conn.close()
    settings = get_settings()
    body = f"""
    {admin_nav("overview")}
    <h1>Super Admin Panel</h1>
    <div class="grid2">
        <div class="card"><b>Total Users:</b> {users_c}</div>
        <div class="card"><b>Total Projects:</b> {bots_c}</div>
        <div class="card"><b>Total Orders:</b> {orders_c}</div>
        <div class="card"><b>Paid Orders:</b> {paid_c}</div>
        <div class="card"><b>Total Revenue:</b> ₹{int(rev)}</div>
        <div class="card"><b>Current Site Name:</b> {html.escape(settings["site_name"])}</div>
    </div>
    <div class="card">
        <p>Admin account: <b>{html.escape(get_settings()["admin_email"])}</b></p>
        <p>For security, change the initial password from Site & FamPay Settings after first login.</p>
    </div>
    """
    return page("Admin Overview", body, user, wide=True)


@app.get("/admin/settings", response_class=HTMLResponse)
def admin_settings_page(request: Request):
    user = admin_guard(request)
    s = get_settings()
    body = f"""
    {admin_nav("settings")}
    <h1>Site & FamPay Settings</h1>
    <div class="card">
        <form method="post" action="/admin/settings">
            <label>Website Name</label>
            <input name="site_name" value="{html.escape(s['site_name'])}" required>

            <label>Telegram Username (DM button ke liye)</label>
            <input name="telegram_username" value="{html.escape(s.get('telegram_username', ''))}" placeholder="@aapka_username">

            <label>FamGateway API Key</label>
            <input name="fam_api_key" value="{html.escape(s['fam_api_key'])}" placeholder="fam_xxxxxxxxxxxx">

            <label>Base URL (for webhook)</label>
            <input name="base_url" value="{html.escape(s['base_url'])}" placeholder="https://yourdomain.com">

            <label>Admin Email</label>
            <input name="admin_email" type="email" value="{html.escape(s['admin_email'])}" required>

            <label>New Admin Password (leave blank to keep same)</label>
            <input name="new_password" type="password" placeholder="New password (min 6)">

            <button class="btn btn-purple" type="submit">Save Settings</button>
        </form>
    </div>
    """
    return page("Admin Settings", body, user, wide=True)


@app.post("/admin/settings")
def admin_settings_save(
    request: Request,
    site_name: str = Form(...),
    fam_api_key: str = Form(""),
    telegram_username: str = Form(""),
    base_url: str = Form(""),
    admin_email: str = Form(...),
    new_password: str = Form(""),
):
    user = admin_guard(request)
    set_setting("site_name", site_name.strip() or "HostX")
    set_setting("fam_api_key", fam_api_key.strip())
    set_setting("telegram_username", telegram_username.strip())
    set_setting("base_url", base_url.strip().rstrip("/"))
    new_admin = admin_email.strip().lower()
    set_setting("admin_email", new_admin)

    if new_password.strip():
        if len(new_password.strip()) < 6:
            return page("Error", "<div class='card err'>Password min 6 characters.</div>", user, wide=True)
        conn = db()
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(new_password.strip()), user["id"])
        )
        conn.commit()
        conn.close()

    if new_admin != user["email"].strip().lower():
        return RedirectResponse("/dashboard", status_code=303)
    return RedirectResponse("/admin/settings", status_code=303)


@app.get("/admin/plans", response_class=HTMLResponse)
def admin_plans_page(request: Request):
    user = admin_guard(request)
    plans = get_plans(include_inactive=True)
    rows = ""
    for key, p in plans.items():
        status_badge = '<span class="badge">Active</span>' if p["active"] else '<span class="badge" style="background:#fee2e2;color:#991b1b">Hidden</span>'
        rows += f"""
        <tr>
            <td><code>{html.escape(key)}</code></td>
            <td>{html.escape(p["name"])}</td>
            <td>₹{p["price"]}</td>
            <td>{p["days"]} days</td>
            <td>{"Unlimited" if p["projects"] > 100000 else p["projects"]}</td>
            <td>{status_badge}</td>
            <td>
                <a class="btn btn-sm btn-outline" href="/admin/plans/edit/{html.escape(key)}">Edit</a>
                <form method="post" action="/admin/plans/delete/{html.escape(key)}" style="display:inline" onsubmit="return confirm('Delete this plan?')">
                    <button class="btn btn-sm btn-danger">Delete</button>
                </form>
            </td>
        </tr>
        """
    body = f"""
    {admin_nav("plans")}
    <h1>Plans / Products Management</h1>
    <div class="card">
        <h2 style="margin-top:0;font-size:18px">Add New Plan / Product</h2>
        <form method="post" action="/admin/plans/add">
            <label>Plan Key (slug)</label>
            <input name="plan_key" placeholder="vip50" required pattern="[a-zA-Z0-9_-]+">
            <label>Plan Name</label>
            <input name="name" placeholder="VIP 50" required>
            <label>Price (₹)</label>
            <input name="price" type="number" min="1" value="49" required>
            <label>Validity (days)</label>
            <input name="days" type="number" min="1" value="30" required>
            <label>Projects Limit (999999 for unlimited)</label>
            <input name="projects" type="number" min="1" value="2" required>
            <label>Features (one per line)</label>
            <textarea name="features" rows="5">30 days validity
2 Projects
Free SSL</textarea>
            <label><input type="checkbox" name="popular" style="width:auto"> Mark as POPULAR</label>
            <button class="btn btn-purple" type="submit">Add Plan</button>
        </form>
    </div>
    <div class="card">
        <h2 style="margin-top:0;font-size:18px">All Plans</h2>
        <table>
            <tr><th>Key</th><th>Name</th><th>Price</th><th>Validity</th><th>Projects</th><th>Status</th><th>Action</th></tr>
            {rows or "<tr><td colspan='7'>No plans.</td></tr>"}
        </table>
    </div>
    """
    return page("Admin Plans", body, user, wide=True)


@app.post("/admin/plans/add")
def admin_plan_add(
    request: Request,
    plan_key: str = Form(...),
    name: str = Form(...),
    price: int = Form(...),
    days: int = Form(...),
    projects: int = Form(...),
    features: str = Form(""),
    popular: str = Form(None),
):
    admin_guard(request)
    key = plan_key.strip().lower().replace(" ", "-")
    conn = db()
    exists = conn.execute("SELECT 1 FROM plans WHERE plan_key = ?", (key,)).fetchone()
    if exists:
        conn.close()
        return page("Error", f"<div class='card err'>Plan key '{html.escape(key)}' already exists.</div><a class='btn btn-purple' href='/admin/plans'>Back</a>", current_user(request), wide=True)
    conn.execute(
        "INSERT INTO plans(plan_key, name, price, days, projects, popular, features, active) VALUES(?, ?, ?, ?, ?, ?, ?, 1)",
        (key, name.strip(), price, days, projects, 1 if popular else 0, features.strip())
    )
    conn.commit()
    conn.close()
    return RedirectResponse("/admin/plans", status_code=303)


@app.get("/admin/plans/edit/{plan_key}", response_class=HTMLResponse)
def admin_plan_edit_page(request: Request, plan_key: str):
    user = admin_guard(request)
    p = get_plan(plan_key, include_inactive=True)
    if not p:
        raise HTTPException(404, "Plan not found")
    feats_text = "\n".join(p["features"])
    checked = "checked" if p["popular"] else ""
    active_checked = "checked" if p["active"] else ""
    body = f"""
    {admin_nav("plans")}
    <h1>Edit Plan: {html.escape(plan_key)}</h1>
    <div class="card">
        <form method="post" action="/admin/plans/edit/{html.escape(plan_key)}">
            <label>Plan Name</label>
            <input name="name" value="{html.escape(p['name'])}" required>
            <label>Price (₹)</label>
            <input name="price" type="number" min="1" value="{p['price']}" required>
            <label>Validity (days)</label>
            <input name="days" type="number" min="1" value="{p['days']}" required>
            <label>Projects Limit (999999 for unlimited)</label>
            <input name="projects" type="number" min="1" value="{p['projects']}" required>
            <label>Features (one per line)</label>
            <textarea name="features" rows="6">{html.escape(feats_text)}</textarea>
            <label><input type="checkbox" name="popular" style="width:auto" {checked}> Mark as POPULAR</label><br>
            <label><input type="checkbox" name="active" style="width:auto" {active_checked}> Active (visible on site)</label>
            <br><br>
            <button class="btn btn-purple" type="submit">Save Changes</button>
            <a class="btn btn-outline" href="/admin/plans">Cancel</a>
        </form>
    </div>
    """
    return page("Edit Plan", body, user, wide=True)


@app.post("/admin/plans/edit/{plan_key}")
def admin_plan_edit_save(
    request: Request,
    plan_key: str,
    name: str = Form(...),
    price: int = Form(...),
    days: int = Form(...),
    projects: int = Form(...),
    features: str = Form(""),
    popular: str = Form(None),
    active: str = Form(None),
):
    admin_guard(request)
    conn = db()
    conn.execute(
        "UPDATE plans SET name = ?, price = ?, days = ?, projects = ?, popular = ?, features = ?, active = ? WHERE plan_key = ?",
        (name.strip(), price, days, projects, 1 if popular else 0, features.strip(), 1 if active else 0, plan_key)
    )
    conn.commit()
    conn.close()
    return RedirectResponse("/admin/plans", status_code=303)


@app.post("/admin/plans/delete/{plan_key}")
def admin_plan_delete(request: Request, plan_key: str):
    admin_guard(request)
    conn = db()
    conn.execute("DELETE FROM plans WHERE plan_key = ?", (plan_key,))
    first = conn.execute("SELECT plan_key FROM plans WHERE active = 1 ORDER BY price ASC LIMIT 1").fetchone()
    fallback = first["plan_key"] if first else "starter"
    conn.execute("UPDATE users SET plan = ?, plan_expires_at = NULL WHERE plan = ?", (fallback, plan_key))
    conn.commit()
    conn.close()
    return RedirectResponse("/admin/plans", status_code=303)


@app.get("/admin/users", response_class=HTMLResponse)
def admin_users_page(request: Request):
    user = admin_guard(request)
    plans = get_plans(include_inactive=True)
    conn = db()
    users = conn.execute("SELECT * FROM users ORDER BY id DESC").fetchall()
    conn.close()

    plan_options = "".join(
        f"<option value='{html.escape(k)}'>{html.escape(v['name'])} (₹{v['price']})</option>"
        for k, v in plans.items()
    )
    rows = ""
    for u in users:
        rows += f"""
        <tr>
            <td>{u['id']}</td>
            <td>{html.escape(u['email'])}</td>
            <td>
                <form method="post" action="/admin/users/{u['id']}/update" style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
                    <select name="plan" style="width:auto">{plan_options}</select>
                    <input name="days" type="number" min="0" value="30" style="width:90px">
                    <button class="btn btn-sm btn-purple">Save</button>
                </form>
            </td>
            <td>{html.escape(str(u['plan_expires_at'] or '-'))}</td>
            <td>
                <form method="post" action="/admin/users/{u['id']}/delete" onsubmit="return confirm('Delete user?')">
                    <button class="btn btn-sm btn-danger">Delete</button>
                </form>
            </td>
        </tr>
        """
    body = f"""
    {admin_nav("users")}
    <h1>User Management</h1>
    <div class="card">
        <table>
            <tr><th>ID</th><th>Email</th><th>Plan & Expiry</th><th>Expires At</th><th>Action</th></tr>
            {rows or "<tr><td colspan='5'>No users.</td></tr>"}
        </table>
    </div>
    """
    return page("Admin Users", body, user, wide=True)


@app.post("/admin/users/{user_id}/update")
def admin_user_update(request: Request, user_id: int, plan: str = Form(...), days: int = Form(30)):
    admin_guard(request)
    conn = db()
    if days and days > 0:
        expires = (datetime.utcnow() + timedelta(days=days)).isoformat()
        conn.execute("UPDATE users SET plan = ?, plan_expires_at = ? WHERE id = ?", (plan, expires, user_id))
    else:
        conn.execute("UPDATE users SET plan = ?, plan_expires_at = NULL WHERE id = ?", (plan, user_id))
    conn.commit()
    conn.close()
    return RedirectResponse("/admin/users", status_code=303)


@app.post("/admin/users/{user_id}/delete")
def admin_user_delete(request: Request, user_id: int):
    user = admin_guard(request)
    if user["id"] == user_id:
        return page("Error", "<div class='card err'>Cannot delete yourself.</div>", user, wide=True)
    conn = db()
    conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    for row in conn.execute("SELECT id FROM bots WHERE user_id = ?", (user_id,)).fetchall():
        stop_process(row["id"])
    conn.execute("DELETE FROM bots WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()
    return RedirectResponse("/admin/users", status_code=303)


@app.get("/admin/files", response_class=HTMLResponse)
def admin_files_page(request: Request):
    user = admin_guard(request)
    conn = db()
    rows = conn.execute("""
        SELECT b.*, u.email FROM bots b
        JOIN users u ON u.id = b.user_id
        ORDER BY b.id DESC
    """).fetchall()
    conn.close()

    html_rows = ""
    for b in rows:
        exists = os.path.exists(b["filename"])
        size = os.path.getsize(b["filename"]) if exists else 0
        html_rows += f"""
        <tr>
            <td>{b['id']}</td>
            <td>{html.escape(b['email'])}</td>
            <td><b>{html.escape(b['name'])}</b></td>
            <td>{html.escape(b['original_name'] or os.path.basename(b['filename']))}</td>
            <td>{size} bytes</td>
            <td>{html.escape(b['status'])}</td>
            <td>
                <a class="btn btn-sm btn-purple" href="/admin/files/view/{b['id']}">View ZIP Files</a>
                <form method="post" action="/admin/files/delete/{b['id']}" style="display:inline" onsubmit="return confirm('Delete this uploaded project?')">
                    <button class="btn btn-sm btn-danger">Delete</button>
                </form>
            </td>
        </tr>
        """
    body = f"""
    {admin_nav("files")}
    <h1>User Uploaded Files (ZIP Inspector)</h1>
    <div class="card">
        <table>
            <tr><th>ID</th><th>User</th><th>Project</th><th>ZIP Name</th><th>Size</th><th>Status</th><th>Action</th></tr>
            {html_rows or "<tr><td colspan='7'>No uploaded files.</td></tr>"}
        </table>
    </div>
    """
    return page("Admin Files", body, user, wide=True)


@app.get("/admin/files/view/{bot_id}", response_class=HTMLResponse)
def admin_file_view(request: Request, bot_id: int):
    user = admin_guard(request)
    conn = db()
    b = conn.execute("""
        SELECT b.*, u.email FROM bots b
        JOIN users u ON u.id = b.user_id
        WHERE b.id = ?
    """, (bot_id,)).fetchone()
    conn.close()
    if not b:
        raise HTTPException(404, "Project not found")
    path = b["filename"]
    if not os.path.exists(path):
        return page("Missing", "<div class='card err'>ZIP file missing on server.</div>", user, wide=True)
    try:
        zf = zipfile.ZipFile(path, "r")
    except Exception as e:
        return page("Invalid ZIP", f"<div class='card err'>ZIP read error: {html.escape(str(e))}</div>", user, wide=True)

    items_html = ""
    with zf:
        infos = zf.infolist()
        if not infos:
            items_html = "<div class='card'>ZIP is empty.</div>"
        for info in infos:
            name = info.filename
            size = info.file_size
            if info.is_dir():
                items_html += f"<div class='card'><b>📁 {html.escape(name)}</b> (folder)</div>"
                continue
            preview_html = ""
            ext = os.path.splitext(name)[1].lower()
            text_exts = {".py", ".txt", ".json", ".md", ".env", ".cfg", ".ini", ".yaml", ".yml", ".js", ".html", ".css", ".xml", ".sh", ".bat"}
            if ext in text_exts:
                try:
                    with zf.open(info) as f:
                        raw = f.read(MAX_PREVIEW_BYTES + 1)
                    truncated = len(raw) > MAX_PREVIEW_BYTES
                    raw = raw[:MAX_PREVIEW_BYTES]
                    content = raw.decode("utf-8", errors="replace")
                    if truncated:
                        content += "\n... (truncated)"
                    preview_html = f"<pre class='code'>{html.escape(content)}</pre>"
                except Exception as e:
                    preview_html = f"<p class='err'>Preview error: {html.escape(str(e))}</p>"
            else:
                preview_html = "<p style='color:#6b7280;font-size:13px'>Binary or unsupported preview type.</p>"
            items_html += f"""
            <div class="card">
                <b>📄 {html.escape(name)}</b> <span style="color:#6b7280">({size} bytes)</span>
                {preview_html}
            </div>
            """
    body = f"""
    {admin_nav("files")}
    <h1>ZIP Contents — {html.escape(b['name'])}</h1>
    <div class="card">
        <b>User:</b> {html.escape(b['email'])}<br>
        <b>ZIP File:</b> {html.escape(os.path.basename(path))}<br>
        <b>Uploaded At:</b> {html.escape(str(b['created_at']))}
    </div>
    {items_html}
    <a class="btn btn-outline" href="/admin/files">← Back to Uploaded Files</a>
    """
    return page("ZIP Inspector", body, user, wide=True)


@app.post("/admin/files/delete/{bot_id}")
def admin_file_delete(request: Request, bot_id: int):
    admin_guard(request)
    conn = db()
    b = conn.execute("SELECT * FROM bots WHERE id = ?", (bot_id,)).fetchone()
    if b:
        try:
            if os.path.exists(b["filename"]):
                os.remove(b["filename"])
        except Exception:
            pass
        stop_process(bot_id)
        conn.execute("DELETE FROM bots WHERE id = ?", (bot_id,))
        conn.commit()
    conn.close()
    return RedirectResponse("/admin/files", status_code=303)


@app.get("/admin/orders", response_class=HTMLResponse)
def admin_orders_page(request: Request):
    user = admin_guard(request)
    conn = db()
    orders = conn.execute("SELECT * FROM orders ORDER BY rowid DESC").fetchall()
    payments = conn.execute("SELECT * FROM payments ORDER BY id DESC").fetchall()
    conn.close()
    orders_html = "".join(
        f"<tr><td>{html.escape(o['order_id'])}</td><td>{o['user_id']}</td><td>{html.escape(o['plan'])}</td><td>₹{o['amount']}</td><td>{html.escape(o['status'])}</td><td>{html.escape(str(o['utr'] or '-'))}</td><td>{html.escape(str(o['created_at']))}</td></tr>"
        for o in orders
    )
    pay_html = "".join(
        f"<tr><td>{p['id']}</td><td>{p['user_id']}</td><td>{html.escape(p['plan'])}</td><td>₹{p['amount']}</td><td>{html.escape(p['status'])}</td><td>{html.escape(str(p['order_id'] or '-'))}</td><td>{html.escape(str(p['utr'] or '-'))}</td><td>{html.escape(str(p['created_at']))}</td></tr>"
        for p in payments
    )
    body = f"""
    {admin_nav("orders")}
    <h1>Orders & Payments</h1>
    <div class="card">
        <h2 style="margin-top:0;font-size:18px">FamGateway Orders</h2>
        <table>
            <tr><th>Order ID</th><th>User</th><th>Plan</th><th>Amount</th><th>Status</th><th>UTR</th><th>Created</th></tr>
            {orders_html or "<tr><td colspan='7'>No orders.</td></tr>"}
        </table>
    </div>
    <div class="card">
        <h2 style="margin-top:0;font-size:18px">Payments</h2>
        <table>
            <tr><th>ID</th><th>User</th><th>Plan</th><th>Amount</th><th>Status</th><th>Order ID</th><th>UTR</th><th>Created</th></tr>
            {pay_html or "<tr><td colspan='8'>No payments.</td></tr>"}
        </table>
    </div>
    """
    return page("Admin Orders", body, user, wide=True)


if __name__ == "__main__":
    print("=" * 50)
    print("HOSTX SERVER STARTED")
    print(f"Admin Gmail   : {DEFAULT_ADMIN_EMAIL}")
    print(f"Admin Password: {DEFAULT_ADMIN_PASSWORD}")
    print("=" * 50)
    uvicorn.run("app:app", host="0.0.0.0", port=int(os.getenv("PORT", 8000)), reload=True)