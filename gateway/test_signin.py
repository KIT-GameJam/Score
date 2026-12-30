from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.http import HttpResponse
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from jams.models import User

from .models import LoginWindow


@override_settings(ITCH_CLIENT_ID="score-test-client")
class SignInTests(TestCase):
    def setUp(self):
        self.site = {"secure": True, "HTTP_HOST": settings.SITE_HOST}

    @patch("gateway.signin.admin.site.login", return_value=HttpResponse())
    def test_limit_is_shared_across_tabs_but_separate_from_oauth(self, login):
        for _ in range(10):
            self.assertEqual(
                Client().post("/admin/login/", **self.site).status_code, 200
            )
        limited = self.client.post("/admin/login/", **self.site)
        self.assertEqual(limited.status_code, 429)
        self.assertIn(int(limited["Retry-After"]), range(1, 61))
        self.assertEqual(login.call_count, 10)
        self.assertEqual(self.client.get("/admin/login/", **self.site).status_code, 200)
        self.assertEqual(self.client.get("/auth/login", **self.site).status_code, 302)
        self.assertEqual(
            self.client.post(
                "/admin/login/", REMOTE_ADDR="192.0.2.1", **self.site
            ).status_code,
            200,
        )
        LoginWindow.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(
            self.client.post("/admin/login/", **self.site).status_code, 200
        )

    def test_admin_requires_csrf_before_counting(self):
        self.assertEqual(
            Client(enforce_csrf_checks=True)
            .post("/admin/login/", **self.site)
            .status_code,
            403,
        )
        self.assertFalse(LoginWindow.objects.exists())

    def test_restarting_anonymous_login_renews_cookie(self):
        self.client.get("/auth/login", **self.site)
        old = self.client.session.session_key
        response = self.client.get("/auth/login", **self.site)
        cookie = response.cookies[settings.SESSION_COOKIE_NAME]
        self.assertNotEqual(cookie.value, old)
        self.assertEqual(int(cookie["max-age"]), 600)
        self.assertFalse(Session.objects.filter(pk=old).exists())

    @patch("gateway.itch._profile", return_value=(32, "Ada"))
    def test_stale_requests_cannot_expire_a_newer_login_cookie(self, profile):
        cookie = settings.SESSION_COOKIE_NAME
        self.client.get("/auth/login", **self.site)
        first = self.client.session
        old_state = first["itch_login"]["state"]
        stale = Client()
        stale.cookies[cookie] = first.session_key
        self.client.get("/auth/login", **self.site)
        late = stale.get(
            "/auth/callback",
            {"state": old_state, "code": "old"},
            **self.site,
        )
        self.assertNotIn(cookie, late.cookies)
        profile.assert_not_called()

        pending = self.client.session
        stale.cookies[cookie] = pending.session_key
        self.client.get(
            "/auth/callback",
            {"state": pending["itch_login"]["state"], "code": "current"},
            **self.site,
        )
        poll = stale.get("/api/session", **self.site)
        self.assertIsNone(poll.json()["user"])
        self.assertNotIn(cookie, poll.cookies)
        self.assertEqual(
            self.client.get("/api/session", **self.site).json()["user"]["name"], "Ada"
        )
        # Explicit logout must still delete the browser cookie and the row.
        signed_in = self.client.session.session_key
        logout = self.client.post("/api/logout", **self.site)
        self.assertEqual(logout.cookies[cookie]["max-age"], 0)
        self.assertFalse(Session.objects.filter(pk=signed_in).exists())

    @patch("gateway.itch._profile")
    def test_admin_sign_in_supersedes_pending_or_cancelled_oauth(self, profile):
        user = User.objects.create_superuser(username="admin", password="test-password")
        for cancel in (True, False):
            with self.subTest(cancel=cancel):
                client = Client()
                client.get("/auth/login", **self.site)
                state = client.session["itch_login"]["state"]
                if cancel:
                    client.get(
                        "/auth/callback",
                        {"state": state, "error": "access_denied"},
                        **self.site,
                    )
                response = client.post(
                    "/admin/login/",
                    {"username": user.username, "password": "test-password"},
                    **self.site,
                )
                self.assertEqual(response.status_code, 302)
                self.assertEqual(
                    client.session.get_expiry_age(), settings.SESSION_COOKIE_AGE
                )
                client.get(
                    "/auth/callback", {"state": state, "code": "old"}, **self.site
                )
                self.assertEqual(client.session["_auth_user_id"], str(user.pk))
                profile.assert_not_called()

    def test_anonymous_attempt_lifetime_and_cleanup(self):
        self.client.get("/auth/login", **self.site)
        self.assertEqual(self.client.session.get_expiry_age(), 600)
        Session.objects.update(expire_date=timezone.now() - timedelta(seconds=1))
        LoginWindow.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        cache.delete("purge-expired-logins")
        other = Client(REMOTE_ADDR="192.0.2.2")
        response = other.get("/auth/login", **self.site)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Session.objects.get().session_key, other.session.session_key)
        self.assertEqual(LoginWindow.objects.count(), 1)
        LoginWindow.objects.update(attempts=120)
        response = Client(REMOTE_ADDR="192.0.2.2").get("/auth/login", **self.site)
        self.assertEqual(response.status_code, 429)
        self.assertEqual(Session.objects.count(), 1)

    @patch("gateway.itch._profile", return_value=(32, "Ada"))
    def test_successful_login_and_subsequent_attempt_keep_normal_session(self, profile):
        self.client.get("/auth/login", **self.site)
        state = self.client.session["itch_login"]["state"]
        response = self.client.get(
            "/auth/callback", {"state": state, "code": "test"}, **self.site
        )
        self.assertEqual(response.url, "/dashboard")
        self.assertEqual(
            self.client.session.get_expiry_age(), settings.SESSION_COOKIE_AGE
        )
        self.client.get("/auth/login", **self.site)
        self.assertEqual(
            self.client.session.get_expiry_age(), settings.SESSION_COOKIE_AGE
        )
