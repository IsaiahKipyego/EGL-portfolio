"""Search and social metadata for public pages."""
import json
from datetime import date
from urllib.parse import quote, urljoin, urlsplit
from xml.etree import ElementTree as ET

DEFAULT_PUBLIC_URL = "https://egl.eastwoodphoneaccessories.co.ke"

PAGES = {
    "/": ("Home", "", ""),
    "/about": ("About", "About Eastwood Global | Technology Consultancy", "Learn how Eastwood Global brings strategy, design and engineering together."),
    "/services": ("Services", "Software Development & Consultancy | Eastwood Global", "Explore software development, cloud platforms, data and technology consulting services."),
    "/portfolio": ("Portfolio", "Portfolio & Case Studies | Eastwood Global", "Explore delivered software platforms, business systems and digital solutions."),
    "/blog": ("Insights", "Technology Insights | Eastwood Global", "Read practical insights on engineering, cloud, product design and data."),
    "/contact": ("Contact", "Contact Eastwood Global | Request a Quote", "Tell us about your project and discuss your technology needs with Eastwood Global."),
}


def page_settings(raw):
    try:
        saved = json.loads(raw or "{}")
    except (TypeError, json.JSONDecodeError):
        saved = {}
    if not isinstance(saved, dict):
        saved = {}
    result = {}
    for path, (label, title, description) in PAGES.items():
        entry = saved.get(path, {})
        if not isinstance(entry, dict):
            entry = {}
        result[path] = {"label": label, "title": entry.get("title", title),
                        "description": entry.get("description", description)}
    return result


def base_url(value):
    value = (value or "").strip().rstrip("/")
    if not value:
        return DEFAULT_PUBLIC_URL
    try:
        parts = urlsplit(value)
    except ValueError:
        return DEFAULT_PUBLIC_URL
    return value if parts.scheme in ("http", "https") and parts.netloc and not parts.query and not parts.fragment else DEFAULT_PUBLIC_URL


def search_description(value, limit=160):
    """Keep generated snippets concise without cutting words in half."""
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    return text[:limit - 1].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"


def sitemap_xml(base, collections):
    root = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    paths = {path: "" for path in PAGES}
    for prefix, records in collections:
        for record in records:
            if record.get("slug"):
                paths[prefix + quote(str(record["slug"]).strip(), safe="()")] = record.get("updated_at") or ""
    for path, updated in paths.items():
        entry = ET.SubElement(root, "url")
        ET.SubElement(entry, "loc").text = base + path
        if updated:
            try:
                modified = date.fromisoformat(str(updated)[:10])
            except ValueError:
                continue
            ET.SubElement(entry, "lastmod").text = modified.isoformat()
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def structured_data(settings, canonical, title, description, image, article=None):
    base = base_url(settings.get("seo_base_url"))
    if not base or not canonical:
        return ""
    organization_id = base + "/#organization"
    website_id = base + "/#website"
    organization = {"@type": "Organization", "@id": organization_id,
                    "name": settings["name"], "url": base + "/"}
    logo = settings.get("logo")
    if logo:
        organization["logo"] = urljoin(base + "/", logo)
    page = {"@type": "WebPage", "@id": canonical + "#webpage", "url": canonical,
            "name": title, "description": description, "isPartOf": {"@id": website_id}}
    if image:
        page["primaryImageOfPage"] = {"@type": "ImageObject", "url": image}
    graph = [organization, {"@type": "WebSite", "@id": website_id, "url": base + "/",
                            "name": settings["name"], "publisher": {"@id": organization_id}}, page]
    if canonical != base + "/":
        path = canonical[len(base):]
        crumbs = [("Home", base + "/")]
        for prefix, label in (("/services/", "Services"), ("/portfolio/", "Portfolio"), ("/blog/", "Insights")):
            if path.startswith(prefix):
                crumbs.append((label, base + prefix.rstrip("/")))
                break
        label = PAGES.get(path, (title.split(" | ")[0],))[0]
        crumbs.append((label, canonical))
        breadcrumb_id = canonical + "#breadcrumb"
        graph.append({"@type": "BreadcrumbList", "@id": breadcrumb_id, "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "item": url}
            for i, (name, url) in enumerate(crumbs, 1)
        ]})
        page["breadcrumb"] = {"@id": breadcrumb_id}
    if canonical.startswith(base + "/blog/"):
        article = article or {}
        posting = {"@type": "BlogPosting", "@id": canonical + "#article",
                   "headline": article.get("title") or title, "description": description,
                   "mainEntityOfPage": {"@id": canonical + "#webpage"},
                   "publisher": {"@id": organization_id}, **({"image": image} if image else {})}
        if article.get("author"):
            posting["author"] = {"@type": "Person", "name": article["author"]}
        for source, target in (("published_at", "datePublished"), ("updated_at", "dateModified")):
            value = article.get(source)
            if value:
                posting[target] = str(value).replace(" ", "T") + ("Z" if len(str(value)) == 19 else "")
        graph.append(posting)
    data = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)
    data = data.replace("<", chr(92) + "u003c")
    return '<script type="application/ld+json">' + data + '</script>'
