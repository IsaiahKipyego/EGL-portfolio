# Eastwood Global

This application lives in the `eastwood` folder.

## Run locally

Install Python 3.10 or newer, then double-click `Start-Eastwood.cmd`. Keep the window open and visit http://127.0.0.1:8000.

Alternatively, run `python app.py` inside this folder. The application creates and seeds `eastwood.db` on first launch.

## Edit content

Use `python content.py list services` to inspect records. Use `python content.py show services 1` to inspect one record.

Create a JSON file containing changed fields, then run `python content.py update services 1 changes.json`. Use `python content.py add posts new-post.json` to add a record or `python content.py delete posts 12` to delete one.

The available tables are site_settings, hero_slides, services, projects, stats, testimonials, team, posts, inquiries and partners. Changes appear on the next page load.

## Authentication & Roles

The application includes session-based authentication (with `scrypt` password hashing, `HttpOnly` `SameSite=Lax` cookies, and CSRF protection) and role-based access control:

- `super_admin` (**Super Admin**): Full access to Website settings, Content, Inquiries, and **Users & Roles** (`/admin/users`), including creating users and reassigning any user's role. Protected so the last active Super Admin cannot be demoted, deactivated, or deleted.
- `admin` (**Admin**): Full access to Website settings, Content, and Inquiries.
- `editor` (**Editor**): Access to Content collections and Inquiries.
- `user` (**Member**): Public account created via `/signup`. Can view and update their profile/password at `/account` and track their submitted inquiries.

On first launch, if no active `super_admin` exists, one is created automatically (using `EASTWOOD_SUPERADMIN_EMAIL`, `EASTWOOD_SUPERADMIN_NAME`, and `EASTWOOD_SUPERADMIN_PASSWORD` if set, or a generated random password printed once to the console).

Manage users and roles from the CLI anytime:

```text
python auth.py list
python auth.py create-superadmin --email admin@example.com --password "YourStrongPassword"
python auth.py set-role --email someone@example.com --role editor
python auth.py reset-password --email someone@example.com --password "NewStrongPassword"
```

## Scope

This is a local application using SQLite, a role-protected content dashboard at http://127.0.0.1:8000/admin, public authentication (`/login`, `/signup`, `/account`), and a command-line editor. Set `EASTWOOD_SECURE_COOKIES=1` when serving behind HTTPS. Replace demonstration claims, partners and testimonials with approved company information before publishing.
