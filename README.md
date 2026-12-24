# Eastwood Global Website & CMS

A Python and SQLite website for Eastwood Global Ltd. The project combines a public company website, an editorial content management system, client accounts and an inquiry inbox in one application.

The intended public address is [egl.eastwoodphoneaccessories.co.ke](https://egl.eastwoodphoneaccessories.co.ke/).

## What the system does

### Public website

| Page | Purpose |
| --- | --- |
| `/` | Home page with rotating hero banners, company introduction, statistics, services, featured projects, partner logos, testimonials and insights. |
| `/about` | Company story, mission, vision, values and leadership. |
| `/services` | Service catalogue and delivery information. Individual services have their own pages under `/services/<slug>`. |
| `/portfolio` | Filterable project catalogue and case studies under `/portfolio/<slug>`. |
| `/blog` | Published insights and articles under `/blog/<slug>`. Article covers appear behind the article heading. |
| `/contact` | Contact details and inquiry submission for guests and signed-in members. |
| `/feedback` | Client feedback form with a rating. Submitted testimonials await approval before public display. |

The public layout adapts to desktop and mobile screens. It includes an accessibility menu, a floating inquiry assistant and automatically scrolling partner and project displays where configured.

### Content management

The CMS at `/admin` lets authorized staff manage website content without editing Python files.

- **Website:** site name, logo, favicon, contact details, colors, navigation, home introduction, company profile and hero slides.
- **Page banners:** upload or reference background images for Services, Portfolio, Insights and Contact. Home slides and the About visual have their own controls.
- **Content:** create, edit, publish or deactivate services, projects, statistics, testimonials, team members, articles and partners.
- **Section content:** edit public section headings, descriptions and cards from the website content editor.
- **Testimonials:** review submissions, manage ratings and approve content for public display.
- **Articles:** manage the cover, category, body, publication state and search metadata. Publication time is assigned when an article is published.
- **Inquiries:** read submissions, save reply drafts, publish replies to linked member accounts and archive inquiries.
- **Users and roles:** Super Admins can manage user records and role assignments.

### Accounts and conversations

Visitors can create an account at `/signup` and sign in at `/login`. Members can manage their profile at `/account` and view conversations associated with their account.

When a signed-in member submits an inquiry, it is linked to their account. Staff can send a reply to the account, and the member can respond from the conversation in their dashboard. Guest inquiries can be handled through the email draft workflow in the CMS.

The notification bell appears in the admin header and on the member account page. New inquiries and conversation replies generate notifications for the relevant audience. The badge shows unread items and disappears at zero. Opening the notification list marks its items as read; opening an admin inquiry also marks its related notifications as read. Counts refresh periodically while the page is visible.

### Roles

| Role | Access |
| --- | --- |
| Super Admin | Website, content, inquiries, and user management. |
| Admin | Website, content and inquiries. |
| Editor | Content collections and inquiries. |
| Member | Personal account and linked inquiry conversations. |

## Getting started locally

### Requirements

- Python 3.10 or newer
- A writable application directory for the SQLite database and uploaded images

The application uses Python's standard library. No package installation is required for the included application.

### Run

From the repository directory:

```sh
python app.py
```

On Windows, you can also run `Start-Eastwood.cmd`.

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The application creates `eastwood.db` and seeds demonstration content on first launch. If no active Super Admin exists, the initial account details are printed once in the startup console. Sign in at `/login` to open the CMS.

Stop the local server with Ctrl+C.

## Managing content

Use the CMS for routine changes. Changes are stored in SQLite and appear on subsequent page loads.

The command-line content editor also supports JSON records:

```sh
python content.py list services
python content.py show services 1
python content.py update services 1 changes.json
python content.py add posts new-post.json
python content.py delete posts 12
```

For example, `changes.json` can contain:

```json
{
  "summary": "Custom software designed around your business needs."
}
```

Available collections include site settings, navigation, company and home content, hero slides, services, projects, statistics, testimonials, team members, posts, inquiries and partners. Singleton settings cannot be deleted through the editor.

## Search engine discovery

In the CMS, open **Website → Site Settings → SEO** and set the public site URL to the preferred address, for example:

```text
https://egl.eastwoodphoneaccessories.co.ke
```

The application generates:

- Page titles and meta descriptions, including editable fields for individual services, projects and articles.
- Canonical links and social sharing metadata.
- Structured data for the organization, website, breadcrumbs and articles.
- A dynamic `/sitemap.xml` containing public pages and active content.
- `/robots.txt` with a sitemap reference.

After deployment, open the sitemap in a browser and submit `sitemap.xml` in the matching Google Search Console property. Use URL Inspection for important pages. Search engines decide when to crawl and index pages; a sitemap does not guarantee rankings.

## Deployment

The application can run on a Python WSGI host using `passenger_wsgi.py`. A static-file-only host cannot run the CMS.

For cPanel, see [CPANEL-DEPLOYMENT.md](CPANEL-DEPLOYMENT.md) and [CLOUDLINUX-DEPLOYMENT.md](CLOUDLINUX-DEPLOYMENT.md) for hosting-specific context. Confirm the Python application path, public URL and WSGI entry point with your hosting provider.

For an existing installation:

1. Back up the application database and uploaded media.
2. Deploy the updated source and bundled static assets to the application directory.
3. Preserve the existing `eastwood.db` and `static/media/` directory.
4. Restart the Python application in the hosting control panel.
5. Check the public pages, CMS, inquiry workflow and sitemap.

The application initializes missing tables and applies its included database migrations at startup.

### Data and backups

The Git repository contains application source and bundled assets. It excludes the SQLite database, uploaded media, environment files and generated Python files.

Back up `eastwood.db` and `static/media/` separately. These may contain account records, inquiries and user-provided content. A fresh installation starts with demonstration content; it will not contain existing production users or uploads.

Replace demonstration partners, statistics, testimonials and company information with approved real content before publication.

## Project layout

```text
app.py                 Public pages, request handling and application server
dashboard.py           CMS views and content editing
auth.py                Account and role management
notifications.py       Inquiry notifications and conversation events
seo.py                 Search metadata, structured data and sitemap generation
section_content.py     Default editable section content
seed.py                Database initialization and migrations
schema.sql             SQLite table definitions
content.py             JSON-based command-line content editor
passenger_wsgi.py      WSGI application entry point
static/                Styles, scripts, illustrations and bundled icons
test_app.py            Application test suite
```

## Common checks

- **The local site does not open:** keep the Python process running and visit the address printed by `app.py`.
- **An image is missing after deployment:** check that the corresponding uploaded file was included in the production media backup.
- **The sitemap lists the wrong address:** check the public site URL in Site Settings and save the preferred address.
- **A testimonial is absent from the public page:** check its approval and display settings in the CMS.
- **A member cannot see a reply:** check that the inquiry is linked to their account and that the reply was sent to the account.

## License

No license has been specified. Confirm the intended distribution terms with Eastwood Global Ltd. before reuse.
