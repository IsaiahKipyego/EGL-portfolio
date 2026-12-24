"""Default copy for public sections managed in the content workspace."""


def section(label, title, lead="", cards=None):
    return {"label": label, "title": title, "lead": lead, "cards": cards or []}


def card(title, description, icon="", tag="", features=None):
    return {"title": title, "description": description, "icon": icon, "tag": tag,
            "features": features or [], "active": True}


DEFAULTS = {
    "process": section("How we work", "From idea to production software",
        "A disciplined, transparent delivery process built for modern software and consultancy engagements.", [
        card("Discovery & Strategy", "We map your goals, users, and constraints to align every engineering decision with business value."),
        card("Architecture & UX", "We design scalable systems, clean APIs, and intuitive interfaces validated before heavy build begins."),
        card("Agile Engineering", "Iterative sprints, automated testing, and transparent demos keep delivery predictable and high quality."),
        card("Launch & Support", "Smooth production rollout, observability, team handover, and ongoing enhancement as you scale."),
    ]),
    "capabilities": section("Technical capabilities", "Built across the modern stack", cards=[
        card("Web & SaaS Platforms", "Full-stack web applications, client portals, and multi-tenant products engineered for speed.", "globe"),
        card("Business & POS Systems", "Custom ERP, inventory, point-of-sale, and workflow automation tailored to real operations.", "layers"),
        card("Cloud & DevOps", "Reliable deployments, CI/CD pipelines, infrastructure planning, and scalable cloud architecture.", "cloud"),
        card("APIs & Integrations", "Connecting payment gateways, third-party services, mobile clients, and legacy platforms cleanly.", "plug"),
        card("Data & Analytics", "Structured databases, operational dashboards, and reporting that turn raw data into decisions.", "database"),
        card("Security & Reliability", "Role-based access, secure coding practices, monitoring, and maintainability built in from day one.", "shield"),
    ]),
    "engagement": section("Engagement models", "Flexible ways to work together", cards=[
        card("Fixed-Scope Delivery", "Predictable scope, milestones, timeline, and budget from discovery through launch.",
             tag="Best for clearly defined builds", features=["Detailed technical specification", "Milestone-based delivery", "Full documentation & handover"]),
        card("Dedicated Engineering Team", "Embedded developers and consultants working directly inside your product cadence.",
             tag="Best for growing products", features=["Weekly sprint demos & velocity", "Flexible priority adjustments", "Direct collaboration with your leads"]),
        card("Advisory & Support Retainer", "Ongoing architecture reviews, performance tuning, enhancements, and platform care.",
             tag="Best for long-term stability", features=["Architecture & code reviews", "Maintenance & incident response", "Continuous roadmap guidance"]),
    ]),
    "home_services": section("What we do", "Core Services", "End-to-end engineering, design, and advisory tailored to ambitious teams."),
    "featured_projects": section("Our work", "Featured Projects", "Selected software platforms, retail systems, and digital solutions delivered for clients."),
    "home_insights": section("From the journal", "Latest Insights", "Practical notes on software delivery, cloud architecture, product design, and data."),
    "voices": section("Client voices", "What our clients say"),
    "feedback": section("Client voices", "Share your feedback"),
    "services": section("What we offer", "End-to-end services"),
    "portfolio": section("Selected projects", "Delivered systems & platforms"),
    "journal": section("Latest articles", "From the journal"),
    "values": section("What guides us", "Our Values"),
    "leadership": section("People", "Our Leadership"),
    "related_work": section("Selected work", "Projects in action"),
    "more_work": section("More work", "Explore other case studies"),
    "more_reading": section("Keep reading", "More from the journal"),
    "services_hero": section("Capabilities", "Software development & consultancy services",
        "From greenfield product engineering to cloud modernization and advisory, we help organizations deliver dependable technology."),
    "portfolio_hero": section("Our work", "Portfolio & Case Studies",
        "Real-world platforms, business systems, and custom software built for organizations across sectors."),
    "journal_hero": section("Journal", "Insights & Engineering Notes",
        "Practical guides on software architecture, cloud migration, UX design, and turning data into action."),
    "contact_hero": section("Start a conversation", "Tell us about your project",
        "Whether you need custom software, a cloud roadmap, or ongoing technical consultancy, we’d love to hear from you."),
    "cta": section("Start a project", "Let’s build what’s next.",
        "Tell us about your project, product roadmap, or technical challenge. We’ll respond with practical next steps."),
    "project_cta": section("Start a project", "Have a similar project in mind?",
        "Let’s discuss scope, architecture, and timeline for your organization."),
    "contact_steps": section("", "What happens next?", cards=[
        card("We review your brief", "Usually within one business day."),
        card("Discovery call", "We align on goals, scope, and timeline."),
        card("Tailored proposal", "Clear roadmap, deliverables, and pricing."),
    ]),
}


def merged_sections(raw):
    import json
    from copy import deepcopy
    result = deepcopy(DEFAULTS)
    try:
        saved = json.loads(raw or "{}")
    except (TypeError, json.JSONDecodeError):
        return result
    if isinstance(saved, dict):
        for key, value in saved.items():
            if key in result and isinstance(value, dict):
                for field in ("label", "title", "lead", "cards"):
                    if field in value:
                        result[key][field] = value[field]
    return result


def key_for_title(title):
    return next((key for key, value in DEFAULTS.items() if value["title"] == title), None)

PAGE_BANNERS = {
    "services_hero": ("banner_services", "Services", "/static/banner-services.svg"),
    "portfolio_hero": ("banner_portfolio", "Portfolio", "/static/banner-portfolio.svg"),
    "journal_hero": ("banner_insights", "Insights", "/static/banner-insights.svg"),
    "contact_hero": ("banner_contact", "Contact", "/static/banner-contact.svg"),
}
