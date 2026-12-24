import base64
import http.cookiejar
import re
import shutil
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from contextlib import closing
from pathlib import Path

import app
import auth
import dashboard
import seed


CSRF_RE = re.compile(r'name="csrf_token"\s+value="([^"]+)"')


class Client:
    """HTTP client with its own cookie jar and CSRF helper."""

    def __init__(self, base):
        self.base = base
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def request(self, path, data=None, headers=None, include_csrf_from=None, raw_body=None):
        req_headers = dict(headers or {})
        payload = raw_body
        if data is not None:
            form = dict(data)
            if include_csrf_from and "csrf_token" not in form:
                page_html = self.get(include_csrf_from)[1]
                form["csrf_token"] = extract_csrf(page_html)
            payload = urllib.parse.urlencode(form).encode("utf-8")
        req = urllib.request.Request(self.base + path, data=payload, headers=req_headers)
        try:
            with self.opener.open(req) as resp:
                return resp.status, resp.read().decode("utf-8", errors="replace"), resp.geturl()
        except urllib.error.HTTPError as err:
            return err.code, err.read().decode("utf-8", errors="replace"), err.geturl()

    def get(self, path):
        return self.request(path)

    def post(self, path, data, csrf_from=None):
        return self.request(path, data=data, include_csrf_from=csrf_from)

    def login(self, email, password):
        return self.post("/login", {"email": email, "password": password}, csrf_from="/login")

    def logout(self):
        return self.post("/logout", {}, csrf_from="/account")


def extract_csrf(html_body):
    match = CSRF_RE.search(html_body)
    if not match:
        raise AssertionError("No csrf_token input found in HTML response")
    return match.group(1)


class ApplicationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        shutil.copy(app.ROOT / "eastwood.db", cls.root / "eastwood.db")
        cls.orig_roots = (app.ROOT, dashboard.ROOT, auth.ROOT, seed.ROOT)
        app.ROOT = dashboard.ROOT = auth.ROOT = seed.ROOT = cls.root
        auth.reset_rate_limits()
        cls.sa_email, cls.sa_password, _ = seed.seed(bootstrap_super_admin=True, quiet=True)
        if cls.sa_password is None:
            cls.sa_password = "TestSuperPassword!1"
            existing = next(u for u in auth.list_users() if u["role"] == "super_admin")
            cls.sa_email = existing["email"]
            auth.update_user(existing["id"], existing["full_name"], existing["email"], "super_admin", 1, new_password=cls.sa_password)
        cls.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        app.ROOT, dashboard.ROOT, auth.ROOT, seed.ROOT = cls.orig_roots
        cls.temp.cleanup()

    def setUp(self):
        auth.reset_rate_limits()

    def _admin_client(self):
        c = Client(self.base)
        status, body, url = c.login(self.sa_email, self.sa_password)
        self.assertEqual(status, 200, body[:300])
        self.assertTrue(url.endswith("/admin"), url)
        return c

    def test_public_pages_and_auth_redirect(self):
        anon = Client(self.base)
        for path in ("/", "/about", "/services", "/services/custom-software-development",
                     "/portfolio", "/portfolio/connected-finance-platform",
                     "/portfolio/point%20of%20sale%20", "/portfolio/Pos",
                     "/blog", "/blog/planning-a-practical-cloud-migration",
                     "/contact", "/login", "/signup", "/favicon.ico"):
            status, body, _ = anon.get(path)
            self.assertEqual(status, 200, path)
            self.assertTrue(body)
        # Missing page returns branded 404
        status, body, _ = anon.get("/definitely-does-not-exist")
        self.assertEqual(status, 404)
        self.assertIn("Page not found", body)
        # Home page shows upgraded sections & service tags
        _, home_html, _ = anon.get("/")
        self.assertIn("From idea to production software", home_html)
        self.assertIn("Built across the modern stack", home_html)
        # Project detail shows client, technologies, and case narrative
        _, proj_html, _ = anon.get("/portfolio/Pos")
        self.assertIn("Django", proj_html)
        self.assertIn("Eastwood Phone Accessories PoS", proj_html)
        # Service detail shows deliverables
        _, svc_html, _ = anon.get("/services/custom-software-development")
        self.assertIn("Web applications", svc_html)
        # /signin redirects to /login
        status, _, url = anon.get("/signin")
        self.assertEqual(status, 200)
        self.assertTrue(url.endswith("/login"))
        # Unauthenticated /admin redirects to /login?next=...
        status, body, url = anon.get("/admin/services")
        self.assertEqual(status, 200)
        self.assertIn("/login?next=%2Fadmin%2Fservices", url)
        self.assertIn("Sign in", body)
        # Unauthenticated /account redirects to /login
        status, _, url = anon.get("/account")
        self.assertEqual(status, 200)
        self.assertIn("/login?next=%2Faccount", url)
        # Unauthenticated POST to /admin returns 401
        status, _, _ = anon.post("/admin/services/1", {"title": "Hacked"})
        self.assertEqual(status, 401)

    def test_signup_forces_user_role_and_prevents_duplicates(self):
        visitor = Client(self.base)
        status, body, url = visitor.post(
            "/signup",
            {
                "full_name": "Public Member",
                "email": "member@example.com",
                "password": "StrongPassword123",
                "confirm_password": "StrongPassword123",
                "role": "super_admin",  # tamper attempt must be ignored
            },
            csrf_from="/signup",
        )
        self.assertEqual(status, 200)
        self.assertIn("/account", url)
        self.assertIn("Member", body)
        with closing(sqlite3.connect(self.root / "eastwood.db")) as db:
            role = db.execute("SELECT role FROM users WHERE email='member@example.com'").fetchone()[0]
        self.assertEqual(role, "user")

        # Duplicate email rejected
        visitor2 = Client(self.base)
        status, body, _ = visitor2.post(
            "/signup",
            {
                "full_name": "Dup User",
                "email": "MEMBER@example.com",
                "password": "StrongPassword123",
                "confirm_password": "StrongPassword123",
            },
            csrf_from="/signup",
        )
        self.assertEqual(status, 400)
        self.assertIn("already exists", body)

        # Member cannot access /admin
        status, body, _ = visitor.get("/admin")
        self.assertEqual(status, 403)
        self.assertIn("permission", body.lower())

        # Member submits inquiry and sees it in /account
        status, body, _ = visitor.post(
            "/contact",
            {"name": "Public Member", "email": "member@example.com", "message": "Need help with cloud."},
        )
        self.assertEqual(status, 200)
        self.assertIn("inquiry has been received", body)
        status, body, _ = visitor.get("/account")
        self.assertEqual(status, 200)
        self.assertIn("Need help with cloud.", body)

        # Profile update and password change
        status, body, _ = visitor.post(
            "/account",
            {"action": "profile", "full_name": "Public Member Updated"},
            csrf_from="/account",
        )
        self.assertEqual(status, 200)
        self.assertIn("Public Member Updated", body)

        status, body, _ = visitor.post(
            "/account",
            {
                "action": "password",
                "current_password": "StrongPassword123",
                "new_password": "NewStrongPassword456",
                "confirm_password": "NewStrongPassword456",
            },
            csrf_from="/account",
        )
        self.assertEqual(status, 200)
        self.assertIn("Password updated", body)

        # Logout invalidates session
        status, _, url = visitor.logout()
        self.assertEqual(status, 200)
        self.assertTrue(url.endswith("/login"))
        status, _, url = visitor.get("/account")
        self.assertIn("/login", url)

        # Old password fails, new password works
        status, body, _ = visitor.login("member@example.com", "StrongPassword123")
        self.assertEqual(status, 401)
        status, _, url = visitor.login("member@example.com", "NewStrongPassword456")
        self.assertEqual(status, 200)
        self.assertTrue(url.endswith("/account"))

    def test_role_reassignment_rbac_and_guards(self):
        sa = self._admin_client()
        # Create a user via /admin/users/new
        status, body, url = sa.post(
            "/admin/users/new",
            {
                "full_name": "Role Test User",
                "email": "roletest@example.com",
                "password": "InitPassword123",
                "role": "user",
                "active": "1",
            },
            csrf_from="/admin/users/new",
        )
        self.assertEqual(status, 200)
        self.assertIn("roletest@example.com", body)
        target = next(u for u in auth.list_users() if u["email"] == "roletest@example.com")

        # Open redirect prevented
        rt = Client(self.base)
        status, _, url = rt.post(
            "/login",
            {"email": "roletest@example.com", "password": "InitPassword123", "next": "https://evil.example/"},
            csrf_from="/login",
        )
        self.assertEqual(status, 200)
        self.assertTrue(url.startswith(self.base + "/account"), url)

        # Member denied /admin
        self.assertEqual(rt.get("/admin")[0], 403)

        # Super Admin reassigns inline: user -> editor
        status, body, _ = sa.post(
            f"/admin/users/{target['id']}/role",
            {"role": "editor"},
            csrf_from="/admin/users",
        )
        self.assertEqual(status, 200)
        self.assertIn("Editor", body)

        # Editor can access content & inquiries, denied website settings & users
        self.assertEqual(rt.get("/admin")[0], 200)
        self.assertEqual(rt.get("/admin/services")[0], 200)
        self.assertEqual(rt.get("/admin/inquiries")[0], 200)
        self.assertEqual(rt.get("/admin/site_settings/1")[0], 403)
        self.assertEqual(rt.get("/admin/users")[0], 403)
        self.assertEqual(rt.post("/admin/site_settings/1", {"name": "Nope"}, csrf_from="/admin/services")[0], 403)

        # Super Admin reassigns inline: editor -> admin
        status, body, _ = sa.post(
            f"/admin/users/{target['id']}/role",
            {"role": "admin"},
            csrf_from="/admin/users",
        )
        self.assertEqual(status, 200)
        # Admin can access website settings, still denied users management
        self.assertEqual(rt.get("/admin/site_settings/1")[0], 200)
        self.assertEqual(rt.get("/admin/users")[0], 403)

        # Super Admin reassigns inline: admin -> super_admin
        status, body, _ = sa.post(
            f"/admin/users/{target['id']}/role",
            {"role": "super_admin"},
            csrf_from="/admin/users",
        )
        self.assertEqual(status, 200)
        self.assertEqual(rt.get("/admin/users")[0], 200)

        # Cannot delete own account
        sa_user = next(u for u in auth.list_users() if u["email"] == self.sa_email)
        status, body, _ = sa.post(f"/admin/users/{sa_user['id']}/delete", {}, csrf_from="/admin/users")
        self.assertIn("cannot delete your own", body.lower())

        # Demote roletest back to user, then deactivate and verify session is revoked
        sa.post(f"/admin/users/{target['id']}", {
            "full_name": "Role Test User",
            "email": "roletest@example.com",
            "role": "user",
            "active": "0",
        }, csrf_from=f"/admin/users/{target['id']}")
        status, _, url = rt.get("/account")
        self.assertIn("/login", url)
        status, body, _ = rt.login("roletest@example.com", "InitPassword123")
        self.assertEqual(status, 401)
        self.assertIn("deactivated", body.lower())

        # Ensure only one active super_admin remains when verifying last-super-admin guard
        for other in auth.list_users():
            if other["id"] != sa_user["id"] and other["role"] == "super_admin":
                auth.reassign_role(other["id"], "admin")
        status, body, _ = sa.post(
            f"/admin/users/{sa_user['id']}/role",
            {"role": "admin"},
            csrf_from="/admin/users",
        )
        self.assertIn("last active super admin", body.lower())
        with self.assertRaises(auth.AuthError):
            auth.delete_user(sa_user["id"])

        # Clean up roletest
        sa.post(f"/admin/users/{target['id']}/delete", {}, csrf_from="/admin/users")
        self.assertIsNone(auth.get_user(target["id"]))

    def test_csrf_required_on_admin_post(self):
        sa = self._admin_client()
        status, _, _ = sa.post("/admin/services/1", {"title": "Missing CSRF"})
        self.assertEqual(status, 403)

    def test_contact_and_editor(self):
        sa = self._admin_client()
        _, result, _ = sa.post("/contact", {"name": "Test Visitor", "email": "test@example.com", "message": "Hello"})
        self.assertIn("inquiry has been received", result)
        self.assertIn("Test Visitor", sa.get("/admin/inquiries")[1])
        sa.post("/admin/services/1", {"title": "Updated Service"}, csrf_from="/admin/services/1")
        self.assertIn("Updated Service", sa.get("/services")[1])

    def test_inquiry_reply(self):
        sa = self._admin_client()
        sa.post("/contact", {"name": "Reply Visitor", "email": "visitor@example.com", "message": "Please call."})
        with closing(sqlite3.connect(self.root / "eastwood.db")) as db:
            record = db.execute("SELECT id FROM inquiries WHERE name='Reply Visitor'").fetchone()[0]
        self.assertIn("Please call.", sa.get(f"/admin/inquiries/{record}")[1])
        sa.post(f"/admin/inquiries/{record}", {"reply_text": "Thank you for reaching out."}, csrf_from=f"/admin/inquiries/{record}")
        preview = sa.get(f"/admin/inquiries/{record}")[1]
        self.assertIn("mailto:visitor@example.com", preview)
        sa.post(f"/admin/inquiries/{record}", {"status": "REPLIED"}, csrf_from=f"/admin/inquiries/{record}")
        self.assertIn("Replied", sa.get(f"/admin/inquiries/{record}")[1])

    def test_project_preview(self):
        sa = self._admin_client()
        sa.post("/admin/projects/1", {"project_url": "https://example.com", "delivery_status": "ONGOING"}, csrf_from="/admin/projects/1")
        portfolio = sa.get("/portfolio")[1]
        self.assertIn('href="https://example.com"', portfolio)
        self.assertIn("ongoing", portfolio.lower())
        self.assertIn("Visit website", portfolio)
        self.assertNotIn("<iframe", portfolio)

    def test_screenshot_upload(self):
        sa = self._admin_client()
        csrf = extract_csrf(sa.get("/admin/projects/1")[1])
        image = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/aN0AAAAASUVORK5CYII=")
        boundary = "test-boundary"
        body = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"csrf_token\"\r\n\r\n{csrf}\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"screenshot\"; filename=\"preview.png\"\r\n"
            f"Content-Type: image/png\r\n\r\n"
        ).encode() + image + f"\r\n--{boundary}--\r\n".encode()
        status, _, _ = sa.request(
            "/admin/projects/1",
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            raw_body=body,
        )
        self.assertEqual(status, 200)
        with closing(sqlite3.connect(self.root / "eastwood.db")) as db:
            cover = db.execute("SELECT cover FROM projects WHERE id=1").fetchone()[0]
        self.assertTrue(cover.startswith("/static/media/"))
        with urllib.request.urlopen(self.base + cover) as response:
            self.assertEqual(response.read(), image)

    def test_testimonial_approval(self):
        sa = self._admin_client()
        sa.post("/admin/testimonials/1", {"approved": "0"}, csrf_from="/admin/testimonials/1")
        listing = sa.get("/admin/testimonials")[1]
        self.assertIn("Preview", listing)
        self.assertNotIn(">Edit</a>", listing)
        preview = sa.get("/admin/testimonials/1")[1]
        self.assertIn("Approve for public display", preview)
        self.assertIn("Eastwood helped us turn a complex roadmap", preview)
        self.assertNotIn("Eastwood helped us turn a complex roadmap", sa.get("/")[1])
        sa.post("/admin/testimonials/1", {"approved": "1"}, csrf_from="/admin/testimonials/1")
        self.assertIn("Eastwood helped us turn a complex roadmap", sa.get("/")[1])
        self.assertIn("Approved", sa.get("/admin/testimonials")[1])

    def test_testimonial_crud_and_rating(self):
        sa = self._admin_client()
        sa.post("/admin/testimonials/new", {"name": "Review Test", "quote": "Useful service", "rating": "3.5"}, csrf_from="/admin/testimonials/new")
        listing = sa.get("/admin/testimonials")[1]
        self.assertIn("Review Test", listing)
        with closing(sqlite3.connect(self.root / "eastwood.db")) as db:
            record = db.execute("SELECT id FROM testimonials WHERE name='Review Test'").fetchone()[0]
        sa.post(f"/admin/testimonials/{record}", {"approved": "1"}, csrf_from=f"/admin/testimonials/{record}")
        self.assertIn("3.5 / 5", sa.get(f"/admin/testimonials/{record}")[1])
        self.assertIn("3.5 / 5", sa.get("/")[1])
        self.assertIn('name="rating"', sa.get(f"/admin/testimonials/{record}/edit")[1])
        sa.post(f"/admin/testimonials/{record}", {"quote": "Updated review", "rating": "4"}, csrf_from=f"/admin/testimonials/{record}/edit")
        self.assertNotIn("Updated review", sa.get("/")[1])
        self.assertIn("Pending", sa.get(f"/admin/testimonials/{record}")[1])
        sa.post(f"/admin/testimonials/{record}/delete", {}, csrf_from=f"/admin/testimonials/{record}/edit")
        self.assertNotIn("Review Test", sa.get("/admin/testimonials")[1])


if __name__ == "__main__":
    unittest.main()
