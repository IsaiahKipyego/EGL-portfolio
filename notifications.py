"""Persistent inquiry notifications for dashboard users."""
import html
from contextlib import closing
import sqlite3
import auth

def esc(value):
    return html.escape(str(value or ""), quote=True)

def add_admin(db, inquiry_id, name):
    db.execute("INSERT INTO notification_events(audience,inquiry_id,kind,message) VALUES ('admin',?,'inquiry',?)",
               (inquiry_id, f"New inquiry from {name}"))

def add_reply(db, inquiry_id, user_id, message):
    if user_id:
        db.execute("INSERT INTO notification_events(audience,user_id,inquiry_id,kind,message) VALUES ('user',?,?,'reply',?)",
                   (user_id, inquiry_id, message))

def add_followup(db, inquiry_id, message):
    db.execute("INSERT INTO notification_events(audience,inquiry_id,kind,message) VALUES ('admin',?,'user_reply',?)",
               (inquiry_id, message))

def thread(inquiry_id):
    with auth.connect() as db:
        return [dict(r) for r in db.execute(
            "SELECT kind,message,created_at FROM notification_events WHERE inquiry_id=? AND kind IN ('reply','user_reply') ORDER BY id",
            (inquiry_id,))]

def items(user):
    if not user:
        return []
    admin = int(auth.can_access_section(user, "inquiries"))
    with auth.connect() as db:
        return [dict(r) for r in db.execute("""
            SELECT e.*, CASE WHEN r.notification_id IS NULL THEN 0 ELSE 1 END AS is_read
            FROM notification_events e LEFT JOIN notification_reads r
              ON r.notification_id=e.id AND r.user_id=?
            WHERE (e.audience='user' AND e.user_id=?) OR (e.audience='admin' AND ?=1)
            ORDER BY e.id DESC""", (user["id"], user["id"], admin))]

def unread(user):
    return sum(not r["is_read"] for r in items(user))

def mark_all(user):
    ids = [r["id"] for r in items(user) if not r["is_read"]]
    with auth.connect() as db:
        db.executemany("INSERT OR IGNORE INTO notification_reads(notification_id,user_id) VALUES (?,?)",
                       [(i, user["id"]) for i in ids])

def mark_inquiry_read(db, user, inquiry_id):
    if not user:
        return
    admin = int(auth.can_access_section(user, "inquiries"))
    db.execute("""INSERT OR IGNORE INTO notification_reads(notification_id,user_id)
        SELECT id, ? FROM notification_events WHERE inquiry_id=?
        AND ((audience='user' AND user_id=?) OR (audience='admin' AND ?=1))""",
        (user["id"], inquiry_id, user["id"], admin))

def bell(user):
    if not user:
        return ""
    count = unread(user)
    hidden = " hidden" if not count else ""
    return (f'<a class="notification-bell" href="/notifications" aria-label="Notifications" title="Notifications">'
            '<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9"/><path d="M10 20a2 2 0 0 0 4 0"/></svg>'
            f'<span data-notification-count class="notification-count"{hidden}>{count}</span></a>')


def page(user, csrf):
    entries = items(user)
    cards = []
    for item in entries:
        is_admin = item["audience"] == "admin"
        target = f'/admin/inquiries/{item["inquiry_id"]}' if is_admin else '/account#your-inquiries'
        heading = ("User replied to inquiry" if item["kind"] == "user_reply" else "New inquiry") if is_admin else "Reply to your inquiry"
        state = "Read" if item["is_read"] else "Unread"
        cards.append(f'<article class="card notification-item"><small>{state} · {esc(item["created_at"])} UTC</small>'
                     f'<h3>{heading}</h3><p style="white-space:pre-wrap">{esc(item["message"])}</p>'
                     f'<a class="text-link" href="{target}">View inquiry →</a></article>')
    return ('<section class="section light"><div class="wrap"><h1>Notifications</h1>'
            f'<form method="post" action="/notifications/mark-all"><input type="hidden" name="csrf_token" value="{esc(csrf)}">'
            '<button class="button">Mark all as read</button></form><div class="notification-list">'
            + ("".join(cards) or "<p>No notifications yet.</p>") + '</div></div></section>')
