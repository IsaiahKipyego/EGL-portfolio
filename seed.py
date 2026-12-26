import json
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def seed(bootstrap_super_admin=True, quiet=False):
    import auth
    auth.ROOT = ROOT
    with closing(sqlite3.connect(ROOT / "eastwood.db")) as db, db:
        navigation_exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='navigation_items'").fetchone()
        inquiries_exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='inquiries'").fetchone()
        if inquiries_exists:
            inquiry_columns = {row[1] for row in db.execute("PRAGMA table_info(inquiries)")}
            if "user_id" not in inquiry_columns:
                db.execute("ALTER TABLE inquiries ADD COLUMN user_id INTEGER REFERENCES users(id) ON DELETE SET NULL")
        db.executescript((Path(__file__).resolve().parent / "schema.sql").read_text(encoding="utf-8"))
        post_columns = {row[1] for row in db.execute("PRAGMA table_info(posts)")}
        if "active" not in post_columns:
            db.execute("ALTER TABLE posts ADD COLUMN active INTEGER DEFAULT 1")
        db.execute("""UPDATE posts SET published_at=COALESCE(NULLIF(created_at, ''), CURRENT_TIMESTAMP)
                      WHERE published=1 AND (published_at IS NULL OR published_at='')""")
        inquiry_columns = {row[1] for row in db.execute("PRAGMA table_info(inquiries)")}
        for column in ("reply_text", "reply_updated_at"):
            if column not in inquiry_columns:
                db.execute(f"ALTER TABLE inquiries ADD COLUMN {column} TEXT")
        if "user_id" not in inquiry_columns:
            db.execute("ALTER TABLE inquiries ADD COLUMN user_id INTEGER REFERENCES users(id) ON DELETE SET NULL")
        company_columns = {row[1] for row in db.execute("PRAGMA table_info(company_profile)")}
        for column, default in [("visual", "/static/company-visual.svg"), ("story_heading", "Technology with purpose"), ("story_eyebrow", "Our story")]:
            if column not in company_columns:
                db.execute(f"ALTER TABLE company_profile ADD COLUMN {column} TEXT DEFAULT '{default}'")
        db.execute("""INSERT OR IGNORE INTO company_profile
            (id,eyebrow,title,introduction,story,mission,vision,values_json)
            VALUES (1,?,?,?,?,?,?,?)""", (
            "Our company", "About Eastwood Global",
            "Eastwood Global Ltd. is a technology solutions and consulting company helping organizations turn complex challenges into practical digital progress.",
            "We believe the strongest technology starts with understanding the people and businesses it serves. Our work brings strategy, design and engineering together to create solutions that fit the way our clients operate.\n\nFrom custom software and digital experiences to cloud platforms and data insights, we partner with teams through discovery, delivery and ongoing improvement. We focus on clear communication, thoughtful decisions and solutions built for growth.",
            "To make technology useful, reliable and accessible through thoughtful engineering and collaborative delivery.",
            "To be a trusted technology partner for organizations building a more connected and resilient future.",
            json.dumps([
                {"title": "Client partnership", "description": "We listen closely and work alongside our clients to define outcomes that matter."},
                {"title": "Practical innovation", "description": "We choose ideas and tools that solve real problems and support lasting progress."},
                {"title": "Quality in delivery", "description": "We bring care, clarity and accountability to every stage of the work."}
            ])))
        if not navigation_exists:
            db.executemany("INSERT INTO navigation_items(label,url,sort_order) VALUES (?,?,?)",
                [(label, url, i) for i, (label, url) in enumerate([
                    ("Home", "/"), ("About", "/about"), ("Services", "/services"),
                    ("Portfolio", "/portfolio"), ("Insights", "/blog"), ("Contact", "/contact")])])
        db.execute("""UPDATE navigation_items SET url='/about', updated_at=CURRENT_TIMESTAMP
                      WHERE LOWER(label)='about' AND url IN ('/#who-we-are', '#who-we-are')""")
        for table in ("services", "projects"):
            columns = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
            for column in ("seo_title", "seo_description"):
                if column not in columns:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")
        for table in ("services", "projects", "posts"):
            db.execute(f"""UPDATE {table} SET slug=trim(slug), updated_at=CURRENT_TIMESTAMP
                WHERE slug != trim(slug) AND trim(slug) != ''
                AND NOT EXISTS (SELECT 1 FROM {table} AS other
                                WHERE other.id != {table}.id AND other.slug=trim({table}.slug))""")
        db.execute("""UPDATE site_settings SET seo_base_url='https://egl.eastwoodphoneaccessories.co.ke'
                      WHERE rtrim(seo_base_url, '/')='http://egl.eastwoodphoneaccessories.co.ke'""")
        settings_columns = {row[1] for row in db.execute("PRAGMA table_info(site_settings)")}
        for column in ("seo_base_url", "seo_social_image", "seo_pages_json", "banner_services", "banner_portfolio", "banner_insights", "banner_contact"):
            if column not in settings_columns:
                db.execute(f"ALTER TABLE site_settings ADD COLUMN {column} TEXT")
        if "footer_heading" not in settings_columns:
            db.execute("ALTER TABLE site_settings ADD COLUMN footer_heading TEXT DEFAULT 'Explore'")
        db.execute("""INSERT OR IGNORE INTO home_about(id,eyebrow,title,description,button_label,button_url)
            VALUES (1,'Who we are','About Eastwood Global',
            ?,'Discover our story →','/about')""",
            ("Eastwood Global Ltd. brings strategy, design and engineering together to solve business challenges. "
             "We partner with organizations to build practical digital solutions, from custom software and cloud "
             "platforms to data insights that support confident decisions.",))
        about_columns = {row[1] for row in db.execute("PRAGMA table_info(home_about)")}
        if "highlights" not in about_columns:
            db.execute("ALTER TABLE home_about ADD COLUMN highlights TEXT")
        for column in ("why_eyebrow", "why_title", "why_cards_json", "section_content_json"):
            if column not in about_columns:
                db.execute(f"ALTER TABLE home_about ADD COLUMN {column} TEXT")
        db.execute("UPDATE home_about SET why_eyebrow=? WHERE id=1 AND why_eyebrow IS NULL", ("Why Eastwood",))
        db.execute("UPDATE home_about SET why_title=? WHERE id=1 AND why_title IS NULL", ("Engineering built on partnership",))
        why_cards = [
            {"icon": "target", "title": "Strategy first", "description": "We tie technical architecture directly to measurable business goals before writing code.", "active": True},
            {"icon": "bolt", "title": "Built to scale", "description": "Clean, maintainable codebases designed to evolve smoothly as your customers and team grow.", "active": True},
            {"icon": "shield", "title": "Security & reliability", "description": "Role-based access, defensive engineering, and thorough testing protect critical operations.", "active": True},
            {"icon": "users", "title": "Transparent delivery", "description": "Clear milestones, regular demos, and close collaboration with your stakeholders every sprint.", "active": True},
        ]
        db.execute("UPDATE home_about SET why_cards_json=? WHERE id=1 AND why_cards_json IS NULL", (json.dumps(why_cards),))
        db.execute("UPDATE home_about SET highlights=? WHERE id=1 AND highlights IS NULL", (
            "Full-lifecycle software engineering\nSenior technology & architecture advisory\nLong-term partnership & dependable support",))
        project_columns = {row[1] for row in db.execute("PRAGMA table_info(projects)")}
        if "project_url" not in project_columns:
            db.execute("ALTER TABLE projects ADD COLUMN project_url TEXT")
        if "delivery_status" not in project_columns:
            db.execute("ALTER TABLE projects ADD COLUMN delivery_status TEXT DEFAULT 'DELIVERED'")
        for table, column, definition in [
            ("testimonials", "approved", "INTEGER NOT NULL DEFAULT 0"),
            ("stats", "active", "INTEGER DEFAULT 1"),
            ("partners", "active", "INTEGER DEFAULT 1"),
        ]:
            columns = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
            if column not in columns:
                db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        if db.execute("SELECT 1 FROM site_settings").fetchone():
            pass
        else:
            db.execute("""INSERT INTO site_settings
              (id,name,tagline,email,phone,address,hours,socials,seo_title,seo_description)
              VALUES (1,?,?,?,?,?,?,?,?,?)""",
              ("Eastwood Global Ltd.", "Technology that moves business forward",
               "hello@eastwoodglobal.com", "+254 20 555 0140", "Nairobi, Kenya",
               "Monday – Friday, 8:00 AM – 5:00 PM", "{}",
               "Eastwood Global Ltd. | Technology Solutions",
               "Software, cloud and technology consulting for ambitious businesses."))
            slides = [
                ("Technology built for what’s next.", "We design and deliver digital solutions that help ambitious businesses scale with confidence.", "YOUR TECHNOLOGY PARTNER"),
                ("Turn complex ideas into progress.", "From discovery to delivery, our team brings clarity and engineering expertise to every project.", "DIGITAL TRANSFORMATION"),
                ("Build a more connected business.", "Modern platforms and thoughtful experiences bring your people, processes and customers together.", "CONNECTED ENTERPRISES")]
            for i, (title, subtitle, badge) in enumerate(slides):
                db.execute("""INSERT INTO hero_slides
                  (title,subtitle,badge,primary_label,primary_link,secondary_label,secondary_link,image,sort_order)
                  VALUES (?,?,?,?,?,?,?,?,?)""",
                  (title, subtitle, badge, "Get a Quote", "/contact", "Explore Services", "/services", "/static/architecture.svg", i))
            services = [
                ("Custom Software Development", "Purpose-built applications designed around your business goals.", "code", ["Web applications", "Enterprise platforms", "Product engineering"]),
                ("Cloud Solutions", "Scalable cloud infrastructure and modern delivery practices.", "cloud", ["Cloud migration", "Platform engineering", "Managed infrastructure"]),
                ("IT Consultancy", "Practical technology roadmaps for lasting business value.", "compass", ["Technology strategy", "Digital transformation", "Architecture planning"]),
                ("UI/UX Design", "Intuitive digital experiences grounded in user research.", "pen", ["User research", "Prototyping", "Design systems"]),
                ("Technology Operations", "Reliable technology operations that support growing teams.", "layers", ["Platform support", "Workflow improvement", "Systems integration"]),
                ("Data Analytics", "Turn business data into clear, actionable decisions.", "chart", ["Business intelligence", "Reporting", "Data platforms"])]
            for i, (title, summary, icon, features) in enumerate(services):
                slug = title.lower().replace("/", "-").replace(" ", "-")
                db.execute("""INSERT INTO services
                  (title,slug,summary,description,icon,features,sort_order,featured)
                  VALUES (?,?,?,?,?,?,?,1)""",
                  (title, slug, summary, summary + " We work closely with your team to define outcomes, deliver in stages and measure progress.", icon, json.dumps(features), i))
            projects = [
                ("Connected Finance Platform", "Financial services", "A unified platform for everyday financial operations.", "Finance"),
                ("Supply Chain Visibility", "Logistics", "A real-time view of inventory and delivery activity.", "Logistics"),
                ("Patient Experience Portal", "Healthcare", "A streamlined digital journey for appointment management.", "Healthcare")]
            for title, category, summary, client in projects:
                db.execute("""INSERT INTO projects
                  (title,slug,client,category,summary,challenge,solution,results,technologies,cover,featured)
                  VALUES (?,?,?,?,?,?,?,?,?,?,1)""",
                  (title, title.lower().replace(" ", "-"), client, category, summary,
                   "Fragmented workflows made information difficult to find.",
                   "A modular platform brought key workflows into one experience.",
                   "The team gained clearer reporting and simpler day-to-day operations.",
                   json.dumps(["Web platforms", "Data integration"]), "/static/architecture.svg"))
            for label, value, suffix in [("Projects Delivered", 120, "+"), ("Client Partnerships", 45, "+"), ("Years of Experience", 10, "+"), ("Client Satisfaction", 98, "%")]:
                db.execute("INSERT INTO stats(label,value,suffix) VALUES (?,?,?)", (label, value, suffix))
            for name, role, company, quote in [
                ("Grace M.", "Operations Director", "Finance Partner", "Eastwood helped us turn a complex roadmap into a platform our teams could use every day."),
                ("Daniel K.", "Product Lead", "Logistics Partner", "Their collaborative approach made delivery clear at every stage.")]:
                db.execute("INSERT INTO testimonials(name,role,company,quote,rating,featured) VALUES (?,?,?,?,5,1)", (name, role, company, quote))
            db.execute("INSERT INTO team(name,role,bio) VALUES (?,?,?)",
                       ("Eastwood Leadership", "Technology Leadership", "Our multidisciplinary leadership team guides delivery across strategy, design and engineering."))
            for title, category, excerpt in [
                ("Planning a Practical Cloud Migration", "Cloud", "A phased approach to moving critical workloads."),
                ("Designing Better Digital Experiences", "Design", "How research can guide product decisions."),
                ("From Data to Business Decisions", "Analytics", "Building reporting around the questions that matter.")]:
                db.execute("""INSERT INTO posts(title,slug,excerpt,body,category,author,published,published_at)
                  VALUES (?,?,?,?,?,?,1,datetime('now'))""",
                  (title, title.lower().replace(" ", "-"), excerpt,
                   excerpt + " Start by aligning stakeholders on the desired outcome, then test improvements with the people who use the system.", category, "Eastwood Editorial"))
            for name in ["Northstar", "Vertex", "Apex", "Meridian"]:
                db.execute("INSERT INTO partners(name) VALUES (?)", (name,))
    if bootstrap_super_admin:
        email, password, created = auth.ensure_super_admin()
        if created and not quiet:
            print("=" * 60, flush=True)
            print("Initial Super Admin account created:", flush=True)
            print(f"  Email:    {email}", flush=True)
            print(f"  Password: {password}", flush=True)
            print("Sign in at http://127.0.0.1:8000/login and change it under My Account.", flush=True)
            print("=" * 60, flush=True)
        return email, password, created
    return None, None, False


if __name__ == "__main__":
    seed()
    print("Database ready.")
