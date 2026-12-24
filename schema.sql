PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS company_profile (
 id INTEGER PRIMARY KEY CHECK(id=1), eyebrow TEXT NOT NULL, title TEXT NOT NULL,
 introduction TEXT, story TEXT, mission TEXT, vision TEXT, values_json TEXT DEFAULT '[]',
 visual TEXT DEFAULT '/static/company-visual.svg', story_heading TEXT DEFAULT 'Technology with purpose',
 story_eyebrow TEXT DEFAULT 'Our story',
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS navigation_items (
 id INTEGER PRIMARY KEY, label TEXT NOT NULL, url TEXT NOT NULL,
 sort_order INTEGER DEFAULT 0, active INTEGER DEFAULT 1,
 show_header INTEGER DEFAULT 1, show_footer INTEGER DEFAULT 1,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS home_about (
 id INTEGER PRIMARY KEY CHECK(id=1), eyebrow TEXT NOT NULL, title TEXT NOT NULL,
 description TEXT, button_label TEXT, button_url TEXT, highlights TEXT,
 why_eyebrow TEXT, why_title TEXT, why_cards_json TEXT, section_content_json TEXT,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS site_settings (
 id INTEGER PRIMARY KEY CHECK(id=1), name TEXT NOT NULL, tagline TEXT NOT NULL,
 logo TEXT, favicon TEXT, email TEXT, phone TEXT, address TEXT, hours TEXT,
 socials TEXT DEFAULT '{}', seo_title TEXT, seo_description TEXT, footer_heading TEXT DEFAULT 'Explore',
 seo_base_url TEXT, seo_social_image TEXT, seo_pages_json TEXT,
 banner_services TEXT, banner_portfolio TEXT, banner_insights TEXT, banner_contact TEXT,
 primary_color TEXT DEFAULT '#ffd60a', dark_color TEXT DEFAULT '#000814',
 secondary_color TEXT DEFAULT '#001d3d', amber_color TEXT DEFAULT '#ffc300',
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS hero_slides (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, subtitle TEXT, badge TEXT,
 primary_label TEXT, primary_link TEXT, secondary_label TEXT, secondary_link TEXT,
 image TEXT, sort_order INTEGER DEFAULT 0, active INTEGER DEFAULT 1,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS services (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, slug TEXT UNIQUE NOT NULL,
 summary TEXT, description TEXT, icon TEXT, features TEXT DEFAULT '[]',
 seo_title TEXT, seo_description TEXT,
 sort_order INTEGER DEFAULT 0, featured INTEGER DEFAULT 0, active INTEGER DEFAULT 1,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS projects (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, slug TEXT UNIQUE NOT NULL,
 client TEXT, category TEXT, summary TEXT, challenge TEXT, solution TEXT, results TEXT,
 technologies TEXT DEFAULT '[]', cover TEXT, gallery TEXT DEFAULT '[]', completed TEXT,
 project_url TEXT, delivery_status TEXT DEFAULT 'DELIVERED',
 seo_title TEXT, seo_description TEXT,
 featured INTEGER DEFAULT 0, active INTEGER DEFAULT 1,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS stats (
 id INTEGER PRIMARY KEY, label TEXT NOT NULL, value INTEGER NOT NULL,
 suffix TEXT, icon TEXT, sort_order INTEGER DEFAULT 0, active INTEGER DEFAULT 1,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS testimonials (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, role TEXT, company TEXT, quote TEXT,
 rating INTEGER CHECK(rating BETWEEN 1 AND 5), avatar TEXT, featured INTEGER DEFAULT 0,
 approved INTEGER NOT NULL DEFAULT 0,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS team (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, role TEXT, bio TEXT, photo TEXT,
 socials TEXT DEFAULT '{}', sort_order INTEGER DEFAULT 0, active INTEGER DEFAULT 1,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS posts (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, slug TEXT UNIQUE NOT NULL, excerpt TEXT,
 body TEXT, cover TEXT, category TEXT, author TEXT, published INTEGER DEFAULT 0,
 published_at TEXT, active INTEGER DEFAULT 1, seo_title TEXT, seo_description TEXT,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS inquiries (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT,
 service TEXT, message TEXT NOT NULL, status TEXT DEFAULT 'NEW'
 CHECK(status IN ('NEW','READ','REPLIED','ARCHIVED')),
 reply_text TEXT, reply_updated_at TEXT,
 user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY,
 full_name TEXT NOT NULL,
 email TEXT UNIQUE NOT NULL COLLATE NOCASE,
 password_hash TEXT NOT NULL,
 role TEXT NOT NULL DEFAULT 'user'
  CHECK(role IN ('super_admin','admin','editor','user')),
 active INTEGER NOT NULL DEFAULT 1,
 last_login_at TEXT,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS sessions (
 id INTEGER PRIMARY KEY,
 token_hash TEXT UNIQUE NOT NULL,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 csrf_token TEXT NOT NULL,
 expires_at TEXT NOT NULL,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS partners (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, logo TEXT, website TEXT,
 sort_order INTEGER DEFAULT 0, active INTEGER DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS services_order ON services(active, sort_order);
CREATE INDEX IF NOT EXISTS projects_featured ON projects(active, featured);
CREATE INDEX IF NOT EXISTS posts_published ON posts(published, published_at);
CREATE INDEX IF NOT EXISTS inquiries_status ON inquiries(status, created_at);
CREATE INDEX IF NOT EXISTS users_role ON users(role, active);
CREATE INDEX IF NOT EXISTS sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS sessions_expires ON sessions(expires_at);
CREATE INDEX IF NOT EXISTS inquiries_user ON inquiries(user_id);

CREATE TABLE IF NOT EXISTS notification_events (
 id INTEGER PRIMARY KEY, audience TEXT NOT NULL, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
 inquiry_id INTEGER REFERENCES inquiries(id) ON DELETE CASCADE, kind TEXT NOT NULL,
 message TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS notification_reads (
 notification_id INTEGER NOT NULL REFERENCES notification_events(id) ON DELETE CASCADE,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 PRIMARY KEY(notification_id,user_id)
);
