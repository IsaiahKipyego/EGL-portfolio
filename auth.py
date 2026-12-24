"""Authentication, sessions, CSRF protection, and role-based access control."""
import argparse
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import threading
import time
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent

SESSION_COOKIE = "eastwood_session"
CSRF_COOKIE = "eastwood_csrf"
SESSION_TTL_SECONDS = 7 * 24 * 60 * 60  # 7 days
MIN_PASSWORD_LENGTH = 8
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

ROLES = ("super_admin", "admin", "editor", "user")
ROLE_LABELS = {
    "super_admin": "Super Admin",
    "admin": "Admin",
    "editor": "Editor",
    "user": "Member",
}
ROLE_DESCRIPTIONS = {
    "super_admin": "Full system access, including managing users and reassigning roles.",
    "admin": "Full website settings, content, and inquiry management.",
    "editor": "Manage content collections and reply to inquiries.",
    "user": "Public member account with personal inquiry history.",
}
DASHBOARD_ROLES = {"super_admin", "admin", "editor"}

WEBSITE_TABLES = ("site_settings", "navigation_items", "home_about", "company_profile", "hero_slides")
CONTENT_TABLES = ("services", "projects", "stats", "testimonials", "team", "posts", "partners")
ENGAGEMENT_TABLES = ("inquiries",)

SECTION_ROLES = {
    **{t: {"super_admin", "admin"} for t in WEBSITE_TABLES},
    **{t: {"super_admin", "admin", "editor"} for t in CONTENT_TABLES},
    **{t: {"super_admin", "admin", "editor"} for t in ENGAGEMENT_TABLES},
    "users": {"super_admin"},
}

# Lightweight in-memory failed login throttling (per client IP + email).
_RATE_LOCK = threading.Lock()
_FAILED_LOGINS = {}
_RATE_WINDOW = 300  # 5 minutes
_RATE_LIMIT = 10


class AuthError(ValueError):
    """Validation or authorization failure with a user-safe message."""


class RateLimitError(AuthError):
    """Too many failed authentication attempts."""


@contextmanager
def connect():
    with closing(sqlite3.connect(ROOT / "eastwood.db")) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        yield db


def _utc_now():
    return datetime.now(timezone.utc)


def _format_ts(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _parse_ts(value):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _hash_token(raw_token):
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def hash_password(password):
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        raise AuthError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.")
    if len(password) > 256:
        raise AuthError("Password must be at most 256 characters long.")
    n, r, p = 2**14, 8, 1
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=32)
    return f"scrypt${n}${r}${p}${salt.hex()}${digest.hex()}"


def verify_password(password, stored_hash):
    if not isinstance(password, str) or not stored_hash:
        return False
    try:
        parts = stored_hash.split("$")
        if len(parts) != 6 or parts[0] != "scrypt":
            return False
        n, r, p = int(parts[1]), int(parts[2]), int(parts[3])
        salt = bytes.fromhex(parts[4])
        expected = bytes.fromhex(parts[5])
        actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=len(expected))
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def normalize_email(email):
    return (email or "").strip().lower()


def validate_email(email):
    value = normalize_email(email)
    if not value or len(value) > 254 or not EMAIL_RE.match(value):
        raise AuthError("Enter a valid email address.")
    return value


def validate_name(full_name):
    value = (full_name or "").strip()
    if not value or len(value) > 120:
        raise AuthError("Enter your full name (up to 120 characters).")
    return value


def validate_role(role):
    value = (role or "").strip()
    if value not in ROLES:
        raise AuthError("Choose a valid role.")
    return value


def safe_next(target, default="/"):
    if not target or not isinstance(target, str):
        return default
    target = target.strip()
    if not target.startswith("/") or target.startswith("//") or "\\" in target:
        return default
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc:
        return default
    path = parsed.path
    if parsed.query:
        path += "?" + parsed.query
    return path


def parse_cookies(headers):
    header = headers.get("Cookie", "") if headers else ""
    cookie = SimpleCookie()
    if header:
        try:
            cookie.load(header)
        except Exception:
            return {}
    return {k: v.value for k, v in cookie.items()}


def _cookie_flags():
    flags = ["Path=/", "HttpOnly", "SameSite=Lax"]
    if os.environ.get("EASTWOOD_SECURE_COOKIES") == "1":
        flags.append("Secure")
    return "; ".join(flags)


def session_cookie_header(raw_token):
    return f"{SESSION_COOKIE}={raw_token}; Max-Age={SESSION_TTL_SECONDS}; {_cookie_flags()}"


def clear_session_cookie_header():
    return f"{SESSION_COOKIE}=; Max-Age=0; {_cookie_flags()}"


def csrf_cookie_header(token):
    return f"{CSRF_COOKIE}={token}; Max-Age={SESSION_TTL_SECONDS}; {_cookie_flags()}"


def can_access_dashboard(user):
    return bool(user and user.get("active") and user.get("role") in DASHBOARD_ROLES)


def can_access_section(user, section):
    if not can_access_dashboard(user):
        return False
    allowed = SECTION_ROLES.get(section)
    return bool(allowed and user["role"] in allowed)


def default_landing(user):
    return "/admin" if can_access_dashboard(user) else "/account"


def _rate_key(ip, email):
    return f"{ip or 'unknown'}|{normalize_email(email)}"


def check_rate_limit(ip, email):
    now = time.monotonic()
    key = _rate_key(ip, email)
    with _RATE_LOCK:
        attempts = [t for t in _FAILED_LOGINS.get(key, []) if now - t < _RATE_WINDOW]
        if attempts:
            _FAILED_LOGINS[key] = attempts
        else:
            _FAILED_LOGINS.pop(key, None)
        if len(attempts) >= _RATE_LIMIT:
            raise RateLimitError("Too many failed sign-in attempts. Please wait a few minutes and try again.")


def record_failed_login(ip, email):
    now = time.monotonic()
    key = _rate_key(ip, email)
    with _RATE_LOCK:
        attempts = [t for t in _FAILED_LOGINS.get(key, []) if now - t < _RATE_WINDOW]
        attempts.append(now)
        _FAILED_LOGINS[key] = attempts


def clear_failed_logins(ip, email):
    with _RATE_LOCK:
        _FAILED_LOGINS.pop(_rate_key(ip, email), None)


def reset_rate_limits():
    with _RATE_LOCK:
        _FAILED_LOGINS.clear()


def _public_user(row):
    if not row:
        return None
    data = dict(row)
    data.pop("password_hash", None)
    return data


def cleanup_expired_sessions(db=None):
    now = _format_ts(_utc_now())
    if db is not None:
        db.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
    else:
        with connect() as conn:
            conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))


def create_session(user_id):
    raw_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(24)
    token_hash = _hash_token(raw_token)
    expires_at = _format_ts(_utc_now() + timedelta(seconds=SESSION_TTL_SECONDS))
    with connect() as db:
        cleanup_expired_sessions(db)
        db.execute(
            "INSERT INTO sessions(token_hash, user_id, csrf_token, expires_at) VALUES (?,?,?,?)",
            (token_hash, user_id, csrf_token, expires_at),
        )
    return raw_token, csrf_token


def get_session(headers):
    """Return (user_dict, csrf_token, token_hash) or (None, None, None)."""
    cookies = parse_cookies(headers)
    raw_token = cookies.get(SESSION_COOKIE)
    if not raw_token:
        return None, None, None
    token_hash = _hash_token(raw_token)
    now = _format_ts(_utc_now())
    with connect() as db:
        row = db.execute(
            """SELECT u.id, u.full_name, u.email, u.role, u.active, u.last_login_at,
                      u.created_at, u.updated_at, s.csrf_token, s.expires_at
               FROM sessions s
               JOIN users u ON u.id = s.user_id
               WHERE s.token_hash = ?""",
            (token_hash,),
        ).fetchone()
        if not row:
            return None, None, None
        expires = _parse_ts(row["expires_at"])
        if not expires or expires <= _utc_now() or not row["active"]:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
            return None, None, None
        user = {k: row[k] for k in ("id", "full_name", "email", "role", "active", "last_login_at", "created_at", "updated_at")}
        return user, row["csrf_token"], token_hash


def get_csrf_for_request(headers, session_csrf=None):
    """Return (csrf_token, set_cookie_header_or_none)."""
    if session_csrf:
        return session_csrf, None
    cookies = parse_cookies(headers)
    token = cookies.get(CSRF_COOKIE)
    if token and len(token) >= 20:
        return token, None
    token = secrets.token_urlsafe(24)
    return token, csrf_cookie_header(token)


def verify_csrf(expected, provided):
    if not expected or not provided:
        return False
    return hmac.compare_digest(str(expected), str(provided))


def delete_session(headers):
    cookies = parse_cookies(headers)
    raw_token = cookies.get(SESSION_COOKIE)
    if not raw_token:
        return
    with connect() as db:
        db.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(raw_token),))


def delete_user_sessions(db, user_id, keep_token_hash=None):
    if keep_token_hash:
        db.execute("DELETE FROM sessions WHERE user_id = ? AND token_hash != ?", (user_id, keep_token_hash))
    else:
        db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))


def _count_active_super_admins(db):
    return db.execute("SELECT count(*) FROM users WHERE role='super_admin' AND active=1").fetchone()[0]


def authenticate(email, password, client_ip=""):
    normalized = normalize_email(email)
    check_rate_limit(client_ip, normalized)
    if not normalized or not password:
        record_failed_login(client_ip, normalized)
        raise AuthError("Enter both your email address and password.")
    with connect() as db:
        row = db.execute("SELECT * FROM users WHERE email = ?", (normalized,)).fetchone()
        if not row or not verify_password(password, row["password_hash"]):
            record_failed_login(client_ip, normalized)
            raise AuthError("Invalid email address or password.")
        if not row["active"]:
            record_failed_login(client_ip, normalized)
            raise AuthError("This account has been deactivated. Contact a Super Admin.")
        db.execute("UPDATE users SET last_login_at = CURRENT_TIMESTAMP WHERE id = ?", (row["id"],))
        clear_failed_logins(client_ip, normalized)
        updated = db.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
        return _public_user(updated)


def register_user(full_name, email, password, confirm_password):
    """Public registration — ALWAYS assigns the 'user' role."""
    name = validate_name(full_name)
    addr = validate_email(email)
    if password != confirm_password:
        raise AuthError("Passwords do not match.")
    pw_hash = hash_password(password)
    with connect() as db:
        try:
            cur = db.execute(
                "INSERT INTO users(full_name, email, password_hash, role, active) VALUES (?,?,?,'user',1)",
                (name, addr, pw_hash),
            )
        except sqlite3.IntegrityError:
            raise AuthError("An account with that email address already exists.")
        return _public_user(db.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone())


def list_users():
    with connect() as db:
        rows = db.execute(
            """SELECT id, full_name, email, role, active, last_login_at, created_at, updated_at
               FROM users
               ORDER BY CASE role
                 WHEN 'super_admin' THEN 0
                 WHEN 'admin' THEN 1
                 WHEN 'editor' THEN 2
                 ELSE 3 END, id ASC"""
        ).fetchall()
        return [dict(r) for r in rows]


def get_user(user_id):
    with connect() as db:
        row = db.execute(
            """SELECT id, full_name, email, role, active, last_login_at, created_at, updated_at
               FROM users WHERE id = ?""",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None


def active_super_admin_count():
    with connect() as db:
        return _count_active_super_admins(db)


def create_user(full_name, email, password, role="user", active=1):
    name = validate_name(full_name)
    addr = validate_email(email)
    valid_role = validate_role(role)
    active_flag = 1 if int(active) else 0
    pw_hash = hash_password(password)
    with connect() as db:
        try:
            cur = db.execute(
                "INSERT INTO users(full_name, email, password_hash, role, active) VALUES (?,?,?,?,?)",
                (name, addr, pw_hash, valid_role, active_flag),
            )
        except sqlite3.IntegrityError:
            raise AuthError("An account with that email address already exists.")
        return _public_user(db.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone())


def update_user(user_id, full_name, email, role, active, new_password="", actor_id=None, keep_token_hash=None):
    name = validate_name(full_name)
    addr = validate_email(email)
    valid_role = validate_role(role)
    active_flag = 1 if int(active) else 0
    with connect() as db:
        existing = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not existing:
            raise AuthError("User not found.")
        was_active_super = existing["role"] == "super_admin" and existing["active"] == 1
        will_be_active_super = valid_role == "super_admin" and active_flag == 1
        if was_active_super and not will_be_active_super and _count_active_super_admins(db) <= 1:
            raise AuthError("Cannot demote or deactivate the last active Super Admin.")
        try:
            if new_password:
                pw_hash = hash_password(new_password)
                db.execute(
                    """UPDATE users
                       SET full_name=?, email=?, role=?, active=?, password_hash=?, updated_at=CURRENT_TIMESTAMP
                       WHERE id=?""",
                    (name, addr, valid_role, active_flag, pw_hash, user_id),
                )
            else:
                db.execute(
                    """UPDATE users
                       SET full_name=?, email=?, role=?, active=?, updated_at=CURRENT_TIMESTAMP
                       WHERE id=?""",
                    (name, addr, valid_role, active_flag, user_id),
                )
        except sqlite3.IntegrityError:
            raise AuthError("Another account already uses that email address.")
        if not active_flag:
            delete_user_sessions(db, user_id)
        elif new_password:
            delete_user_sessions(db, user_id, keep_token_hash if str(actor_id) == str(user_id) else None)
        return _public_user(db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())


def reassign_role(user_id, role):
    valid_role = validate_role(role)
    with connect() as db:
        existing = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not existing:
            raise AuthError("User not found.")
        was_active_super = existing["role"] == "super_admin" and existing["active"] == 1
        if was_active_super and valid_role != "super_admin" and _count_active_super_admins(db) <= 1:
            raise AuthError("Cannot demote the last active Super Admin.")
        db.execute("UPDATE users SET role=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (valid_role, user_id))
        return _public_user(db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())


def delete_user(user_id, actor_id=None):
    with connect() as db:
        existing = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not existing:
            raise AuthError("User not found.")
        if actor_id is not None and str(existing["id"]) == str(actor_id):
            raise AuthError("You cannot delete your own currently signed-in account.")
        if existing["role"] == "super_admin" and existing["active"] == 1 and _count_active_super_admins(db) <= 1:
            raise AuthError("Cannot delete the last active Super Admin.")
        db.execute("DELETE FROM users WHERE id = ?", (user_id,))


def update_profile(user_id, full_name):
    name = validate_name(full_name)
    with connect() as db:
        db.execute("UPDATE users SET full_name=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (name, user_id))
        return _public_user(db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())


def change_password(user_id, current_password, new_password, confirm_password, keep_token_hash=None):
    if new_password != confirm_password:
        raise AuthError("New passwords do not match.")
    with connect() as db:
        row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row or not verify_password(current_password, row["password_hash"]):
            raise AuthError("Current password is incorrect.")
        pw_hash = hash_password(new_password)
        db.execute("UPDATE users SET password_hash=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (pw_hash, user_id))
        delete_user_sessions(db, user_id, keep_token_hash)


def user_inquiries(user):
    if not user:
        return []
    with connect() as db:
        rows = db.execute(
            """SELECT * FROM inquiries
               WHERE user_id = ? OR LOWER(email) = LOWER(?)
               ORDER BY id DESC""",
            (user["id"], user["email"]),
        ).fetchall()
        return [dict(r) for r in rows]


def ensure_super_admin():
    """Ensure at least one active super_admin exists.

    Reads EASTWOOD_SUPERADMIN_EMAIL, EASTWOOD_SUPERADMIN_NAME, and
    EASTWOOD_SUPERADMIN_PASSWORD from the environment if provided. Otherwise
    generates a strong random password and returns it once so the operator
    can sign in and change it.

    Returns (email, generated_or_env_password_or_None, created_bool).
    """
    with connect() as db:
        existing = db.execute(
            "SELECT email FROM users WHERE role='super_admin' AND active=1 ORDER BY id LIMIT 1"
        ).fetchone()
        if existing:
            return existing["email"], None, False
        email = normalize_email(os.environ.get("EASTWOOD_SUPERADMIN_EMAIL") or "superadmin@eastwoodglobal.com")
        name = validate_name(os.environ.get("EASTWOOD_SUPERADMIN_NAME") or "Super Admin")
        env_password = os.environ.get("EASTWOOD_SUPERADMIN_PASSWORD")
        password = env_password if env_password else secrets.token_urlsafe(12)
        pw_hash = hash_password(password)
        by_email = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if by_email:
            db.execute(
                "UPDATE users SET role='super_admin', active=1, password_hash=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (pw_hash, by_email["id"]),
            )
        else:
            db.execute(
                "INSERT INTO users(full_name, email, password_hash, role, active) VALUES (?,?,?,'super_admin',1)",
                (name, email, pw_hash),
            )
        return email, password, True


def _cli():
    parser = argparse.ArgumentParser(description="Manage Eastwood Global users and roles.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="List all users and their roles.")
    p_create = sub.add_parser("create-superadmin", help="Create or promote a Super Admin account.")
    p_create.add_argument("--name", default="Super Admin")
    p_create.add_argument("--email", required=True)
    p_create.add_argument("--password", required=True)
    p_role = sub.add_parser("set-role", help="Reassign a user's role by email.")
    p_role.add_argument("--email", required=True)
    p_role.add_argument("--role", required=True, choices=ROLES)
    p_pw = sub.add_parser("reset-password", help="Reset a user's password by email.")
    p_pw.add_argument("--email", required=True)
    p_pw.add_argument("--password", required=True)
    args = parser.parse_args()

    from seed import seed
    seed()
    if args.cmd == "list":
        for u in list_users():
            status = "Active" if u["active"] else "Inactive"
            print(f"#{u['id']:>3} | {u['role']:<11} | {status:<8} | {u['email']} | {u['full_name']}")
    elif args.cmd == "create-superadmin":
        existing = next((u for u in list_users() if u["email"].lower() == args.email.lower()), None)
        if existing:
            u = update_user(existing["id"], args.name, args.email, "super_admin", 1, new_password=args.password)
            print(f"Updated Super Admin: {u['email']} (id={u['id']})")
        else:
            u = create_user(args.name, args.email, args.password, role="super_admin", active=1)
            print(f"Created Super Admin: {u['email']} (id={u['id']})")
    elif args.cmd == "set-role":
        existing = next((u for u in list_users() if u["email"].lower() == args.email.lower()), None)
        if not existing:
            raise SystemExit(f"No user found with email {args.email}")
        u = reassign_role(existing["id"], args.role)
        print(f"Updated {u['email']} -> {ROLE_LABELS[u['role']]} ({u['role']})")
    elif args.cmd == "reset-password":
        existing = next((u for u in list_users() if u["email"].lower() == args.email.lower()), None)
        if not existing:
            raise SystemExit(f"No user found with email {args.email}")
        u = update_user(existing["id"], existing["full_name"], existing["email"], existing["role"], existing["active"], new_password=args.password)
        print(f"Password reset for {u['email']}")


if __name__ == "__main__":
    _cli()
