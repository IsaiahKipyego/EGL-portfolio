import html
import json
import math
import re
import sqlite3
import auth
import dashboard
import notifications
from datetime import date
from contextlib import closing
from email import policy
from email.parser import BytesParser
from uuid import uuid4
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse, unquote, urljoin
from seed import ROOT, seed
from section_content import key_for_title, merged_sections, PAGE_BANNERS
from seo import base_url, page_settings, sitemap_xml, structured_data, search_description


def escape(value):
    return html.escape(str(value or ""), quote=True)


def rows(query, args=()):
    with closing(sqlite3.connect(ROOT / "eastwood.db")) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(query, args)]


def link(url, label, cls=""):
    return f'<a class="{escape(cls)}" href="{escape(url)}">{escape(label)}</a>'


def slug_url(prefix, slug):
    return prefix + quote(str(slug or "").strip(), safe="()")


def parse_tags(raw):
    if not raw:
        return []
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x).strip()]
    text = str(raw).strip()
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        except json.JSONDecodeError:
            pass
    return [part.strip() for part in text.split(",") if part.strip()]


def reading_time(text):
    words = len((text or "").split())
    mins = max(1, math.ceil(words / 180))
    return f"{mins} min read"


def format_date(value):
    if not value:
        return ""
    return str(value).split(" ")[0]


def managed_copy(key):
    raw = rows("SELECT section_content_json FROM home_about WHERE id=1")[0]["section_content_json"]
    return merged_sections(raw)[key]


def section(kicker, title, content, cls="", lead="", action_html=""):
    key = key_for_title(title)
    if key:
        copy = managed_copy(key)
        kicker, title, lead = copy["label"], copy["title"], copy["lead"]
    lead_html = f'<p class="section-lead">{escape(lead)}</p>' if lead else ""
    action_block = f'<div class="section-head-action">{action_html}</div>' if action_html else ""
    head = (
        f'<div class="section-head"><div class="section-head-copy">'
        f'<span class="eyebrow">{escape(kicker)}</span><h2>{escape(title)}</h2>{lead_html}</div>'
        f'{action_block}</div>'
    )
    return f'<section class="section {cls}"><div class="wrap">{head}{content}</div></section>'


def page_hero(eyebrow, title, subtitle, actions_html="", cls="", cover=""):
    key = key_for_title(title)
    if key:
        copy = managed_copy(key)
        eyebrow, title, subtitle = copy["label"], copy["title"], copy["lead"]
    actions_block = f'<div class="actions">{actions_html}</div>' if actions_html else ""
    if key in PAGE_BANNERS and not cover:
        column, label, fallback = PAGE_BANNERS[key]
        settings = rows("SELECT * FROM site_settings WHERE id=1")[0]
        banner = settings.get(column) or fallback
        return (
            f'<section class="page-hero page-banner {cls}" style="position:relative;overflow:hidden;isolation:isolate;display:flex;align-items:center;min-height:clamp(320px,38vw,520px);background:#001d3d">'
            f'<img src="{escape(banner)}" alt="" fetchpriority="high" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:center;z-index:0">'
            f'<div aria-hidden="true" style="position:absolute;inset:0;z-index:1;pointer-events:none;background:linear-gradient(90deg,rgba(0,8,20,.88),rgba(0,20,42,.48))"></div>'
            f'<div class="wrap page-hero-inner" style="position:relative;z-index:2">'
            f'<span class="badge"><i></i>{escape(eyebrow)}</span><h1>{escape(title)}</h1><p>{escape(subtitle)}</p>{actions_block}</div></section>'
        )
    if cover:
        return (
            f'<section class="article-banner" style="position:relative;overflow:hidden;isolation:isolate;display:flex;align-items:center;min-height:clamp(320px,38vw,520px);background:#001d3d">'
            f'<img src="{escape(cover)}" alt="" fetchpriority="high" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:center;z-index:0">'
            f'<div aria-hidden="true" style="position:absolute;inset:0;z-index:1;pointer-events:none;background:linear-gradient(90deg,rgba(0,8,20,.86),rgba(0,20,42,.42))"></div>'
            f'<div class="wrap article-banner-content" style="position:relative;z-index:2;display:block;padding-block:48px;color:white">'
            f'<span class="badge"><i></i>{escape(eyebrow)}</span>'
            f'<h1 style="color:#fff;font-size:clamp(34px,4.4vw,64px);line-height:1.12;max-width:900px;margin:16px 0 14px">{escape(title)}</h1>'
            f'<p style="color:#e1eaf5;margin:0">{escape(subtitle)}</p></div></section>'
        )
    return (
        f'<section class="page-hero {cls}"><div class="page-hero-grid-bg" aria-hidden="true"></div>'
        f'<div class="wrap page-hero-inner"><span class="badge"><i></i>{escape(eyebrow)}</span>'
        f'<h1>{escape(title)}</h1><p>{escape(subtitle)}</p>'
        f'{actions_block}</div></section>'
    )


SVG_ICONS = {
    "code": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>',
    "cloud": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z"/></svg>',
    "compass": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg>',
    "pen": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z"/></svg>',
    "layers": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>',
    "chart": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>',
    "shield": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>',
    "bolt": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>',
    "target": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>',
    "users": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    "mail": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/></svg>',
    "phone": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.127.96.361 1.903.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.907.339 1.85.573 2.81.7A2 2 0 0 1 22 16.92z"/></svg>',
    "pin": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/></svg>',
    "clock": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
    "check": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>',
    "globe": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>',
    "database": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/><path d="M3 12c0 1.66 4 3 9 3s9-1.34 9-3"/></svg>',
    "plug": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22v-5"/><path d="M9 8V2"/><path d="M15 8V2"/><path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z"/></svg>',
}

DEFAULT_FAVICON_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    b'<rect width="64" height="64" rx="12" fill="#000814"/>'
    b'<path d="M14 12h36v10H26v6h20v9H26v7h24v10H14z" fill="#ffd60a"/></svg>'
)


def svg_icon(name, cls="icon"):
    return f'<span class="{escape(cls)}" aria-hidden="true">{SVG_ICONS.get(name, SVG_ICONS["layers"])}</span>'


def service_icon(icon):
    if icon and icon.startswith(("/", "http://", "https://")):
        return f'<span class="icon"><img src="{escape(icon)}" alt=""></span>'
    return svg_icon(icon or "layers", "icon")


def service_cards(items, show_features=False):
    cards = ""
    for s in items:
        feats = parse_tags(s.get("features"))
        feat_html = ""
        if show_features and feats:
            feat_html = '<ul class="feature-list">' + "".join(
                f'<li>{svg_icon("check", "check-icon")}<span>{escape(f)}</span></li>' for f in feats
            ) + '</ul>'
        elif feats:
            feat_html = '<div class="tag-row">' + "".join(
                f'<span class="tag">{escape(f)}</span>' for f in feats[:3]
            ) + '</div>'
        cards += (
            f'<article class="card service reveal">{service_icon(s["icon"])}'
            f'<h3>{escape(s["title"])}</h3><p>{escape(s["summary"])}</p>{feat_html}'
            f'<div class="card-foot">{link(slug_url("/services/", s["slug"]), "Explore " + s["title"] + " →", "text-link")}</div></article>'
        )
    return '<div class="grid">' + cards + '</div>'


def portrait(url, name):
    return f'<img class="portrait" src="{escape(url)}" alt="{escape(name)}">' if url else ""


def partner_mark(partner):
    if partner.get("logo"):
        inner = f'<img class="partner-logo" src="{escape(partner["logo"])}" alt="{escape(partner["name"])}">'
    else:
        inner = f'<span class="partner-text">{escape(partner["name"])}</span>'
    url = (partner.get("website") or "").strip()
    if url.startswith(("http://", "https://")):
        return f'<a class="partner-item" href="{escape(url)}" target="_blank" rel="noopener" title="{escape(partner["name"])}">{inner}</a>'
    return f'<div class="partner-item">{inner}</div>'


def process_section(cls="dark"):
    steps = [item for item in managed_copy("process")["cards"]
             if isinstance(item, dict) and item.get("active", True)]
    cards = "".join(
        f'<article class="process-step reveal"><span class="step-num">{i:02}</span><h3>{escape(item.get("title"))}</h3><p>{escape(item.get("description"))}</p></article>'
        for i, item in enumerate(steps, 1)
    )
    return section(
        "How we work",
        "From idea to production software",
        f'<div class="process-grid">{cards}</div>',
        cls,
        lead="A disciplined, transparent delivery process built for modern software and consultancy engagements.",
    )


def capabilities_section():
    caps = managed_copy("capabilities")["cards"]
    cards = "".join(
        f'<article class="capability-card reveal">{svg_icon(item.get("icon") or "layers", "cap-icon")}<div><h3>{escape(item.get("title"))}</h3><p>{escape(item.get("description"))}</p></div></article>'
        for item in caps if isinstance(item, dict) and item.get("active", True)
    )
    return section(
        "Technical capabilities",
        "Built across the modern stack",
        f'<div class="capability-grid">{cards}</div>',
        "light",
    )


def public_stats():
    stats = rows("SELECT * FROM stats WHERE active=1 ORDER BY sort_order,id")
    member_count = rows("SELECT COUNT(*) AS total FROM users WHERE role='user'")[0]["total"]
    for stat in stats:
        if (stat["label"] or "").strip().casefold() == "client partnerships":
            stat["value"] += member_count
    return stats


def stats_band(stats):
    if not stats:
        return ""
    items = "".join(
        f'<div class="stat-item"><div class="stat-number"><strong data-value="{p["value"]}">{p["value"]}</strong><b>{escape(p["suffix"])}</b></div><p>{escape(p["label"])}</p></div>'
        for p in stats
    )
    return f'<div class="stats-grid">{items}</div>'


def cta_band(title="Let’s build what’s next.", subtitle="Tell us about your project, product roadmap, or technical challenge. We’ll respond with practical next steps."):
    label = "Start a project"
    key = key_for_title(title)
    if key:
        copy = managed_copy(key)
        label, title, subtitle = copy["label"], copy["title"], copy["lead"]
    return (
        f'<section class="cta"><div class="wrap cta-inner">'
        f'<div><span class="eyebrow cta-eyebrow">{escape(label)}</span><h2>{escape(title)}</h2><p>{escape(subtitle)}</p></div>'
        f'<div class="cta-actions">{link("/contact", "Get a Quote ↗", "button")}{link("/portfolio", "View Portfolio", "button outline")}</div>'
        f'</div></section>'
    )


def testimonial_section():
    quotes = rows("SELECT * FROM testimonials WHERE approved=1 ORDER BY featured DESC,id")
    cards = ""
    for quote_item in quotes:
        avatar = portrait(quote_item.get("avatar"), quote_item["name"])
        if not avatar:
            avatar = f'<span class="quote-initial">{escape((quote_item["name"] or "?")[0].upper())}</span>'
        cards += f'''<article class="quote-card reveal"><div class="quote-content">
        <div class="quote-top">{dashboard.rating_display(quote_item["rating"])}<span class="quote-mark" aria-hidden="true">“</span></div>
        <blockquote>{escape(quote_item["quote"])}</blockquote>
        <div class="quote-person">{avatar}<div><strong>{escape(quote_item["name"])}</strong>
        <span>{escape(quote_item["role"])} · {escape(quote_item["company"])}</span></div></div></div></article>'''
    feedback = '<div class="feedback-invite"><p>Have you worked with us? We would love to hear your experience.</p>' + link("/feedback", "Share feedback →", "button") + '</div>'
    if len(quotes) <= 3:
        grid_cls = f"quote-grid quote-count-{len(quotes)}"
        content = f'<div class="{grid_cls}">{cards}</div>' if cards else ""
    else:
        controls = '<div class="quote-controls"><button data-quote-prev aria-label="Previous testimonial">←</button><span data-quote-count></span><button data-quote-next aria-label="Next testimonial">→</button></div>'
        content = '<div class="testimonial-carousel"><div class="quote-track">' + cards + '</div>' + controls + '</div>'
    return section("Client voices", "What our clients say", content + feedback, "testimonial-section").replace(
        "<section ", '<section id="client-voices" ', 1)


def feedback_form(csrf_token, error="", values=None):
    values = values or {}
    options = "".join(f'<option value="{n}" {"selected" if str(n) == values.get("rating") else ""}>{n} / 5</option>' for n in range(1, 6))
    return section("Client voices", "Share your feedback", f'''<form class="card inquiry-form feedback-form" method="post" action="/contact">
    <input type="hidden" name="csrf_token" value="{escape(csrf_token)}"><input type="hidden" name="kind" value="feedback">
    {f'<p class="inquiry-wide" role="alert">{escape(error)}</p>' if error else ""}
    <label>Name<input name="name" required maxlength="120" value="{escape(values.get("name", ""))}"></label>
    <label>Company<input name="company" maxlength="120" value="{escape(values.get("company", ""))}"></label>
    <label>Role<input name="role" maxlength="120" value="{escape(values.get("role", ""))}"></label>
    <label>Rating<select name="rating" required><option value="">Select a rating</option>{options}</select></label>
    <label class="inquiry-wide">Your feedback<textarea name="message" required maxlength="3000" rows="5">{escape(values.get("message", ""))}</textarea></label>
    <div class="inquiry-wide"><p>Feedback is reviewed before publication.</p><button class="button">Submit feedback</button></div>
    </form>''', "light")


def post_cover(post):
    if post.get("cover"):
        return f'<div class="post-cover-wrap"><img class="post-cover" src="{escape(post["cover"])}" alt="{escape(post["title"])}" loading="lazy"></div>'
    return (
        f'<div class="post-cover-wrap post-cover-placeholder" aria-hidden="true">'
        f'<span class="post-cover-cat">{escape(post.get("category") or "Insights")}</span>'
        f'<span class="post-cover-glyph">◈</span></div>'
    )


def post_cards(items):
    cards = ""
    for p in items:
        date_str = format_date(p.get("published_at"))
        rt = reading_time(p.get("body") or p.get("excerpt") or "")
        meta = " · ".join(x for x in (date_str, rt) if x)
        meta_html = f'<span class="meta-dot">{escape(meta)}</span>' if meta else ""
        cards += (
            f'<article class="card post-card reveal" data-category="{escape(p.get("category") or "")}">'
            f'<a href="{escape(slug_url("/blog/", p["slug"]))}" class="post-card-media">{post_cover(p)}</a>'
            f'<div class="post-card-body"><div class="card-meta-row"><span class="eyebrow">{escape(p.get("category") or "Insights")}</span>'
            f'{meta_html}</div>'
            f'<h3>{escape(p["title"])}</h3><p>{escape(p.get("excerpt") or "")}</p>'
            f'<div class="card-foot">{link(slug_url("/blog/", p["slug"]), "Read " + p["title"] + " →", "text-link")}</div></div></article>'
        )
    return '<div class="grid">' + cards + '</div>'


def project_preview(project):
    cover = project.get("cover") or "/static/architecture.svg"
    url = (project.get("project_url") or "").strip()
    bar_label = urlparse(url).netloc if url.startswith(("http://", "https://")) else (project.get("client") or "Case study")
    return (
        f'<div class="site-preview"><div class="preview-bar"><span class="preview-dots"><i></i><i></i><i></i></span>'
        f'<span class="preview-url">{escape(bar_label)}</span></div>'
        f'<a class="screenshot-frame" href="{escape(slug_url("/portfolio/", project["slug"]))}">'
        f'<img src="{escape(cover)}" alt="{escape(project["title"])} preview" loading="lazy"></a></div>'
    )


def project_external_link(project, cls="text-link external-project"):
    url = (project.get("project_url") or "").strip()
    if url.startswith(("https://", "http://")):
        return f'<a class="{escape(cls)}" href="{escape(url)}" target="_blank" rel="noopener">Visit website ↗</a>'
    return ""


def project_gallery(project):
    try:
        images = json.loads(project.get("gallery") or "[]")
    except (TypeError, json.JSONDecodeError):
        return ""
    if not isinstance(images, list):
        return ""
    valid = [u for u in images if isinstance(u, str) and u.startswith(("/", "http://", "https://"))]
    if not valid:
        return ""
    items = "".join(
        f'<button type="button" class="gallery-thumb" data-lightbox-src="{escape(url)}" aria-label="Enlarge project screenshot {i + 1}">'
        f'<img src="{escape(url)}" alt="{escape(project["title"])} gallery image {i + 1}" loading="lazy"></button>'
        for i, url in enumerate(valid)
    )
    return f'<div class="case-gallery"><h3>Gallery</h3><div class="project-gallery">{items}</div></div>'


def project_cards(items, featured=False):
    cards = ""
    for p in items:
        status_raw = (p.get("delivery_status") or "DELIVERED").upper()
        status_cls = "status-delivered" if status_raw == "DELIVERED" else "status-ongoing"
        status_label = status_raw.title()
        tags = parse_tags(p.get("technologies"))
        tag_html = ('<div class="tag-row">' + "".join(f'<span class="tag">{escape(t)}</span>' for t in tags[:3]) + '</div>') if tags else ""
        summary = p.get("summary") or f'Delivered for {p.get("client") or "our client"} in {p.get("category") or "software engineering"}.'
        client_html = f'<p class="project-client">Client: <strong>{escape(p["client"])}</strong></p>' if p.get("client") else ""
        cards += (
            f'<article class="card project reveal" data-category="{escape(p.get("category") or "")}" '
            f'data-search="{escape((p.get("title", "") + " " + (p.get("client") or "") + " " + (p.get("category") or "") + " " + " ".join(tags)).lower())}">'
            f'{project_preview(p)}'
            f'<div class="card-inner">'
            f'<div class="card-meta-row"><span class="eyebrow">{escape(p.get("category") or "Project")}</span>'
            f'<span class="project-pill {status_cls}">{escape(status_label)}</span></div>'
            f'<h3>{escape(p["title"])}</h3>'
            f'{client_html}'
            f'<p>{escape(summary)}</p>{tag_html}'
            f'<div class="card-foot project-links">{link(slug_url("/portfolio/", p["slug"]), "View " + p["title"] + " case study →", "text-link")}'
            f'{project_external_link(p)}</div></div></article>'
        )
    if featured:
        controls = (
            '<div class="project-controls">'
            '<button type="button" data-project-pause aria-label="Pause automatic project scrolling">Ⅱ</button>'
            '</div>'
        ) if len(items) > 1 else ""
        return '<div class="featured-projects"><div class="project-track" tabindex="0" aria-label="Featured projects">' + cards + '</div>' + controls + '</div>'
    return '<div class="grid portfolio-grid">' + cards + '</div>'


def save_image(part):
    data = part.get_payload(decode=True) or b""
    if not data:
        return None
    if len(data) > 5 * 1024 * 1024:
        raise ValueError("Each image must be at most 5 MB.")
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        extension = ".png"
    elif data.startswith(b"\xff\xd8\xff"):
        extension = ".jpg"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        extension = ".webp"
    elif data.startswith((b"GIF87a", b"GIF89a")):
        extension = ".gif"
    elif data.startswith(b"\x00\x00\x01\x00"):
        extension = ".ico"
    else:
        raise ValueError("Choose a PNG, JPEG, WebP, GIF or ICO image.")
    folder = ROOT / "static" / "media"
    folder.mkdir(parents=True, exist_ok=True)
    name = uuid4().hex + extension
    (folder / name).write_bytes(data)
    return "/static/media/" + name


def form_values(headers, body):
    content_type = headers.get("Content-Type", "")
    if content_type.startswith("multipart/form-data"):
        message = BytesParser(policy=policy.default).parsebytes(
            b"Content-Type: " + content_type.encode("ascii") + b"\r\nMIME-Version: 1.0\r\n\r\n" + body)
        values = {}
        uploads = {}
        for part in message.iter_parts():
            name = part.get_param("name", header="content-disposition")
            if name and (name.startswith("upload_") or name == "screenshot") and part.get_filename():
                image = save_image(part)
                if image:
                    key = "cover" if name == "screenshot" else name.removeprefix("upload_")
                    uploads.setdefault(key, []).append(image)
            elif name and part.get_filename() is None:
                values[name] = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8")
        for key, images in uploads.items():
            if key == "gallery":
                try:
                    gallery = json.loads(values.get("gallery") or "[]")
                except json.JSONDecodeError:
                    raise ValueError("Gallery must be a JSON list of image URLs.")
                if not isinstance(gallery, list):
                    raise ValueError("Gallery must be a JSON list of image URLs.")
                values[key] = json.dumps(gallery + images)
            else:
                values[key] = images[-1]
        return values
    return {k: v[0] for k, v in parse_qs(body.decode("utf-8"), keep_blank_values=True).items()}


def _auth_actions(path, user, csrf_token):
    if user:
        items = [link("/account", "Account", "nav-auth-link" + (" current" if path == "/account" else ""))]
        if auth.can_access_dashboard(user):
            items.append(link("/admin", "Dashboard", "nav-auth-link"))
        items.append(
            f'<form class="nav-logout-form" method="post" action="/logout">'
            f'<input type="hidden" name="csrf_token" value="{escape(csrf_token)}">'
            f'<button class="nav-logout" type="submit">Sign out</button></form>'
        )
        return "".join(items)
    return (
        link("/login", "Sign in", "nav-auth-link" + (" current" if path == "/login" else ""))
        + link("/signup", "Sign up", "nav-auth-link" + (" current" if path == "/signup" else ""))
    )


def page_metadata(settings, path, explicit_title=None):
    pages = page_settings(settings.get("seo_pages_json"))
    title = explicit_title or settings.get("seo_title") or settings["name"]
    description = settings.get("seo_description") or ""
    image = settings.get("seo_social_image") or ""
    public = path in pages
    if path in pages:
        title = explicit_title or pages[path]["title"] or title
        description = pages[path]["description"] or description
    else:
        for prefix, table, condition in (("/services/", "services", "active=1"),
                                          ("/portfolio/", "projects", "active=1"),
                                          ("/blog/", "posts", "published=1 AND active=1")):
            if path.startswith(prefix):
                items = rows(f"SELECT * FROM {table} WHERE slug=? AND {condition}", (path[len(prefix):],))
                if items:
                    item = items[0]
                    public = True
                    title = explicit_title or item.get("seo_title") or f'{item["title"]} | {settings["name"]}'
                    description = (item.get("seo_description") or item.get("summary") or item.get("excerpt")
                                   or item.get("description") or description)
                    image = item.get("cover") or image
                break
    base = base_url(settings.get("seo_base_url"))
    canonical = base + quote(path.rstrip(), safe="/()") if base and public else ""
    if image and base:
        image = urljoin(base + "/", image)
    elif image and not image.startswith(("https://", "http://")):
        image = ""
    return title, search_description(description), canonical, image


def partner_strip():
    partners = rows("SELECT * FROM partners WHERE active=1 ORDER BY sort_order,id")
    marks = "".join(partner_mark(p) for p in partners)
    strip = f'''<div class="partners"><div class="wrap"><span class="eyebrow">Trusted by</span>
    <div class="partner-window"><div class="partner-track">
    <div class="partner-group">{marks}</div><div class="partner-group" aria-hidden="true">{marks}</div>
    </div></div></div></div>''' if partners else ""

    return strip


def layout(body, path, title=None, user=None, csrf_token=""):
    if path in ("/", "/about", "/services", "/portfolio", "/blog", "/contact"):
        before, boundary, after = body.partition("</section>")
        if boundary:
            body = before + boundary + partner_strip() + after
    s = rows("SELECT * FROM site_settings WHERE id=1")[0]
    chat_profile = dict(user) if user else {}
    navigation = rows("SELECT * FROM navigation_items WHERE active=1 ORDER BY sort_order,id")
    services_nav = rows("SELECT title, slug FROM services WHERE active=1 ORDER BY sort_order,id LIMIT 6")
    nav_links = "".join(link(item["url"], item["label"], "current" if path == item["url"] else "")
                        for item in navigation if item["show_header"])
    auth_links = _auth_actions(path, user, csrf_token)
    footer_nav = "".join(link(item["url"], item["label"]) for item in navigation if item["show_footer"])
    footer_services = "".join(link(slug_url("/services/", sv["slug"]), sv["title"]) for sv in services_nav)
    logo = f'<img class="logo-img" src="{escape(s["logo"])}" alt="">' if s["logo"] else '<span class="brand-mark">E</span>'
    favicon_href = s["favicon"] or "/favicon.ico"
    colors = ";".join(f'--{key}:{s[col]}' for key, col in
                      [("gold", "primary_color"), ("navy", "dark_color"), ("blue", "secondary_color"), ("amber", "amber_color")])
    meta_title, description, canonical, social_image = page_metadata(s, path, title)
    canonical_html = f'<link rel="canonical" href="{escape(canonical)}"><meta property="og:url" content="{escape(canonical)}">' if canonical else ""
    image_html = (f'<meta property="og:image" content="{escape(social_image)}">'
                  f'<meta name="twitter:image" content="{escape(social_image)}">' if social_image else "")
    og_type = "article" if canonical and path.startswith("/blog/") else "website"
    article = None
    if canonical and path.startswith("/blog/"):
        found = rows("SELECT title,author,published_at,updated_at FROM posts WHERE slug=? AND published=1 AND active=1", (path[len("/blog/"):],))
        article = found[0] if found else None
    schema_html = structured_data(s, canonical, meta_title, description, social_image, article)
    robots_html = '<meta name="robots" content="noindex">' if title or path in ("/login", "/signup", "/account") else ""
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{escape(meta_title)}</title><meta name="description" content="{escape(description)}">
    {canonical_html}<meta property="og:type" content="{og_type}"><meta property="og:site_name" content="{escape(s["name"])}"><meta property="og:title" content="{escape(meta_title)}">
    <meta property="og:description" content="{escape(description)}">{image_html}
    <meta name="twitter:card" content="{ 'summary_large_image' if social_image else 'summary' }">
    <meta name="twitter:title" content="{escape(meta_title)}"><meta name="twitter:description" content="{escape(description)}">
    {robots_html}{schema_html}
    <link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap">
    <link rel="stylesheet" href="/static/site.css?v=article-paragraphs-5"><link rel="stylesheet" href="/static/accessibility.css"><link rel="stylesheet" href="/static/inquiry-chat.css"><link rel="stylesheet" href="/static/notifications.css?v=bell-2"><style>:root{{{colors}}}</style>
    <link rel="icon" href="{escape(favicon_href)}"></head><body>
    <div class="topbar"><div class="wrap"><span>{escape(s["email"])} · {escape(s["phone"])}</span><span>{escape(s["address"])} · {escape(s["hours"])}</span></div></div>
    <header class="site-header"><div class="wrap header-inner"><a class="brand" href="/">{logo}<span>{escape(s["name"])}</span></a>
    <button class="menu-toggle" aria-label="Toggle menu" aria-expanded="false" aria-controls="main-nav">☰</button>
    <nav id="main-nav" class="main-nav"><div class="nav-primary">{nav_links}</div>
    <div class="nav-actions"><div class="nav-auth">{auth_links}</div>{link("/contact", "Get a Quote ↗", "button header-cta")}</div></nav></div></header>
    <main>{body}</main>
    <footer class="site-footer"><div class="wrap footer-grid">
      <div class="footer-brand"><a class="brand" href="/">{logo}<span>{escape(s["name"])}</span></a>
        <p>{escape(s["tagline"])}</p>
        <div class="footer-contact-list"><span>{escape(s["email"])}</span><span>{escape(s["phone"])}</span><span>{escape(s["address"])}</span></div></div>
      <div><h3>{escape(s["footer_heading"])}</h3><div class="footer-links">{footer_nav}</div></div>
      <div><h3>Services</h3><div class="footer-links">{footer_services}</div></div>
      <div class="footer-cta-col"><h3>Start a conversation</h3><p>Need custom software, cloud architecture, or technical advisory?</p>{link("/contact", "Request a Quote ↗", "button")}</div>
    </div>
    <div class="wrap copyright"><span>© {date.today().year} {escape(s["name"])}. All rights reserved.</span><span>Software Engineering · Cloud · IT Consultancy</span></div></footer>
    <div class="lightbox" id="gallery-lightbox" hidden role="dialog" aria-modal="true" aria-label="Image preview">
      <button type="button" class="lightbox-close" aria-label="Close image preview">×</button>
      <img src="" alt="Enlarged project screenshot"></div>
    <template id="chat-services" data-name="{escape(chat_profile.get("full_name", ""))}" data-email="{escape(chat_profile.get("email", ""))}"><option value="">General inquiry</option>{''.join(f'<option value="{escape(t["title"])}">{escape(t["title"])}</option>' for t in services_nav)}</template>
    <script src="/static/notifications.js?v=bell-2"></script><script src="/static/accessibility.js"></script><script src="/static/site.js"></script><script src="/static/inquiry-chat.js"></script></body></html>'''


def home():
    slides = rows("SELECT * FROM hero_slides WHERE active=1 ORDER BY sort_order,id")
    hero = '<section class="hero">'
    for i, s in enumerate(slides):
        hero += f'''<div class="slide {"active" if i == 0 else ""}">
        <img class="hero-background" src="{escape(s["image"])}" alt="" {"fetchpriority='high'" if i == 0 else ""}>
        <div class="wrap hero-content"><div class="hero-copy"><span class="badge"><i></i>{escape(s["badge"])}</span>
        <h1>{escape(s["title"])}</h1><p>{escape(s["subtitle"])}</p><div class="actions">
        {link(s["primary_link"], s["primary_label"] + " ↗", "button")}{link(s["secondary_link"], s["secondary_label"], "button outline")}</div></div></div></div>'''
    if len(slides) > 1:
        dots = "".join(f'<button type="button" class="slide-dot{" active" if i == 0 else ""}" data-slide-to="{i}" aria-label="Go to slide {i + 1}"></button>' for i in range(len(slides)))
        hero += f'<div class="slide-controls"><button type="button" data-prev aria-label="Previous slide">←</button><div class="slide-dots">{dots}</div><span data-count></span><button type="button" data-next aria-label="Next slide">→</button><button type="button" data-pause aria-label="Pause automatic slides">Ⅱ</button></div>'
    hero += '</section>'


    stats = public_stats()
    about_content = rows("SELECT * FROM home_about WHERE id=1")[0]
    highlights = "".join(f'<li>{escape(line.strip())}</li>' for line in (about_content["highlights"] or "").splitlines() if line.strip())
    stat_cards = "".join(
        f'<div class="who-stat"><div><strong data-value="{p["value"]}">{p["value"]}</strong><b>{escape(p["suffix"])}</b></div><p>{escape(p["label"])}</p></div>'
        for p in stats)
    about = f'''<section id="who-we-are" class="section who-section"><div class="wrap who-grid">
    <div class="who-copy"><span class="eyebrow">{escape(about_content["eyebrow"])}</span>
    <h2>{escape(about_content["title"])}</h2><p class="lead">{escape(about_content["description"])}</p>
    <ul class="who-highlights">{highlights}</ul>
    {link(about_content["button_url"], about_content["button_label"], "button who-button")}</div>
    <div class="who-stats">{stat_cards}</div></div></section>'''

    services = section(
        "What we do",
        "Core Services",
        service_cards(rows("SELECT * FROM services WHERE active=1 ORDER BY sort_order,id")),
        "light",
        lead="End-to-end engineering, design, and advisory tailored to ambitious teams.",
        action_html=link("/services", "View all services →", "text-link"),
    )

    process = process_section("dark")
    capabilities = capabilities_section()

    projects = section(
        "Our work",
        "Featured Projects",
        project_cards(rows("SELECT * FROM projects WHERE active=1 AND featured=1 ORDER BY id"), featured=True),
        "",
        lead="Selected software platforms, retail systems, and digital solutions delivered for clients.",
        action_html=link("/portfolio", "Explore full portfolio →", "text-link"),
    )

    try:
        why_items = json.loads(about_content["why_cards_json"] or "[]")
    except (TypeError, json.JSONDecodeError):
        why_items = []
    if not isinstance(why_items, list):
        why_items = []
    why = section(
        about_content["why_eyebrow"],
        about_content["why_title"],
        '<div class="why-grid">' + "".join(
            f'<article class="card dark-card reveal">{svg_icon(item.get("icon", "target"), "icon dark-icon")}<h3>{escape(item.get("title"))}</h3><p>{escape(item.get("description"))}</p></article>'
            for item in why_items if isinstance(item, dict) and item.get("active", True)
        ) + '</div>',
        "dark-alt",
    )

    testimonials = testimonial_section()
    insights = section(
        "From the journal",
        "Latest Insights",
        post_cards(rows("SELECT * FROM posts WHERE published=1 AND active=1 ORDER BY published_at DESC,id DESC LIMIT 3")),
        "light",
        lead="Practical notes on software delivery, cloud architecture, product design, and data.",
        action_html=link("/blog", "All articles →", "text-link"),
    )
    return hero + about + services + process + capabilities + projects + why + testimonials + insights + cta_band()


def render_signup(csrf_token, error="", full_name="", email="", next_url=""):
    error_html = f'<div class="alert alert-error" role="alert">{escape(error)}</div>' if error else ""
    next_input = f'<input type="hidden" name="next" value="{escape(next_url)}">' if next_url else ""
    return f'''<section class="signup-section"><div class="wrap signup-layout">
    <div class="signup-intro"><span class="badge"><i></i>Eastwood Global</span>
    <h1>Create your account</h1><p>Join the Eastwood Global website to keep your inquiries and account details in one place.</p></div>
    <div class="signup-card"><h2>Sign up</h2><p>Enter your details below.</p>{error_html}
    <form class="signup-fields" method="post" action="/signup">
    <input type="hidden" name="csrf_token" value="{escape(csrf_token)}">{next_input}
    <label>Full name<input type="text" name="full_name" required maxlength="120" autocomplete="name" value="{escape(full_name)}" placeholder="Your full name"></label>
    <label>Email address<input type="email" name="email" required maxlength="254" autocomplete="email" value="{escape(email)}" placeholder="you@example.com"></label>
    <label>Password<input type="password" name="password" required minlength="8" autocomplete="new-password" placeholder="At least 8 characters"></label>
    <label>Confirm password<input type="password" name="confirm_password" required minlength="8" autocomplete="new-password" placeholder="Enter your password again"></label>
    <button class="button" type="submit">Create account</button>
    <p class="signup-note">New accounts are created as Member accounts. A Super Admin can assign elevated roles in the dashboard.</p></form>
    <div class="auth-links"><a class="text-link" href="/login">Already have an account? Sign in →</a>
    <a class="text-link" href="/contact">Send an inquiry as a guest →</a></div></div>
    </div></section>'''


def render_login(csrf_token, error="", notice="", email="", next_url=""):
    alerts = ""
    if notice:
        alerts += f'<div class="alert alert-success" role="status">{escape(notice)}</div>'
    if error:
        alerts += f'<div class="alert alert-error" role="alert">{escape(error)}</div>'
    next_input = f'<input type="hidden" name="next" value="{escape(next_url)}">' if next_url else ""
    return f'''<section class="signup-section"><div class="wrap signup-layout">
    <div class="signup-intro"><span class="badge"><i></i>Eastwood Global</span>
    <h1>Welcome back</h1><p>Sign in to view your inquiries, manage your profile, or open the CMS dashboard.</p></div>
    <div class="signup-card"><h2>Sign in</h2><p>Use your registered email and password.</p>{alerts}
    <form class="signup-fields" method="post" action="/login">
    <input type="hidden" name="csrf_token" value="{escape(csrf_token)}">{next_input}
    <label>Email address<input type="email" name="email" required maxlength="254" autocomplete="email" value="{escape(email)}" placeholder="you@example.com"></label>
    <label>Password<input type="password" name="password" required autocomplete="current-password" placeholder="Your password"></label>
    <button class="button" type="submit">Sign in</button></form>
    <div class="auth-links"><a class="text-link" href="/signup">Need an account? Sign up →</a>
    <a class="text-link" href="/contact">Send an inquiry as a guest →</a></div></div>
    </div></section>'''


def render_account(user, csrf_token, notice="", error=""):
    alerts = ""
    if notice:
        alerts += f'<div class="alert alert-success" role="status">{escape(notice)}</div>'
    if error:
        alerts += f'<div class="alert alert-error" role="alert">{escape(error)}</div>'
    dash_btn = link("/admin", "Open CMS Dashboard ↗", "button") if auth.can_access_dashboard(user) else ""
    users_btn = link("/admin/users", "Manage Users & Roles", "button outline-light") if auth.can_access_section(user, "users") else ""
    inquiries = auth.user_inquiries(user)
    if inquiries:
        inq_rows = "".join(
            f'<tr><td>{escape(i.get("service") or "General inquiry")}</td>'
            f'<td>{escape((i.get("message") or "")[:90])}</td>'
            f'<td><span class="status-pill {dashboard.status_class(dashboard.record_status(i))}">{escape(dashboard.record_status(i))}</span></td>'
            f'<td class="cell-sub">{escape(i.get("created_at") or "")}</td></tr>'
            for i in inquiries
        )
        conversations = []
        for inquiry in inquiries:
            if inquiry.get("user_id") != user["id"]:
                continue
            thread = notifications.thread(inquiry["id"])
            messages = "".join(f'<p style="white-space:pre-wrap"><strong>{"Eastwood" if m["kind"] == "reply" else "You"}</strong> · {escape(m["created_at"])} UTC<br>{escape(m["message"])}</p>' for m in thread)
            conversations.append(f'<details class="card"><summary>{escape(inquiry.get("service") or "General inquiry")} · Conversation</summary>'
                f'<p style="white-space:pre-wrap">{escape(inquiry["message"])}</p>{messages}'
                f'<form method="post" action="/account/inquiry-reply"><input type="hidden" name="csrf_token" value="{escape(csrf_token)}">'
                f'<input type="hidden" name="inquiry_id" value="{inquiry["id"]}"><label>Your reply<textarea name="message" required maxlength="3000" rows="3"></textarea></label>'
                '<button class="button">Send reply</button></form></details>')
        inq_section = (
            '<div class="table-scroll"><table><thead><tr><th>Service</th><th>Message</th><th>Status</th><th>Sent</th></tr></thead>'
            f'<tbody>{inq_rows}</tbody></table></div>' + "".join(conversations)
        )
    else:
        inq_section = '<p class="cell-sub">You have not submitted any inquiries yet. <a class="text-link" href="/contact">Get a Quote →</a></p>'

    return section(
        "My account",
        user["full_name"],
        f'''{alerts}
        <div class="account-summary card">
          <div class="account-summary-main">
            <div><p class="cell-sub">{escape(user["email"])}</p>
            <div class="account-role-row">{dashboard.role_badge(user["role"])}
            <span class="cell-sub">{escape(auth.ROLE_DESCRIPTIONS.get(user["role"], ""))}</span></div>
            <p class="inquiry-date">Member since {escape(user.get("created_at") or "")} · Last sign-in: {escape(user.get("last_login_at") or "Current session")}</p></div>
            <div class="reply-actions">{dash_btn}{users_btn}{notifications.bell(user)}
            <form method="post" action="/logout"><input type="hidden" name="csrf_token" value="{escape(csrf_token)}">
            <button class="button outline-light" type="submit">Sign out</button></form></div>
          </div>
        </div>
        <div class="account-grid">
          <form class="card" method="post" action="/account">
            <input type="hidden" name="csrf_token" value="{escape(csrf_token)}">
            <input type="hidden" name="action" value="profile">
            <h3>Profile details</h3>
            <label>Full name<input type="text" name="full_name" required maxlength="120" value="{escape(user["full_name"])}"></label>
            <label>Email address<input type="email" value="{escape(user["email"])}" disabled></label>
            <button class="button" type="submit">Save profile</button>
          </form>
          <form class="card" method="post" action="/account">
            <input type="hidden" name="csrf_token" value="{escape(csrf_token)}">
            <input type="hidden" name="action" value="password">
            <h3>Change password</h3>
            <label>Current password<input type="password" name="current_password" required autocomplete="current-password"></label>
            <label>New password<input type="password" name="new_password" required minlength="8" autocomplete="new-password"></label>
            <label>Confirm new password<input type="password" name="confirm_password" required minlength="8" autocomplete="new-password"></label>
            <button class="button" type="submit">Update password</button>
          </form>
        </div>
        <div class="card account-inquiries" id="your-inquiries"><h3>Your inquiries</h3>{inq_section}</div>''',
        "light",
    )


def _render_service_detail(item):
    feats = parse_tags(item.get("features"))
    feat_block = ""
    if feats:
        feat_block = (
            '<div class="detail-features"><h3>Key deliverables</h3><ul class="feature-grid-list">'
            + "".join(f'<li>{svg_icon("check", "check-icon")}<span>{escape(f)}</span></li>' for f in feats)
            + '</ul></div>'
        )
    related_projects = rows("SELECT * FROM projects WHERE active=1 AND featured=1 ORDER BY id LIMIT 3")
    hero = page_hero(
        "Service",
        item["title"],
        item.get("summary") or "",
        actions_html=link("/contact", "Request a quote ↗", "button") + link("/services", "← All services", "button outline"),
    )
    body = (
        f'<section class="section"><div class="wrap detail-layout">'
        f'<div class="prose detail-main">{service_icon(item.get("icon"), )}'
        f'<h2>Overview</h2><p>{escape(item.get("description") or item.get("summary") or "")}</p>{feat_block}</div>'
        f'<aside class="detail-sidebar"><div class="card sidebar-cta">'
        f'<span class="eyebrow">Ready to begin?</span><h3>Discuss your {escape(item["title"])} goals</h3>'
        f'<p>Share your requirements and our team will prepare a tailored plan and timeline.</p>'
        f'{link("/contact", "Get a Quote ↗", "button full-width")}</div></aside>'
        f'</div></section>'
    )
    rel = section("Selected work", "Projects in action", project_cards(related_projects), "light",
                  action_html=link("/portfolio", "View all projects →", "text-link")) if related_projects else ""
    return hero + body + process_section("dark") + rel + cta_band()


def _render_project_detail(item):
    status_raw = (item.get("delivery_status") or "DELIVERED").upper()
    status_cls = "status-delivered" if status_raw == "DELIVERED" else "status-ongoing"
    tags = parse_tags(item.get("technologies"))
    actions = project_external_link(item, "button") + link("/contact", "Build something similar ↗", "button outline")
    hero = page_hero(
        item.get("category") or "Case study",
        item["title"],
        item.get("summary") or f'Custom software solution delivered for {item.get("client") or "our client"}.',
        actions_html=actions,
    )
    meta_cards = [
        ("Client", item.get("client") or "Confidential"),
        ("Category", item.get("category") or "Software Engineering"),
        ("Status", f'<span class="project-pill {status_cls}">{escape(status_raw.title())}</span>'),
    ]
    meta_html = "".join(
        f'<div class="case-meta-item"><span class="eyebrow">{escape(label)}</span><div class="case-meta-val">{val if "<span" in str(val) else escape(val)}</div></div>'
        for label, val in meta_cards
    )
    if tags:
        meta_html += (
            '<div class="case-meta-item case-meta-tags"><span class="eyebrow">Technologies</span>'
            '<div class="tag-row">' + "".join(f'<span class="tag">{escape(t)}</span>' for t in tags) + '</div></div>'
        )
    narrative = []
    for key, label in (("challenge", "The Challenge"), ("solution", "Our Solution"), ("results", "Results & Impact")):
        if item.get(key):
            narrative.append(f'<article class="card case-card reveal"><span class="eyebrow">{label}</span><p>{escape(item[key])}</p></article>')
    narrative_html = f'<div class="case-narrative">{"".join(narrative)}</div>' if narrative else ""
    cover = item.get("cover") or "/static/architecture.svg"
    main_preview = (
        f'<div class="case-preview-wrap"><div class="site-preview case-preview">'
        f'<div class="preview-bar"><span class="preview-dots"><i></i><i></i><i></i></span>'
        f'<span class="preview-url">{escape(item["title"])}</span></div>'
        f'<button type="button" class="gallery-thumb case-main-shot" data-lightbox-src="{escape(cover)}" aria-label="Enlarge main screenshot">'
        f'<img src="{escape(cover)}" alt="{escape(item["title"])} preview"></button></div></div>'
    )
    others = rows("SELECT * FROM projects WHERE active=1 AND id!=? ORDER BY id LIMIT 3", (item["id"],))
    more = section("More work", "Explore other case studies", project_cards(others), "light",
                   action_html=link("/portfolio", "All projects →", "text-link")) if others else ""
    return (
        hero
        + f'<section class="section"><div class="wrap"><div class="case-meta-bar">{meta_html}</div>'
        + main_preview + narrative_html + project_gallery(item)
        + f'<div class="case-bottom-actions">{link("/portfolio", "← Back to portfolio", "text-link")}'
        + f'{project_external_link(item, "button")}</div></div></section>'
        + more + cta_band("Have a similar project in mind?", "Let’s discuss scope, architecture, and timeline for your organization.")
    )


def article_paragraphs(body):
    normalized = (body or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return ""
    blocks = re.split(r"\n[ \t]*\n+", normalized)
    return "".join(
        "<p>" + "<br>".join(escape(line.strip()) for line in block.split("\n")) + "</p>"
        for block in blocks if block.strip()
    )


def _render_post_detail(item):
    date_str = format_date(item.get("published_at"))
    rt = reading_time(item.get("body") or item.get("excerpt") or "")
    meta = " · ".join(x for x in (item.get("author") or "Eastwood Editorial", date_str, rt) if x)
    hero = page_hero(item.get("category") or "Insights", item["title"], meta, cover=item.get("cover") or "")
    paragraphs = article_paragraphs(item.get("body"))
    others = rows("SELECT * FROM posts WHERE published=1 AND active=1 AND id!=? ORDER BY published_at DESC,id DESC LIMIT 3", (item["id"],))
    more = section("Keep reading", "More from the journal", post_cards(others), "light",
                   action_html=link("/blog", "All articles →", "text-link")) if others else ""
    return (
        hero
        + '<section class="section"><div class="wrap article-wrap">'
        + f'<div class="prose article-prose">{paragraphs}</div>'
        + f'<div class="article-footer">{link("/blog", "← Back to insights", "text-link")}{link("/contact", "Talk to our team ↗", "button")}</div>'
        + '</div></section>'
        + more
    )


def page(path, notice="", user=None, csrf_token="", error="", query=None):
    query = query or {}
    if path == "/feedback":
        profile = dict(user) if user else {}
        return feedback_form(csrf_token, values={
            "name": profile.get("full_name", ""),
            "company": profile.get("company", ""),
            "role": profile.get("job_title", ""),
        })
    if path == "/signup":
        return render_signup(csrf_token, error=error, next_url=auth.safe_next(query.get("next", [""])[0], ""))
    if path == "/login":
        return render_login(csrf_token, error=error, notice=notice, next_url=auth.safe_next(query.get("next", [""])[0], ""))
    if path == "/account" and user:
        return render_account(user, csrf_token, notice=notice, error=error)
    if path == "/":
        return home()
    if path == "/about":
        company = rows("SELECT * FROM company_profile WHERE id=1")[0]
        team = rows("SELECT * FROM team WHERE active=1 ORDER BY sort_order,id")
        stats = public_stats()
        paragraphs = "".join(f'<p>{escape(p)}</p>' for p in (company["story"] or "").split("\n\n") if p.strip())
        intro = f'''<section class="company-hero">
        <div class="company-art" aria-hidden="true"><img src="{escape(company["visual"])}" alt=""></div>
        <div class="wrap company-hero-grid">
        <div><span class="badge"><i></i>{escape(company["eyebrow"])}</span>
        <h1>{escape(company["title"])}</h1><p>{escape(company["introduction"])}</p>
        <div class="actions">{link("/contact", "Work with us ↗", "button")}{link("/portfolio", "View our work", "button outline")}</div></div>
        </div></section>'''
        direction = '<div class="company-direction">' + "".join(
            f'<article class="company-direction-card reveal"><span class="direction-icon" aria-hidden="true">{"◎" if key == "mission" else "◈"}</span><div><h3>{label}</h3><p>{escape(company[key])}</p></div></article>'
            for key, label in [("mission", "Our Mission"), ("vision", "Our Vision")] if company[key]) + '</div>'
        try:
            values = json.loads(company["values_json"] or "[]")
        except (TypeError, json.JSONDecodeError):
            values = []
        value_cards = '<div class="grid">' + "".join(
            f'<article class="card reveal">{svg_icon("target" if i == 0 else "bolt" if i == 1 else "shield", "icon")}<h3>{escape(v.get("title"))}</h3><p>{escape(v.get("description"))}</p></article>'
            for i, v in enumerate(values) if isinstance(v, dict)) + '</div>' if isinstance(values, list) else ""
        leader_cards = []
        for t in team:
            avatar_html = portrait(t.get("photo"), t["name"]) or f'<div class="leader-initial">{escape((t["name"] or "E")[0].upper())}</div>'
            leader_cards.append(
                f'<article class="card leader-card reveal">{avatar_html}'
                f'<h3>{escape(t["name"])}</h3><span class="eyebrow">{escape(t["role"])}</span>'
                f'<p>{escape(t["bio"])}</p></article>'
            )
        leadership = '<div class="grid">' + "".join(leader_cards) + '</div>'
        story = f'''<section class="section company-story-section"><div class="wrap company-story-grid">
        <div class="company-story-copy reveal"><span class="eyebrow">{escape(company["story_eyebrow"])}</span><h2>{escape(company["story_heading"])}</h2>{paragraphs}</div>
        {direction}</div></section>'''
        stats_sec = f'<section class="section dark"><div class="wrap">{stats_band(stats)}</div></section>' if stats else ""
        return (
            intro + story + stats_sec
            + (section("What guides us", "Our Values", value_cards) if values else "")
            + process_section("light")
            + section("People", "Our Leadership", leadership)
            + cta_band()
        )
    if path == "/services":
        hero = page_hero(
            "Capabilities",
            "Software development & consultancy services",
            "From greenfield product engineering to cloud modernization and advisory, we help organizations deliver dependable technology.",
            actions_html=link("/contact", "Get a Quote ↗", "button") + link("/portfolio", "See our work", "button outline"),
        )
        svcs = section("What we offer", "End-to-end services", service_cards(rows("SELECT * FROM services WHERE active=1 ORDER BY sort_order,id"), show_features=True), "light")
        models = managed_copy("engagement")["cards"]
        model_cards = '<div class="grid">' + "".join(
            f'<article class="card model-card reveal"><span class="eyebrow">{escape(item.get("tag"))}</span><h3>{escape(item.get("title"))}</h3><p>{escape(item.get("description"))}</p>'
            f'<ul class="feature-list">' + "".join(f'<li>{svg_icon("check", "check-icon")}<span>{escape(pt)}</span></li>' for pt in item.get("features", []) if isinstance(pt, str)) + '</ul>'
            f'<div class="card-foot">{link("/contact", "Discuss this model →", "text-link")}</div></article>'
            for item in models if isinstance(item, dict) and item.get("active", True)
        ) + '</div>'
        return hero + svcs + section("Engagement models", "Flexible ways to work together", model_cards) + process_section("dark") + cta_band()
    if path == "/portfolio":
        projects = rows("SELECT * FROM projects WHERE active=1 ORDER BY id")
        categories = sorted({p["category"] for p in projects if p.get("category")})
        hero = page_hero(
            "Our work",
            "Portfolio & Case Studies",
            "Real-world platforms, business systems, and custom software built for organizations across sectors.",
            actions_html=link("/contact", "Start your project ↗", "button"),
        )
        filter_btns = f'<button type="button" data-filter="">All <span class="filter-count">{len(projects)}</span></button>' + "".join(
            f'<button type="button" data-filter="{escape(c)}">{escape(c)} <span class="filter-count">{sum(1 for p in projects if p.get("category") == c)}</span></button>'
            for c in categories
        )
        toolbar = (
            f'<div class="portfolio-toolbar"><div class="filters" role="group" aria-label="Filter projects by category">{filter_btns}</div>'
            f'<input id="portfolio-search" class="toolbar-search" type="search" placeholder="Search projects, clients, or tech…" aria-label="Search projects"></div>'
            f'<p class="empty-state" id="portfolio-empty" hidden>No projects match your current filter.</p>'
        )
        return hero + section("Selected projects", "Delivered systems & platforms", toolbar + project_cards(projects), "light") + cta_band()
    if path == "/blog":
        posts = rows("SELECT * FROM posts WHERE published=1 AND active=1 ORDER BY published_at DESC,id DESC")
        categories = sorted({p["category"] for p in posts if p.get("category")})
        hero = page_hero(
            "Journal",
            "Insights & Engineering Notes",
            "Practical guides on software architecture, cloud migration, UX design, and turning data into action.",
        )
        filters = ""
        if len(categories) > 1:
            filters = (
                '<div class="portfolio-toolbar"><div class="filters" role="group" aria-label="Filter articles by category">'
                f'<button type="button" data-filter="">All <span class="filter-count">{len(posts)}</span></button>'
                + "".join(
                    f'<button type="button" data-filter="{escape(c)}">{escape(c)} <span class="filter-count">{sum(1 for p in posts if p.get("category") == c)}</span></button>'
                    for c in categories
                )
                + '</div></div>'
            )
        return hero + section("Latest articles", "From the journal", filters + post_cards(posts), "light") + cta_band()
    if path == "/contact":
        s = rows("SELECT * FROM site_settings")[0]
        options = "".join(f'<option>{escape(t["title"])}</option>' for t in rows("SELECT title FROM services WHERE active=1 ORDER BY sort_order"))
        prefill_name = escape(user["full_name"]) if user else ""
        prefill_email = escape(user["email"]) if user else ""
        alert_html = ""
        if notice:
            cls = "alert-success" if "thank you" in notice.lower() else "alert-error"
            alert_html = f'<div class="alert {cls}" role="status">{escape(notice)}</div>'
        hero = page_hero(
            "Start a conversation",
            "Tell us about your project",
            "Whether you need custom software, a cloud roadmap, or ongoing technical consultancy, we’d love to hear from you.",
        )
        contact_items = [
            ("mail", "Email", s["email"]),
            ("phone", "Phone", s["phone"]),
            ("pin", "Location", s["address"]),
            ("clock", "Hours", s["hours"]),
        ]
        next_steps = managed_copy("contact_steps")
        steps_html = "".join(
            f'<li><strong>{escape(item.get("title"))}</strong> — {escape(item.get("description"))}</li>'
            for item in next_steps["cards"] if isinstance(item, dict) and item.get("active", True)
        )
        info_html = (
            '<div class="contact-side"><div class="card contact-info-card"><h3>Contact details</h3>'
            + "".join(
                f'<div class="contact-row">{svg_icon(ic, "contact-icon")}<div><span class="eyebrow">{label}</span><p>{escape(val)}</p></div></div>'
                for ic, label, val in contact_items if val
            )
            + f'</div><div class="card next-steps-card"><h3>{escape(next_steps["title"])}</h3>'
            f'<ol class="steps-list">{steps_html}'
            '</ol></div></div>'
        )
        form_html = (
            f'<form class="card contact-form" method="post" action="/contact"><h3>Request a quote</h3>{alert_html}'
            '<div class="form-row-2">'
            f'<label>Full name<input name="name" required maxlength="120" value="{prefill_name}" placeholder="Your name"></label>'
            f'<label>Email address<input type="email" name="email" required maxlength="254" value="{prefill_email}" placeholder="you@company.com"></label>'
            '</div><div class="form-row-2">'
            '<label>Phone number<input name="phone" maxlength="60" placeholder="+254 ..."></label>'
            f'<label>Service<select name="service"><option value="">Select a service</option>{options}</select></label>'
            '</div>'
            '<label>Project details<textarea name="message" required maxlength="5000" rows="6" placeholder="Share a brief overview of what you want to build, timeline, or goals…"></textarea></label>'
            '<button class="button full-width" type="submit">Send inquiry ↗</button>'
            '<p class="signup-note">No commitment required. Your details are kept confidential.</p></form>'
        )
        return hero + f'<section class="section light"><div class="wrap contact-grid">{info_html}{form_html}</div></section>'

    for prefix, table, condition, renderer in [
        ("/services/", "services", "active=1", _render_service_detail),
        ("/portfolio/", "projects", "active=1", _render_project_detail),
        ("/blog/", "posts", "published=1 AND active=1", _render_post_detail),
    ]:
        if path.startswith(prefix):
            raw_slug = path[len(prefix):]
            found = rows(f"SELECT * FROM {table} WHERE slug=? AND {condition}", (raw_slug,))
            if not found:
                found = rows(f"SELECT * FROM {table} WHERE TRIM(slug)=TRIM(?) AND {condition}", (raw_slug,))
            if not found:
                return None
            return renderer(found[0])
    return None


class Handler(BaseHTTPRequestHandler):
    def _send_html(self, body, status=200, extra_headers=None, no_store=False):
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        if no_store:
            self.send_header("Cache-Control", "no-store")
        for key, value in (extra_headers or []):
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def _redirect(self, location, extra_headers=None):
        self.send_response(303)
        self.send_header("Location", location)
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra_headers or []):
            self.send_header(key, value)
        self.end_headers()

    def _client_ip(self):
        return self.client_address[0] if self.client_address else ""

    def _read_post_values(self, max_bytes=24 * 1024 * 1024):
        length = int(self.headers.get("Content-Length", "0"))
        if length > max_bytes:
            raise OverflowError("Request payload is too large.")
        return form_values(self.headers, self.rfile.read(length))

    def _csrf_context(self):
        user, session_csrf, token_hash = auth.get_session(self.headers)
        csrf_token, set_cookie = auth.get_csrf_for_request(self.headers, session_csrf)
        headers = [("Set-Cookie", set_cookie)] if set_cookie else []
        return user, csrf_token, token_hash, headers

    def _forbidden_public(self, user, csrf_token, message, extra_headers=None):
        body = section(
            "Access denied",
            "You don’t have permission to view this page",
            f'<div class="card error-card"><p>{escape(message)}</p>'
            f'<div class="reply-actions">{link("/account", "Go to My Account", "button")}{link("/", "Back to website", "text-link")}</div></div>',
            "light",
        )
        self._send_html(layout(body, "/", title="Access denied", user=user, csrf_token=csrf_token), 403, extra_headers, no_store=True)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query)

        if path in ("/sitemap.xml", "/robots.txt"):
            settings = rows("SELECT seo_base_url FROM site_settings WHERE id=1")[0]
            base = base_url(settings["seo_base_url"])
            status = 200
            if path == "/robots.txt":
                body = "User-agent: *\nAllow: /\n" + (f"Sitemap: {base}/sitemap.xml\n" if base else "")
                content_type = "text/plain; charset=utf-8"
                payload = body.encode("utf-8")
            elif not base:
                status = 503
                content_type = "text/plain; charset=utf-8"
                payload = b"Set the public site URL in Website SEO settings to generate the sitemap."
            else:
                collections = [
                    ("/services/", rows("SELECT slug, updated_at FROM services WHERE active=1 ORDER BY slug")),
                    ("/portfolio/", rows("SELECT slug, updated_at FROM projects WHERE active=1 ORDER BY slug")),
                    ("/blog/", rows("SELECT slug, updated_at FROM posts WHERE published=1 AND active=1 ORDER BY slug")),
                ]
                content_type = "application/xml; charset=utf-8"
                payload = sitemap_xml(base, collections)
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        if path == "/favicon.ico":
            self.send_response(200)
            self.send_header("Content-Type", "image/x-icon")
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            icon = ROOT / "static" / "favicon.ico"
            self.wfile.write(icon.read_bytes() if icon.is_file() else DEFAULT_FAVICON_SVG)
            return

        user, csrf_token, _, extra_headers = self._csrf_context()

        if path == "/signin":
            target = "/login" + (("?" + parsed.query) if parsed.query else "")
            self._redirect(target, extra_headers)
            return

        if path == "/logout":
            self._redirect("/account" if user else "/", extra_headers)
            return

        if path in ("/notifications", "/notifications/count"):
            if not user:
                self._redirect("/login?next=%2Fnotifications", extra_headers)
                return
            if path.endswith("/count"):
                payload = json.dumps({"count": notifications.unread(user)}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(payload)
                return
            notification_page = notifications.page(user, csrf_token)
            notifications.mark_all(user)
            self._send_html(layout(notification_page, path, title="Notifications",
                                   user=user, csrf_token=csrf_token), 200, extra_headers, no_store=True)
            return

        if path == "/account":
            if not user:
                self._redirect("/login?next=" + quote("/account", safe=""), extra_headers)
                return
            notice = query.get("notice", [""])[0]
            error = query.get("error", [""])[0]
            body = page(path, notice=notice, error=error, user=user, csrf_token=csrf_token, query=query)
            self._send_html(layout(body, path, title="My Account", user=user, csrf_token=csrf_token), 200, extra_headers, no_store=True)
            return

        if path == "/admin" or path.startswith("/admin/"):
            if not user:
                next_target = path + (("?" + parsed.query) if parsed.query else "")
                self._redirect("/login?next=" + quote(next_target, safe=""), extra_headers)
                return
            if not auth.can_access_dashboard(user):
                self._forbidden_public(user, csrf_token, "Your current role does not have access to the CMS dashboard.", extra_headers)
                return
            parts = path.strip("/").split("/")[1:]
            table = parts[0] if parts else ""
            if table and not auth.can_access_section(user, table):
                html_err = dashboard.render_error(
                    "Access denied",
                    f"Your role ({auth.ROLE_LABELS.get(user['role'], user['role'])}) cannot access {table.replace('_', ' ')}.",
                    user=user,
                    csrf_token=csrf_token,
                )
                self._send_html(html_err, 403, extra_headers, no_store=True)
                return
            editing = len(parts) == 3 and parts[2] == "edit" and table == "testimonials"
            if len(parts) <= 2 or editing:
                notice = query.get("notice", [""])[0]
                error = query.get("error", [""])[0]
                body = dashboard.render(
                    table,
                    parts[1] if len(parts) >= 2 else None,
                    editing=editing,
                    user=user,
                    csrf_token=csrf_token,
                    notice=notice,
                    error=error,
                )
                if body is not None:
                    self._send_html(body, 200, extra_headers, no_store=True)
                    return
            self.send_error(404)
            return

        if path.startswith("/static/"):
            static_root = (ROOT / "static").resolve()
            file = (ROOT / path.lstrip("/")).resolve()
            if file.is_relative_to(static_root) and file.is_file():
                self.send_response(200)
                self.send_header("Content-Type", {".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml",
                    ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp",
                    ".gif": "image/gif", ".ico": "image/x-icon"}.get(file.suffix, "application/octet-stream"))
                self.end_headers()
                self.wfile.write(file.read_bytes())
                return

        if path in ("/login", "/signup") and user:
            self._redirect(auth.default_landing(user), extra_headers)
            return

        body = page(path, user=user, csrf_token=csrf_token, query=query)
        no_store = path in ("/login", "/signup", "/contact") or bool(user)
        if body is None:
            not_found = page_hero(
                "404",
                "Page not found",
                "The page you’re looking for may have moved or no longer exists.",
                actions_html=link("/", "Back to home", "button") + link("/portfolio", "Explore portfolio", "button outline"),
            )
            self._send_html(layout(not_found, path, title="Page not found", user=user, csrf_token=csrf_token), 404, extra_headers, no_store=no_store)
            return
        self._send_html(layout(body, path, user=user, csrf_token=csrf_token), 200, extra_headers, no_store=no_store)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        user, csrf_token, token_hash, extra_headers = self._csrf_context()

        if path == "/account/inquiry-reply":
            if not user:
                self.send_error(401)
                return
            values = self._read_post_values(16000)
            if not auth.verify_csrf(csrf_token, values.get("csrf_token")):
                self.send_error(403)
                return
            message = values.get("message", "").strip()
            inquiry_id = values.get("inquiry_id", "")
            if not message or len(message) > 3000 or not inquiry_id.isdigit():
                self.send_error(400)
                return
            with closing(sqlite3.connect(ROOT / "eastwood.db")) as db, db:
                inquiry = db.execute("SELECT id FROM inquiries WHERE id=? AND user_id=?", (inquiry_id, user["id"])).fetchone()
                if not inquiry:
                    self.send_error(404)
                    return
                notifications.add_followup(db, inquiry_id, message)
            self._redirect("/account#your-inquiries")
            return

        if path == "/notifications/mark-all":
            if not user:
                self.send_error(401)
                return
            values = self._read_post_values(8000)
            if not auth.verify_csrf(csrf_token, values.get("csrf_token")):
                self.send_error(403)
                return
            notifications.mark_all(user)
            self._redirect("/notifications")
            return

        if path == "/signup":
            try:
                values = self._read_post_values(16000)
            except OverflowError:
                self.send_error(413)
                return
            if not auth.verify_csrf(csrf_token, values.get("csrf_token")):
                self._send_html(
                    layout(render_signup(csrf_token, error="Your form session expired. Please try again.",
                                         full_name=values.get("full_name", ""), email=values.get("email", "")),
                           "/signup", title="Sign up", user=user, csrf_token=csrf_token),
                    403, extra_headers, no_store=True,
                )
                return
            next_url = auth.safe_next(values.get("next", ""), "")
            try:
                new_user = auth.register_user(
                    values.get("full_name", ""),
                    values.get("email", ""),
                    values.get("password", ""),
                    values.get("confirm_password", ""),
                )
            except auth.AuthError as exc:
                self._send_html(
                    layout(render_signup(csrf_token, error=str(exc),
                                         full_name=values.get("full_name", ""), email=values.get("email", ""),
                                         next_url=next_url),
                           "/signup", title="Sign up", user=user, csrf_token=csrf_token),
                    400, extra_headers, no_store=True,
                )
                return
            raw_token, _ = auth.create_session(new_user["id"])
            dest = next_url or "/account?notice=" + quote("Account created. Welcome to Eastwood Global!")
            self._redirect(dest, [("Set-Cookie", auth.session_cookie_header(raw_token))])
            return

        if path == "/login":
            try:
                values = self._read_post_values(16000)
            except OverflowError:
                self.send_error(413)
                return
            next_url = auth.safe_next(values.get("next", ""), "")
            if not auth.verify_csrf(csrf_token, values.get("csrf_token")):
                self._send_html(
                    layout(render_login(csrf_token, error="Your form session expired. Please try again.",
                                        email=values.get("email", ""), next_url=next_url),
                           "/login", title="Sign in", user=user, csrf_token=csrf_token),
                    403, extra_headers, no_store=True,
                )
                return
            try:
                authed = auth.authenticate(values.get("email", ""), values.get("password", ""), self._client_ip())
            except auth.RateLimitError as exc:
                self._send_html(
                    layout(render_login(csrf_token, error=str(exc), email=values.get("email", ""), next_url=next_url),
                           "/login", title="Sign in", user=user, csrf_token=csrf_token),
                    429, extra_headers, no_store=True,
                )
                return
            except auth.AuthError as exc:
                self._send_html(
                    layout(render_login(csrf_token, error=str(exc), email=values.get("email", ""), next_url=next_url),
                           "/login", title="Sign in", user=user, csrf_token=csrf_token),
                    401, extra_headers, no_store=True,
                )
                return
            raw_token, _ = auth.create_session(authed["id"])
            dest = next_url if next_url and (not next_url.startswith("/admin") or auth.can_access_dashboard(authed)) else auth.default_landing(authed)
            self._redirect(dest, [("Set-Cookie", auth.session_cookie_header(raw_token))])
            return

        if path == "/logout":
            try:
                values = self._read_post_values(8000)
            except OverflowError:
                self.send_error(413)
                return
            if user and not auth.verify_csrf(csrf_token, values.get("csrf_token")):
                self.send_error(403, "Invalid CSRF token.")
                return
            auth.delete_session(self.headers)
            self._redirect("/login", [("Set-Cookie", auth.clear_session_cookie_header())])
            return

        if path == "/account":
            if not user:
                self._redirect("/login?next=" + quote("/account", safe=""), extra_headers)
                return
            try:
                values = self._read_post_values(16000)
            except OverflowError:
                self.send_error(413)
                return
            if not auth.verify_csrf(csrf_token, values.get("csrf_token")):
                self._send_html(
                    layout(render_account(user, csrf_token, error="Your form session expired. Please try again."),
                           "/account", title="My Account", user=user, csrf_token=csrf_token),
                    403, extra_headers, no_store=True,
                )
                return
            action = values.get("action", "profile")
            try:
                if action == "password":
                    auth.change_password(
                        user["id"],
                        values.get("current_password", ""),
                        values.get("new_password", ""),
                        values.get("confirm_password", ""),
                        keep_token_hash=token_hash,
                    )
                    self._redirect("/account?notice=" + quote("Password updated."))
                else:
                    auth.update_profile(user["id"], values.get("full_name", ""))
                    self._redirect("/account?notice=" + quote("Profile updated."))
            except auth.AuthError as exc:
                self._send_html(
                    layout(render_account(user, csrf_token, error=str(exc)),
                           "/account", title="My Account", user=user, csrf_token=csrf_token),
                    400, extra_headers, no_store=True,
                )
            return

        if path.startswith("/admin/"):
            if not user:
                self.send_error(401, "Authentication required.")
                return
            if not auth.can_access_dashboard(user):
                self.send_error(403, "Dashboard access required.")
                return
            parts = path.strip("/").split("/")
            table = parts[1] if len(parts) >= 2 else ""
            if not auth.can_access_section(user, table):
                self.send_error(403, "You do not have permission to modify this section.")
                return
            try:
                values = self._read_post_values()
            except OverflowError:
                self.send_error(413)
                return
            except ValueError as exc:
                self.send_error(400, str(exc))
                return
            if not auth.verify_csrf(csrf_token, values.get("csrf_token")):
                self.send_error(403, "Invalid CSRF token.")
                return

            if table == "users":
                if len(parts) not in (3, 4) or (len(parts) == 4 and parts[3] not in ("delete", "role")):
                    self.send_error(404)
                    return
                record_id = parts[2]
                action = parts[3] if len(parts) == 4 else "save"
                try:
                    if action == "role":
                        updated = auth.reassign_role(int(record_id), values.get("role", ""))
                        msg = f"Updated {updated['email']} to {auth.ROLE_LABELS[updated['role']]}."
                        self._redirect("/admin/users?notice=" + quote(msg))
                        return
                    if action == "delete":
                        auth.delete_user(int(record_id), actor_id=user["id"])
                        self._redirect("/admin/users?notice=" + quote("User deleted."))
                        return
                    if record_id == "new":
                        created = auth.create_user(
                            values.get("full_name", ""),
                            values.get("email", ""),
                            values.get("password", ""),
                            role=values.get("role", "user"),
                            active=values.get("active", "1"),
                        )
                        msg = f"Created user {created['email']} as {auth.ROLE_LABELS[created['role']]}."
                        self._redirect("/admin/users?notice=" + quote(msg))
                        return
                    updated = auth.update_user(
                        int(record_id),
                        values.get("full_name", ""),
                        values.get("email", ""),
                        values.get("role", "user"),
                        values.get("active", "1"),
                        new_password=values.get("new_password", ""),
                        actor_id=user["id"],
                        keep_token_hash=token_hash,
                    )
                    msg = f"Saved {updated['email']} ({auth.ROLE_LABELS[updated['role']]})."
                    self._redirect("/admin/users?notice=" + quote(msg))
                    return
                except (auth.AuthError, ValueError) as exc:
                    if action == "role" or action == "delete":
                        self._redirect("/admin/users?error=" + quote(str(exc)))
                        return
                    html_page = dashboard.render_users(record_id, user=user, csrf_token=csrf_token, error=str(exc))
                    self._send_html(html_page, 400, extra_headers, no_store=True)
                    return

            if len(parts) not in (3, 4) or (len(parts) == 4 and parts[3] != "delete"):
                self.send_error(404)
                return
            try:
                dashboard.save(table, parts[2], values, len(parts) == 4)
            except (ValueError, sqlite3.Error) as exc:
                self.send_error(400, str(exc))
                return
            destination = "/admin/" + table
            if table == "inquiries" and parts[2] != "new" and len(parts) == 3:
                destination += "/" + parts[2]
            self._redirect(destination)
            return

        if path != "/contact":
            self.send_error(404)
            return
        try:
            data = self._read_post_values(12000)
        except OverflowError:
            self.send_error(413)
            return
        values = [data.get(k, "").strip() for k in ("name", "email", "phone", "service", "message")]
        if data.get("kind") == "feedback":
            rating = data.get("rating", "")
            if not values[0] or not values[4] or rating not in ("1", "2", "3", "4", "5"):
                self._send_html(layout(feedback_form(csrf_token, "Please provide your name, rating and feedback.", data),
                                       "/feedback", user=user, csrf_token=csrf_token), 400, extra_headers)
                return
            with closing(sqlite3.connect(ROOT / "eastwood.db")) as db, db:
                db.execute("INSERT INTO testimonials(name,role,company,quote,rating,approved) VALUES (?,?,?,?,?,0)",
                           (values[0][:120], data.get("role", "")[:120], data.get("company", "")[:120], values[4][:3000], int(rating)))
            confirmation = section("Client voices", "Thank you for your feedback",
                                   "<p>Your feedback has been submitted for review.</p>" + link("/#client-voices", "Back to client voices →", "text-link"))
            self._send_html(layout(confirmation, "/feedback", user=user, csrf_token=csrf_token), 200, extra_headers)
            return
        ok = bool(values[0] and "@" in values[1] and values[4])
        if not ok:
            notice = "Please provide a name, valid email and message."
        else:
            with closing(sqlite3.connect(ROOT / "eastwood.db")) as db, db:
                cursor = db.execute(
                    "INSERT INTO inquiries(name,email,phone,service,message,user_id) VALUES (?,?,?,?,?,?)",
                    [*values, user["id"] if user else None],
                )
                notifications.add_admin(db, cursor.lastrowid, values[0])
            notice = "Thank you. Your inquiry has been received."
        if "application/json" in self.headers.get("Accept", ""):
            self.send_response(200 if ok else 400)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": ok, "message": notice}).encode())
            return
        self._send_html(
            layout(page("/contact", notice, user=user, csrf_token=csrf_token), "/contact", user=user, csrf_token=csrf_token),
            200, extra_headers,
        )


if __name__ == "__main__":
    seed()
    print("Eastwood Global is available at http://127.0.0.1:8000", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
