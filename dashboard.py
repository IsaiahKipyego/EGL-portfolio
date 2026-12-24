"""Local content management and access-control views."""
import html
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from contextlib import contextmanager, closing
from urllib.parse import quote, urlencode
import auth
import notifications
from seed import ROOT
from content import TABLES, SINGLETONS
from section_content import merged_sections, PAGE_BANNERS
from seo import page_settings

IMAGE_FIELDS = {
    "site_settings": {"logo", "favicon", "seo_social_image"},
    "hero_slides": {"image"},
    "services": {"icon"},
    "projects": {"cover"},
    "testimonials": {"avatar"},
    "team": {"photo"},
    "posts": {"cover"},
    "partners": {"logo"},
    "company_profile": {"visual"},
}
LONG_FIELDS = {"summary", "description", "body", "excerpt", "bio", "quote", "message", "highlights",
               "challenge", "solution", "results", "features", "technologies", "gallery",
               "socials", "seo_description", "introduction", "story", "mission", "vision", "values_json"}


def esc(value):
    return html.escape(str(value if value is not None else ""), quote=True)


def csrf_input(csrf_token):
    return f'<input type="hidden" name="csrf_token" value="{esc(csrf_token)}">'


def role_badge(role):
    label = auth.ROLE_LABELS.get(role, str(role).replace("_", " ").title())
    cls = {
        "super_admin": "role-super-admin",
        "admin": "role-admin",
        "editor": "role-editor",
        "user": "role-user",
    }.get(role, "neutral")
    return f'<span class="role-pill {cls}">{esc(label)}</span>'


@contextmanager
def connect():
    with closing(sqlite3.connect(ROOT / "eastwood.db")) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        yield db


def _shell(content, table="", user=None, csrf_token="", notice="", error=""):
    def nav_link(t):
        label = {
            "home_about": "Who we are",
            "company_profile": "About page",
            "navigation_items": "Navigation",
            "posts": "Insights / Articles",
            "users": "Users & Roles",
        }.get(t, t.replace("_", " ").title())
        link = f'<a href="/admin/{t}{"/1" if t in ("home_about", "company_profile") else ""}" {"aria-current=page" if t == table else ""}>{esc(label)}</a>'
        if t == "home_about":
            link += '<a href="/admin/home_about/1#why-eastwood">Why Eastwood</a>'
            link += '<a href="/admin/home_about/1#section-content">Section content</a>'
        if t == "site_settings":
            link += '<a href="/admin/site_settings/1#page-banners">Page banners</a>'
            link += '<a href="/admin/site_settings/1#seo">SEO</a>'
        return link

    nav = f'<a href="/admin" {"aria-current=page" if not table else ""}>Overview</a>'
    groups = [
        ("Website", ("site_settings", "navigation_items", "home_about", "company_profile", "hero_slides")),
        ("Content", ("services", "projects", "stats", "testimonials", "team", "posts", "partners")),
        ("Engagement", ("inquiries",)),
        ("Access", ("users",)),
    ]
    for label, items in groups:
        visible = [t for t in items if not user or auth.can_access_section(user, t)]
        if not visible:
            continue
        nav += (
            f'<details class="nav-group" {"open" if table in visible else ""}>'
            f'<summary>{label}</summary><div>'
            + "".join(nav_link(t) for t in visible)
            + '</div></details>'
        )

    user_card = ""
    if user:
        user_card = f'''<div class="sidebar-user">
        <div class="sidebar-user-meta"><strong>{esc(user["full_name"])}</strong>{role_badge(user["role"])}</div>
        <div class="sidebar-user-actions">
        <a href="/account">My account</a>
        <form method="post" action="/logout">{csrf_input(csrf_token)}<button type="submit" class="sidebar-logout">Sign out</button></form>
        </div></div>'''

    alerts = ""
    if notice:
        alerts += f'<div class="alert alert-success" role="status">{esc(notice)}</div>'
    if error:
        alerts += f'<div class="alert alert-error" role="alert">{esc(error)}</div>'

    with connect() as db:
        settings = dict(db.execute("SELECT * FROM site_settings WHERE id=1").fetchone() or {})
    logo = f'<img class="logo-img" src="{esc(settings["logo"])}" alt="">' if settings.get("logo") else '<span class="brand-mark">E</span>'
    favicon = f'<link rel="icon" href="{esc(settings["favicon"] or "/favicon.ico")}">'
    brand_name = esc(settings.get("name") or "Eastwood Global Ltd.")

    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{brand_name} | CMS</title>{favicon}<link rel="stylesheet" href="/static/site.css"><link rel="stylesheet" href="/static/notifications.css?v=bell-2"></head>
    <body class="dashboard"><aside><a class="brand" href="/admin">{logo}<span>{brand_name}</span></a>
    <p>Content workspace</p>{user_card}<nav>{nav}<a href="/">View website ↗</a></nav></aside>
    <main><header class="cms-topbar"><span>Content workspace</span>{notifications.bell(user)}</header>{alerts}{content}<p id="notice" role="status"></p></main>
    <script src="/static/notifications.js?v=bell-2"></script>
    <script>
    const search=document.querySelector('#search'), filter=document.querySelector('#status-filter'), roleFilter=document.querySelector('#role-filter');
    function filterRows(){{document.querySelectorAll('tbody tr').forEach(r=>{{
      const textMatch = r.textContent.toLowerCase().includes((search?.value || '').toLowerCase());
      const statusMatch = !filter?.value || r.dataset.status === filter.value;
      const roleMatch = !roleFilter?.value || r.dataset.role === roleFilter.value;
      r.hidden = !(textMatch && statusMatch && roleMatch);
    }});}}
    if(filter){{[...new Set(Array.from(document.querySelectorAll('tbody tr')).map(r=>r.dataset.status).filter(Boolean))].sort().forEach(s=>filter.add(new Option(s,s)));}}
    search?.addEventListener('input',filterRows);filter?.addEventListener('change',filterRows);roleFilter?.addEventListener('change',filterRows);
    document.querySelectorAll('[data-image-upload]').forEach(input=>input.addEventListener('change',()=>{{
      const box=input.closest('.image-field'); box.querySelectorAll('.local-preview').forEach(img=>img.remove());
      Array.from(input.files).forEach(file=>{{const img=document.createElement('img');img.className='admin-cover local-preview';img.src=URL.createObjectURL(file);img.alt='Selected image';box.appendChild(img);}});
    }}));
    const projectEditor=document.querySelector('.editor-form:has(.editor-tabs)');
    if(projectEditor){{
      const tabs=[...projectEditor.querySelectorAll('[data-editor-tab]')];
      const panels=[...projectEditor.querySelectorAll('.editor-panel')];
      function activate(i){{
        tabs.forEach((tab,n)=>{{tab.setAttribute('aria-selected',String(n===i));tab.tabIndex=n===i?0:-1;}});
        panels.forEach((panel,n)=>panel.hidden=n!==i);
      }}
      projectEditor.classList.add('project-editor-ready');
      tabs.forEach((tab,i)=>{{
        tab.addEventListener('click',()=>activate(i));
        tab.addEventListener('keydown',event=>{{
          if(event.key==='ArrowRight'||event.key==='ArrowLeft'){{
            event.preventDefault();const n=(i+(event.key==='ArrowRight'?1:-1)+tabs.length)%tabs.length;
            activate(n);tabs[n].focus();
          }}
        }});
      }});
      projectEditor.addEventListener('invalid',event=>{{
        const n=panels.findIndex(panel=>panel.contains(event.target));if(n>=0)activate(n);
      }},true);
      activate(0);
    }}
    </script></body></html>'''


def render_error(title, message, user=None, csrf_token=""):
    content = f'''<div class="card error-card"><span class="eyebrow">Access control</span>
    <h1>{esc(title)}</h1><p>{esc(message)}</p>
    <div class="reply-actions"><a class="button" href="/admin">Back to overview</a>
    <a class="text-link" href="/account">My account →</a></div></div>'''
    return _shell(content, table="", user=user, csrf_token=csrf_token)


def render_users(record_id=None, user=None, csrf_token="", notice="", error=""):
    if record_id is None:
        users = auth.list_users()
        super_count = sum(1 for u in users if u["role"] == "super_admin" and u["active"])
        role_guide = '<div class="role-guide">' + "".join(
            f'<div class="role-guide-item">{role_badge(r)}<span>{esc(auth.ROLE_DESCRIPTIONS[r])}</span></div>'
            for r in auth.ROLES
        ) + '</div>'
        rows_html = ""
        for u in users:
            is_last_super = u["role"] == "super_admin" and u["active"] == 1 and super_count <= 1
            is_self = user and u["id"] == user["id"]
            status = "Active" if u["active"] else "Inactive"
            role_opts = "".join(
                f'<option value="{r}" {"selected" if u["role"] == r else ""}>{esc(auth.ROLE_LABELS[r])}</option>'
                for r in auth.ROLES
            )
            disabled_attr = "disabled" if is_last_super else ""
            reassign_control = f'''<form class="inline-role-form" method="post" action="/admin/users/{u["id"]}/role">
                {csrf_input(csrf_token)}
                <select name="role" aria-label="Role for {esc(u["email"])}" {disabled_attr}>{role_opts}</select>
                <button class="button outline-light btn-sm" type="submit" {disabled_attr}>Assign</button>
            </form>'''
            if is_last_super:
                reassign_control += '<small class="field-hint">Last active Super Admin</small>'
            name_cell = f'<strong>{esc(u["full_name"])}</strong>{" <span class=\"you-pill\">You</span>" if is_self else ""}<div class="cell-sub">{esc(u["email"])}</div>'
            last_login = esc(u.get("last_login_at") or "Never")
            rows_html += (
                f'<tr data-status="{status}" data-role="{esc(u["role"])}">'
                f'<td>{name_cell}</td>'
                f'<td>{role_badge(u["role"])}</td>'
                f'<td>{reassign_control}</td>'
                f'<td><span class="status-pill {status_class(status)}">{status}</span></td>'
                f'<td class="cell-sub">{last_login}</td>'
                f'<td><a class="text-link" href="/admin/users/{u["id"]}">Edit</a></td>'
                f'</tr>'
            )
        role_filter_opts = '<option value="">All roles</option>' + "".join(
            f'<option value="{r}">{esc(auth.ROLE_LABELS[r])}</option>' for r in auth.ROLES
        )
        content = f'''<div class="page-head-row"><div><h1>Users &amp; Roles</h1>
        <p class="page-sub">Manage accounts and reassign roles across Eastwood Global.</p></div>
        <a class="button" href="/admin/users/new">Add user</a></div>
        {role_guide}
        <div class="list-tools"><input id="search" placeholder="Search users by name or email">
        <select id="role-filter" aria-label="Filter by role">{role_filter_opts}</select>
        <select id="status-filter" aria-label="Filter by status"><option value="">All statuses</option></select></div>
        <div class="table-scroll"><table>
        <thead><tr><th>User</th><th>Current role</th><th>Reassign role</th><th>Status</th><th>Last sign-in</th><th>Action</th></tr></thead>
        <tbody>{rows_html}</tbody></table></div>'''
        return _shell(content, table="users", user=user, csrf_token=csrf_token, notice=notice, error=error)

    if record_id == "new":
        role_opts = "".join(
            f'<option value="{r}" {"selected" if r == "user" else ""}>{esc(auth.ROLE_LABELS[r])} — {esc(auth.ROLE_DESCRIPTIONS[r])}</option>'
            for r in auth.ROLES
        )
        content = f'''<div class="editor-heading"><div><a class="text-link" href="/admin/users">← Back to users</a>
        <h1>Add user</h1></div></div>
        <form class="card editor-form" method="post" action="/admin/users/new">
        {csrf_input(csrf_token)}
        <div class="editor-grid">
        <label class="form-field">Full name<input type="text" name="full_name" required maxlength="120" placeholder="Jane Doe"></label>
        <label class="form-field">Email address<input type="email" name="email" required maxlength="254" placeholder="jane@example.com"></label>
        <label class="form-field">Password<input type="password" name="password" required minlength="8" autocomplete="new-password" placeholder="At least 8 characters"></label>
        <label class="form-field">Status<select name="active"><option value="1" selected>Active</option><option value="0">Inactive</option></select></label>
        <label class="form-field field-wide">Role<select name="role">{role_opts}</select></label>
        </div>
        <div class="editor-actions"><a href="/admin/users" class="text-link">Cancel</a><button class="button">Create user</button></div>
        </form>'''
        return _shell(content, table="users", user=user, csrf_token=csrf_token, notice=notice, error=error)

    try:
        uid = int(record_id)
    except ValueError:
        return None
    target = auth.get_user(uid)
    if not target:
        return None
    super_count = auth.active_super_admin_count()
    is_last_super = target["role"] == "super_admin" and target["active"] == 1 and super_count <= 1
    is_self = user and target["id"] == user["id"]
    role_opts = "".join(
        f'<option value="{r}" {"selected" if target["role"] == r else ""}>{esc(auth.ROLE_LABELS[r])} — {esc(auth.ROLE_DESCRIPTIONS[r])}</option>'
        for r in auth.ROLES
    )
    active_opts = (
        f'<option value="1" {"selected" if target["active"] else ""}>Active</option>'
        f'<option value="0" {"selected" if not target["active"] else ""}>Inactive</option>'
    )
    protect_note = (
        '<p class="signup-note">This is the last active Super Admin. Promote another user to Super Admin before demoting, deactivating, or deleting this account.</p>'
        if is_last_super else ""
    )
    delete_form = ""
    if not is_self and not is_last_super:
        delete_form = (
            f'<form method="post" action="/admin/users/{target["id"]}/delete" '
            f'onsubmit="return confirm(\'Delete this user account permanently?\')">'
            f'{csrf_input(csrf_token)}<button class="delete">Delete user</button></form>'
        )
    content = f'''<div class="editor-heading"><div><a class="text-link" href="/admin/users">← Back to users</a>
    <h1>Edit user {role_badge(target["role"])}</h1></div></div>
    {protect_note}
    <form class="card editor-form" method="post" action="/admin/users/{target["id"]}">
    {csrf_input(csrf_token)}
    <div class="editor-grid">
    <label class="form-field">Full name<input type="text" name="full_name" required maxlength="120" value="{esc(target["full_name"])}"></label>
    <label class="form-field">Email address<input type="email" name="email" required maxlength="254" value="{esc(target["email"])}"></label>
    <label class="form-field field-wide">Role<select name="role">{role_opts}</select></label>
    <label class="form-field">Status<select name="active">{active_opts}</select></label>
    <label class="form-field">Reset password (optional)<input type="password" name="new_password" minlength="8" autocomplete="new-password" placeholder="Leave blank to keep current password"></label>
    </div>
    <p class="inquiry-date">Created: {esc(target["created_at"])} · Last sign-in: {esc(target.get("last_login_at") or "Never")}</p>
    <div class="editor-actions"><a href="/admin/users" class="text-link">Cancel</a><button class="button">Save changes</button></div>
    </form>{delete_form}'''
    return _shell(content, table="users", user=user, csrf_token=csrf_token, notice=notice, error=error)


def render(table="", record_id=None, editing=False, user=None, csrf_token="", notice="", error=""):
    if table == "users":
        return render_users(record_id, user=user, csrf_token=csrf_token, notice=notice, error=error)
    with connect() as db:
        if not table:
            kpi_defs = [
                ("Services", "SELECT count(*) FROM services"),
                ("Projects", "SELECT count(*) FROM projects"),
                ("Published posts", "SELECT count(*) FROM posts WHERE published=1"),
                ("New inquiries", "SELECT count(*) FROM inquiries WHERE status='NEW'"),
            ]
            if not user or auth.can_access_section(user, "users"):
                kpi_defs.append(("Users", "SELECT count(*) FROM users"))
            cards = "".join(
                f'<div class="card"><span>{label}</span><h2>{db.execute(sql).fetchone()[0]}</h2></div>'
                for label, sql in kpi_defs
            )
            recent = [dict(r) for r in db.execute("SELECT * FROM inquiries ORDER BY id DESC LIMIT 8")]
            content = '<h1>Overview</h1><div class="dash-kpis">' + cards + '</div><h3>Recent inquiries</h3>' + listing("inquiries", recent)
        elif table in TABLES:
            if record_id is not None:
                if table == "inquiries" and record_id != "new":
                    item = db.execute("SELECT * FROM inquiries WHERE id=?", (record_id,)).fetchone()
                    if not item:
                        return None
                    item = dict(item)
                    notifications.mark_inquiry_read(db, user, record_id)
                    if item["status"] == "NEW":
                        db.execute("UPDATE inquiries SET status='READ',updated_at=CURRENT_TIMESTAMP WHERE id=?", (record_id,))
                        item["status"] = "READ"
                    status = record_status(item)
                    reply = item.get("reply_text") or ""
                    subject = "Re: Your Eastwood Global inquiry"
                    mailto = "mailto:" + quote(item["email"], safe="@") + "?" + urlencode({"subject": subject, "body": reply})
                    send_link = f'<a class="button" href="{esc(mailto)}">Open email draft ↗</a>' if reply else ""
                    conversation = "".join(
                        f'<p style="white-space:pre-wrap"><strong>{"Eastwood" if m["kind"] == "reply" else "Customer"}</strong> · {esc(m["created_at"])} UTC<br>{esc(m["message"])}</p>'
                        for m in notifications.thread(record_id)
                    )
                    content = f'''<div class="inquiry-reader"><a class="text-link" href="/admin/inquiries">← Back to inquiries</a>
                    <h1>Inquiry details</h1><article class="card"><span class="status-pill {status_class(status)}">{esc(status)}</span>
                    <h2>{esc(item["name"])}</h2><p>{esc(item["email"])} {f' · {esc(item["phone"])}' if item["phone"] else ""}</p>
                    <p><strong>Service</strong> · {esc(item["service"] or "General inquiry")}</p>
                    <p class="inquiry-date">{esc(item["created_at"])}</p>
                    <blockquote>{esc(item["message"])}</blockquote>{conversation}</article>
                    <form class="card reply-form" method="post" action="/admin/inquiries/{esc(record_id)}">
                    {csrf_input(csrf_token)}
                    <h3>Reply to inquiry</h3><label>Reply message<textarea name="reply_text" rows="7" required>{esc(reply)}</textarea></label>
                    <div class="reply-actions"><button class="button outline-light">Save reply draft</button>
                    {('<button class="button" name="publish_reply" value="1">Send reply to account</button>' if item.get("user_id") else "")}</div></form>
                    <div class="reply-actions">{send_link}
                    <form method="post" action="/admin/inquiries/{esc(record_id)}">{csrf_input(csrf_token)}<input type="hidden" name="status" value="REPLIED"><button class="button outline-light">Mark replied</button></form>
                    <form method="post" action="/admin/inquiries/{esc(record_id)}">{csrf_input(csrf_token)}<input type="hidden" name="status" value="ARCHIVED"><button class="button outline-light">Archive</button></form></div>
                    <p class="inquiry-date">Account replies appear in the sender’s notifications. For guests, save the draft, open the email client, and mark it replied after sending.</p></div>'''
                elif table == "testimonials" and record_id != "new" and not editing:
                    item = db.execute("SELECT * FROM testimonials WHERE id=?", (record_id,)).fetchone()
                    if not item:
                        return None
                    item = dict(item)
                    avatar = f'<img class="admin-cover" src="{esc(item["avatar"])}" alt="Client avatar">' if item["avatar"] else ""
                    status = record_status(item)
                    next_value = 0 if item["approved"] else 1
                    action = "Unapprove" if item["approved"] else "Approve for public display"
                    content = f'''<div class="review-preview">
                    <a class="text-link" href="/admin/testimonials">← Back to testimonials</a>
                    <h1>Testimonial preview</h1><div class="card">
                    <span class="status-pill {status_class(status)}">{esc(status)}</span>{avatar}
                    <h2>{esc(item["name"])}</h2><p>{esc(item["role"])} · {esc(item["company"])}</p>
                    {rating_display(item["rating"])}
                    <blockquote>{esc(item["quote"])}</blockquote>
                    <a class="text-link" href="/admin/testimonials/{esc(record_id)}/edit">Edit testimonial</a>
                    <form method="post" action="/admin/testimonials/{esc(record_id)}">
                    {csrf_input(csrf_token)}
                    <input type="hidden" name="approved" value="{next_value}">
                    <button class="button">{action}</button></form></div></div>'''
                else:
                    content = None
            else:
                content = None
            if record_id is not None and content is None:
                existing = {} if record_id == "new" else dict(db.execute(f"SELECT * FROM {table} WHERE id=?", (record_id,)).fetchone() or {})
                fields = []
                project_fields = {}
                for col in db.execute(f"PRAGMA table_info({table})"):
                    key = col["name"]
                    if key in ("id", "created_at", "updated_at", "user_id"):
                        continue
                    if table == "home_about" and key in ("why_eyebrow", "why_title", "why_cards_json", "section_content_json"):
                        continue
                    if table == "site_settings" and key in ("seo_pages_json", "seo_base_url", *(v[0] for v in PAGE_BANNERS.values())):
                        continue
                    if table == "testimonials" and key == "approved":
                        continue
                    val = existing.get(key, "")
                    if key in ("active", "published", "approved", "featured", "show_header", "show_footer"):
                        labels = {"active": ("Inactive", "Active"), "published": ("Draft", "Published"),
                                  "approved": ("Pending", "Approved"), "featured": ("No", "Yes"),
                                  "show_header": ("No", "Yes"), "show_footer": ("No", "Yes")}[key]
                        selected = int(val if val != "" else (1 if (table == "navigation_items" and key != "featured") or (table == "posts" and key == "active") else 0))
                        options = "".join(f'<option value="{i}" {"selected" if i == selected else ""}>{label}</option>'
                                          for i, label in enumerate(labels))
                        field = f'<select name="{key}">{options}</select>'
                    elif key in IMAGE_FIELDS.get(table, set()):
                        current = f'<img class="admin-cover" src="{esc(val)}" alt="Current image">' if val and str(val).startswith(("/", "http://", "https://")) else ""
                        field = f'''<div class="image-field"><input type="text" name="{key}" value="{esc(val)}" placeholder="Image URL or uploaded image path">
                        <input type="file" name="upload_{key}" accept="image/png,image/jpeg,image/webp,image/gif,image/x-icon" data-image-upload>
                        {current}<small>Browse to upload, or enter an image URL. Maximum 5 MB.</small></div>'''
                    elif key == "gallery" and table == "projects":
                        field = f'''<div class="image-field"><textarea name="{key}" rows="2">{esc(val)}</textarea>
                        <input type="file" name="upload_gallery" accept="image/png,image/jpeg,image/webp,image/gif" multiple data-image-upload>
                        <small>Browse to append gallery images.</small></div>'''
                    elif key == "rating" and table == "testimonials":
                        options = '<option value="">Select a rating</option>'
                        for n in range(2, 11):
                            rating = n / 2
                            label = f"{rating:g}"
                            options += f'<option value="{label}" {"selected" if val != "" and float(val) == rating else ""}>{label} / 5</option>'
                        field = f'<select name="rating" required>{options}</select>'
                    elif table in ("services", "projects", "posts") and key == "seo_title":
                        field = f'<input type="text" name="{key}" value="{esc(val)}" placeholder="Uses the content title when empty"><small>Suggested length 50–60 characters.</small>'
                    elif table in ("services", "projects", "posts") and key == "seo_description":
                        field = f'<textarea name="{key}" rows="3" placeholder="Uses the summary when empty">{esc(val)}</textarea><small>Suggested length 140–160 characters.</small>'
                    elif table == "posts" and key == "published_at":
                        field = f'<input type="text" value="{esc(publication_time(val)) if val else ""}" placeholder="Set automatically when published" readonly><small>Set automatically when published. Times shown in EAT.</small>'
                    elif key == "delivery_status":
                        options = "".join(f'<option value="{v}" {"selected" if v == (val or "DELIVERED") else ""}>{label}</option>'
                                          for v, label in [("DELIVERED", "Delivered"), ("ONGOING", "Ongoing")])
                        field = f'<select name="{key}">{options}</select>'
                    elif key == "project_url":
                        field = f'<input type="url" name="{key}" value="{esc(val)}" placeholder="https://example.com">'
                    elif col["type"] == "INTEGER":
                        field = f'<input type="number" name="{key}" value="{esc(val if val != "" else 0)}">'
                    elif key not in LONG_FIELDS:
                        required = "required" if key in ("title", "name", "slug", "label", "url") else ""
                        field = f'<input type="text" name="{key}" value="{esc(val)}" {required}>'
                    else:
                        required = "required" if table == "testimonials" and key in ("name", "quote") else ""
                        field = f'<textarea name="{key}" rows="{5 if key in ("body", "description") else 3}" {required}>{esc(val)}</textarea>'
                    wide = " field-wide" if key in LONG_FIELDS else ""
                    field_label = {"seo_base_url": "Public site URL", "seo_social_image": "Default social sharing image",
                                   "seo_title": "Search title", "seo_description": "Meta description"}.get(
                                       key, key.replace("_", " ").title())
                    rendered = f'<label class="form-field{wide}">{esc(field_label)}{field}</label>'
                    fields.append(rendered)
                    project_fields[key] = rendered
                editor_fields = '<div class="editor-grid">' + "".join(fields) + '</div>'
                if table == "site_settings":
                    banners = []
                    for column, label, fallback in PAGE_BANNERS.values():
                        val = existing.get(column) or ""
                        preview = val or fallback
                        banners.append(f'''<label class="form-field">{esc(label)} banner
                        <div class="image-field"><input type="text" name="{column}" value="{esc(val)}" placeholder="Image URL or uploaded image path">
                        <input type="file" name="upload_{column}" accept="image/png,image/jpeg,image/webp,image/gif" data-image-upload>
                        <img class="admin-cover" src="{esc(preview)}" alt="{esc(label)} banner preview">
                        <small>Browse to upload or enter an image URL. Leave blank to use the default.</small></div></label>''')
                    editor_fields += '<section id="page-banners" class="why-editor"><h2>Public page banners</h2><p>Choose a background for each page. Home banners are managed under Hero Slides and About under Company Profile.</p><div class="editor-grid">' + "".join(banners) + '</div></section>'
                    seo_json = json.dumps(page_settings(existing.get("seo_pages_json")), ensure_ascii=False)
                    editor_fields += f'''<section id="seo" class="why-editor">
                    <h2>Page SEO</h2><p>Set the public site URL to generate the sitemap and canonical links. The home page uses the site SEO title and description when its fields are empty.</p>
                    <label class="form-field">Public site URL
                    <input type="url" name="seo_base_url" value="{esc(existing.get("seo_base_url"))}" placeholder="https://egl.eastwoodphoneaccessories.co.ke">
                    <small>Enter the full website address without a trailing slash.</small></label>
                    <div class="why-card-actions"><a class="text-link" href="/sitemap.xml" target="_blank" rel="noopener">View sitemap ↗</a>
                    <a class="text-link" href="/robots.txt" target="_blank" rel="noopener">View crawler file ↗</a></div>
                    <label class="seo-json">Page metadata (JSON)<textarea name="seo_pages_json" rows="8">{esc(seo_json)}</textarea></label>
                    <div class="seo-page-editor"></div></section><script src="/static/seo-editor.js"></script>'''
                if table == "home_about":
                    editor_fields += f'''<section id="why-eastwood" class="why-editor">
                    <h2>Why Eastwood</h2><p>Edit the homepage heading and cards. Cards appear in the order below.</p>
                    <div class="editor-grid">
                    <label class="form-field">Section label<input name="why_eyebrow" value="{esc(existing.get("why_eyebrow"))}"></label>
                    <label class="form-field">Heading<input name="why_title" value="{esc(existing.get("why_title"))}"></label>
                    </div><label class="why-json">Cards (JSON)<textarea name="why_cards_json" rows="5">{esc(existing.get("why_cards_json") or "[]")}</textarea></label>
                    <div class="why-card-editor"></div></section><script src="/static/why-editor.js"></script>'''
                    sections_json = json.dumps(merged_sections(existing.get("section_content_json")), ensure_ascii=False)
                    editor_fields += f'''<section id="section-content" class="why-editor">
                    <h2>Section content</h2><p>Browse by public page to edit headings and descriptions. Article titles, covers and categories are managed under Insights / Articles.</p>
                    <div class="section-page-links"><a class="text-link" href="/admin/posts">Manage articles →</a></div>
                    <label class="section-json">Section data (JSON)<textarea name="section_content_json" rows="8">{esc(sections_json)}</textarea></label>
                    <div class="section-content-editor"></div></section><script src="/static/section-editor.js"></script>'''
                if table == "projects":
                    groups = [
                        ("Details", ("title", "slug", "client", "category", "summary", "project_url", "completed")),
                        ("Case study", ("challenge", "solution", "results", "technologies")),
                        ("Media", ("cover", "gallery")),
                        ("Publishing", ("delivery_status", "featured", "active")),
                    ]
                    used = {key for _, keys in groups for key in keys}
                    extra = tuple(key for key in project_fields if key not in used)
                    groups[-1] = (groups[-1][0], groups[-1][1] + extra)
                    tabs, panels = [], []
                    for i, (label, keys) in enumerate(groups):
                        tabs.append(f'<button type="button" role="tab" id="project-tab-{i}" aria-controls="project-panel-{i}" data-editor-tab="{i}">{label}</button>')
                        panels.append(f'<div class="editor-panel" id="project-panel-{i}" role="tabpanel" aria-labelledby="project-tab-{i}"><div class="editor-grid">' +
                                      "".join(project_fields[key] for key in keys if key in project_fields) + '</div></div>')
                    editor_fields = '<div class="editor-tabs" role="tablist" aria-label="Project sections">' + "".join(tabs) + '</div>' + "".join(panels)
                display_name = {"home_about": "Who we are", "company_profile": "About page"}.get(table, table.replace("_", " "))
                content = f'''<div class="editor-heading"><div><a class="text-link" href="/admin/{table}">← Back to {esc(display_name)}</a>
                <h1>{"Add" if record_id == "new" else "Edit"} {esc(display_name)}</h1></div></div>
                <form class="card editor-form" method="post" enctype="multipart/form-data" action="/admin/{table}/{esc(record_id)}">
                {csrf_input(csrf_token)}
                {editor_fields}
                <div class="editor-actions"><a href="/admin/{table}" class="text-link">Cancel</a><button class="button">Save changes</button></div></form>'''
                if record_id != "new" and table not in SINGLETONS:
                    content += f'<form method="post" action="/admin/{table}/{esc(record_id)}/delete">{csrf_input(csrf_token)}<button class="delete">Delete record</button></form>'
            elif record_id is None:
                items = [dict(r) for r in db.execute(f"SELECT * FROM {table} ORDER BY id DESC")]
                content = f'<h1>{esc(table.replace("_", " ").title())}</h1>'
                if table not in SINGLETONS:
                    content += f'<a class="button" href="/admin/{table}/new">Add record</a>'
                content += listing(table, items)
        else:
            return None
    return _shell(content, table=table, user=user, csrf_token=csrf_token, notice=notice, error=error)


def listing(table, items):
    body = ""
    for item in items:
        name = item.get("title") or item.get("name") or item.get("label") or item.get("email") or str(item["id"])
        status = record_status(item)
        if table == "inquiries":
            action = f'<a class="text-link" href="/admin/inquiries/{item["id"]}">Read / Reply</a>'
        elif table == "testimonials":
            action = f'<a class="text-link" href="/admin/testimonials/{item["id"]}">Preview</a>'
        else:
            action = f'<a class="text-link" href="/admin/{table}/{item["id"]}">Edit</a>'
        posted = f'<td>{esc(publication_time(item.get("published_at")) or "—")}</td>' if table == "posts" else ""
        body += f'<tr data-status="{esc(status)}"><td>{esc(name)}</td><td><span class="status-pill {status_class(status)}">{esc(status)}</span></td>{posted}<td>{action}</td></tr>'
    posted_head = "<th>Published at (EAT)</th>" if table == "posts" else ""
    return '<div class="list-tools"><input id="search" placeholder="Search records"><select id="status-filter"><option value="">All statuses</option></select></div><div class="table-scroll"><table><thead><tr><th>Record</th><th>Status</th>' + posted_head + '<th>Action</th></tr></thead><tbody>' + body + '</tbody></table></div>'


def publication_time(value):
    if not value:
        return ""
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return str(value)
    if len(str(value)) <= 10:
        return parsed.strftime("%d %b %Y") + " (time not recorded)"
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone(timedelta(hours=3))).strftime("%d %b %Y, %H:%M EAT")


def record_status(item):
    if "approved" in item:
        return "Approved" if item["approved"] else "Pending"
    if "published" in item:
        if item["published"] and "active" in item:
            return "Active" if item["active"] else "Inactive"
        return "Published" if item["published"] else "Draft"
    if "active" in item:
        return "Active" if item["active"] else "Inactive"
    if "status" in item:
        return str(item["status"]).title()
    return "Configured"


def rating_display(value):
    if value is None or value == "":
        return '<span class="rating-value">Not rated</span>'
    rating = max(1, min(5, float(value)))
    return f'''<span class="rating-display" aria-label="{rating:g} out of 5 stars">
    <span class="rating-stars" aria-hidden="true"><span style="width:{rating * 20:g}%">★★★★★</span>★★★★★</span>
    <span class="rating-value">{rating:g} / 5</span></span>'''


def status_class(status):
    if status in ("Approved", "Published", "Active", "Replied", "Configured"):
        return "positive"
    if status in ("Pending", "Draft", "New"):
        return "pending"
    return "neutral"


def save(table, record_id, values, delete=False):
    if table not in TABLES:
        raise ValueError("Unknown collection")
    with connect() as db:
        if delete:
            if table in SINGLETONS:
                raise ValueError("Singleton settings cannot be deleted")
            db.execute(f"DELETE FROM {table} WHERE id=?", (record_id,))
            return
        columns = {r["name"]: r["type"] for r in db.execute(f"PRAGMA table_info({table})")
                   if r["name"] not in ("id", "created_at", "updated_at", "user_id")}
        data = {key: float(val) if table == "testimonials" and key == "rating" and val else int(val or 0) if columns[key] == "INTEGER" else val
                for key, val in values.items() if key in columns}
        if table == "posts":
            data.pop("published_at", None)
            if data.get("published") == 1:
                previous = None if record_id == "new" else db.execute(
                    "SELECT published, published_at FROM posts WHERE id=?", (record_id,)
                ).fetchone()
                if not previous or not previous["published"] or not previous["published_at"]:
                    data["published_at"] = db.execute("SELECT CURRENT_TIMESTAMP").fetchone()[0]
        if table == "testimonials":
            if record_id == "new" and not values.get("rating"):
                raise ValueError("A testimonial rating is required.")
            if "rating" in values:
                rating = float(values["rating"])
                if not 1 <= rating <= 5 or rating * 2 != int(rating * 2):
                    raise ValueError("Choose a rating from 1 to 5 in half-star steps.")
                data["rating"] = rating
            if any(key != "approved" for key in data):
                data["approved"] = 0
        if table == "inquiries" and "reply_text" in data:
            data["reply_updated_at"] = db.execute("SELECT CURRENT_TIMESTAMP").fetchone()[0]
        if table == "inquiries" and values.get("publish_reply") == "1":
            reply = (data.get("reply_text") or "").strip()
            if not reply:
                raise ValueError("Enter a reply before sending.")
            inquiry = db.execute("SELECT user_id FROM inquiries WHERE id=?", (record_id,)).fetchone()
            if not inquiry:
                raise ValueError("Inquiry not found.")
            data["status"] = "REPLIED"
            notifications.add_reply(db, record_id, inquiry["user_id"], reply)
        if table == "projects":
            from urllib.parse import urlparse
            url = data.get("project_url", "").strip()
            if url and (urlparse(url).scheme not in ("http", "https") or not urlparse(url).netloc):
                raise ValueError("Project URL must start with http:// or https:// and include a domain.")
            if "project_url" in data:
                data["project_url"] = url
            if data.get("delivery_status", "DELIVERED") not in ("DELIVERED", "ONGOING"):
                raise ValueError("Choose Delivered or Ongoing.")
        if record_id == "new":
            if table in SINGLETONS:
                raise ValueError("Settings already exist")
            db.execute(f'INSERT INTO {table} ({",".join(data)}) VALUES ({",".join("?" for _ in data)})', list(data.values()))
        else:
            assignments = ",".join(f"{key}=?" for key in data)
            db.execute(f"UPDATE {table} SET {assignments},updated_at=CURRENT_TIMESTAMP WHERE id=?", [*data.values(), record_id])
