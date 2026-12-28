import base64
import hashlib
import json
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.db import connection
from django.test import Client, TestCase, TransactionTestCase, override_settings

from jams.models import User
from jams.tests.base import race

from . import itch


@override_settings(ITCH_CLIENT_ID="score-test-client")
class ItchLoginTests(TestCase):
    def get(self, url, params=None):
        return self.client.get(url, params, secure=True, HTTP_HOST=settings.SITE_HOST)

    def start(self, **params):
        response = self.get("/auth/login", params)
        self.assertIn("no-store", response["Cache-Control"])
        dest = urlsplit(response.url)
        self.assertEqual(
            (dest.scheme, dest.netloc, dest.path), ("https", "itch.io", "/user/oauth")
        )
        query = {key: values[0] for key, values in parse_qs(dest.query).items()}
        self.assertEqual(
            set(query),
            {
                "client_id",
                "response_type",
                "redirect_uri",
                "scope",
                "code_challenge",
                "code_challenge_method",
                "state",
            },
        )
        self.assertEqual(query["client_id"], settings.ITCH_CLIENT_ID)
        self.assertEqual(query["response_type"], "code")
        self.assertEqual(
            query["redirect_uri"], f"https://{settings.SITE_HOST}/auth/callback"
        )
        self.assertEqual(query["scope"], "profile:me")
        self.assertEqual(query["code_challenge_method"], "S256")
        return query

    @override_settings(ITCH_CLIENT_ID="")
    def test_unconfigured_login_is_disabled(self):
        self.assertFalse(self.get("/api/session").json()["login_available"])
        self.assertEqual(self.get("/auth/login").url, itch.FAILED)
        self.assertNotIn(itch.SESSION_KEY, self.client.session)

    @patch("gateway.itch.HTTPSConnection")
    def test_pkce_uses_the_same_callback_and_never_stores_the_token(self, connection):
        admin = User.objects.create_superuser(username="same")
        query = self.start()
        conn = connection.return_value
        reply = conn.getresponse.return_value
        reply.status = 200
        reply.read.side_effect = [
            b'{"access_token":"private-token"}',
            b'{"user":{"id":42,"username":"same"}}',
        ]
        params = {"state": query["state"], "code": "short-lived", "jam": "5"}
        response = self.get("/auth/callback", params)
        self.assertEqual(response.url, "/dashboard")
        self.assertEqual(response["Referrer-Policy"], "no-referrer")
        connection.assert_called_with("api.itch.io", timeout=5)
        exchange, profile = conn.request.call_args_list
        self.assertEqual(exchange.args, ("POST", "/oauth/token"))
        self.assertEqual(
            exchange.kwargs["headers"],
            {"Content-Type": "application/x-www-form-urlencoded"},
        )
        payload = {k: v[0] for k, v in parse_qs(exchange.kwargs["body"]).items()}
        verifier = payload.pop("code_verifier")
        self.assertTrue(43 <= len(verifier) <= 128)
        digest = hashlib.sha256(verifier.encode()).digest()
        self.assertEqual(
            base64.urlsafe_b64encode(digest).decode().rstrip("="),
            query["code_challenge"],
        )
        self.assertEqual(
            payload,
            {
                "client_id": settings.ITCH_CLIENT_ID,
                "code": "short-lived",
                "grant_type": "authorization_code",
                "redirect_uri": query["redirect_uri"],
            },
        )
        self.assertEqual(profile.args, ("GET", "/profile"))
        self.assertEqual(
            profile.kwargs["headers"], {"Authorization": "Bearer private-token"}
        )
        user = User.objects.get(itch_id=42)
        self.assertNotEqual(user.pk, admin.pk)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(
            self.get("/api/session").json()["user"], {"name": "same", "staff": False}
        )
        self.assertNotIn("private-token", json.dumps(dict(self.client.session)))
        self.assertNotIn(itch.SESSION_KEY, self.client.session)
        self.assertEqual(self.get("/auth/callback", params).url, itch.FAILED)
        self.assertEqual(connection.call_count, 2)

    @patch("gateway.itch._profile", return_value=(32, "Ada"))
    def test_jam_is_server_side_and_login_rotates_the_session_and_csrf_token(
        self, profile
    ):
        self.get("/api/session")
        csrf = self.client.cookies[settings.CSRF_COOKIE_NAME].value
        query = self.start(jam=4, next="https://example.org/")
        session = self.client.session
        self.assertEqual(session[itch.SESSION_KEY]["jam_id"], 4)
        params = {
            "state": query["state"],
            "code": "ok",
            "jam": "5",
            "next": "//example.org/",
        }
        self.assertEqual(self.get("/auth/callback", params).url, "/dashboard/jams/4")
        self.assertNotEqual(self.client.session.session_key, session.session_key)
        self.assertNotEqual(self.client.cookies[settings.CSRF_COOKIE_NAME].value, csrf)
        self.assertEqual(self.get("/api/session").json()["user"]["name"], "Ada")
        self.assertNotIn(itch.SESSION_KEY, self.client.session)
        self.assertEqual(self.get("/auth/callback", params).url, itch.FAILED)
        profile.assert_called_once()

    def test_invalid_or_duplicate_jams_do_not_replace_a_pending_login(self):
        current = self.start(jam=2**53 - 1)
        for jam in (
            "",
            "0",
            "-1",
            "+1",
            "04",
            " 4",
            "4\n",
            "４",
            "4.0",
            "4/5",
            "https://example.org",
            "9" * 5000,
            str(2**53),
            ["4", "4"],
            ["4", "5"],
        ):
            with self.subTest(jam=jam):
                self.assertEqual(self.get("/auth/login", {"jam": jam}).url, itch.FAILED)
        response = self.get(
            "/auth/callback", {"state": current["state"], "error": "access_denied"}
        )
        self.assertEqual(
            response.url, f"/dashboard/jams/{2**53 - 1}?error=login_cancelled"
        )
        self.assertNotIn(itch.SESSION_KEY, self.client.session)

    @patch("gateway.itch._profile", side_effect=TimeoutError)
    def test_matching_errors_and_ambiguous_callbacks_return_to_the_same_jam(
        self, profile
    ):
        for params in (
            {},
            {"error": "server_error"},
            {"code": ["bad", "ok"]},
            {"error": ["server_error", "access_denied"]},
            {"code": "ok", "error": "access_denied"},
            {"code": "timeout"},
        ):
            with self.subTest(params=params):
                query = self.start(jam=1)
                response = self.get(
                    "/auth/callback", {"state": query["state"], **params}
                )
                self.assertEqual(response.url, "/dashboard/jams/1?error=login_failed")
                self.assertNotIn(itch.SESSION_KEY, self.client.session)
                self.assertIsNone(self.get("/api/session").json()["user"])
        profile.assert_called_once()
        self.assertEqual(profile.call_args.args[0], "timeout")

    @patch("gateway.itch._profile")
    def test_existing_identity_reused_after_rename_and_disabled_accounts_rejected(
        self, profile
    ):
        user = User.objects.create_user(
            username="local", itch_id=101, itch_username="Old"
        )
        profile.return_value = (101, "New")
        response = self.get(
            "/auth/callback", {"code": "ok", "state": self.start()["state"]}
        )
        self.assertEqual(response.url, "/dashboard")
        self.assertEqual(User.objects.count(), 1)
        user.refresh_from_db()
        self.assertEqual(user.itch_username, "New")
        self.client.logout()
        user.is_active = False
        user.save()
        response = self.get(
            "/auth/callback", {"code": "ok", "state": self.start(jam=4)["state"]}
        )
        self.assertEqual(response.url, "/dashboard/jams/4?error=login_failed")
        self.assertIsNone(self.get("/api/session").json()["user"])

    @patch("gateway.itch._profile")
    def test_mismatched_expired_cancelled_and_missing_attempts_never_exchange(
        self, profile
    ):
        self.assertEqual(self.get("/auth/callback", {"code": "ok"}).url, itch.FAILED)
        first = self.start()
        second = self.start()
        self.assertNotEqual(first["state"], second["state"])
        self.assertNotEqual(first["code_challenge"], second["code_challenge"])
        self.assertEqual(
            self.get("/auth/callback", {"code": "ok", "state": first["state"]}).url,
            itch.FAILED,
        )
        expired = self.start(jam=4)
        with patch("gateway.itch.time.time", return_value=10**10):
            self.assertEqual(
                self.get(
                    "/auth/callback", {"code": "ok", "state": expired["state"]}
                ).url,
                "/dashboard/jams/4?error=login_failed",
            )
        self.assertNotIn(itch.SESSION_KEY, self.client.session)
        denied = self.get(
            "/auth/callback", {"error": "access_denied", "state": self.start()["state"]}
        )
        self.assertEqual(denied.url, "/dashboard?error=login_cancelled")
        profile.assert_not_called()

    @patch("gateway.itch._profile", return_value=(32, "Ada"))
    def test_denial_from_stale_tab_does_not_cancel_current_login(self, profile):
        first, current = self.start(jam=3), self.start(jam=4)
        denial = self.get(
            "/auth/callback", {"state": first["state"], "error": "access_denied"}
        )
        self.assertEqual(denial.url, itch.FAILED)
        ambiguous = self.get(
            "/auth/callback",
            {"state": [first["state"], current["state"]], "code": "ok"},
        )
        self.assertEqual(ambiguous.url, itch.FAILED)
        profile.assert_not_called()
        success = self.get("/auth/callback", {"state": current["state"], "code": "ok"})
        self.assertEqual(success.url, "/dashboard/jams/4")
        self.assertEqual(self.get("/api/session").json()["user"]["name"], "Ada")
        self.assertNotIn(itch.SESSION_KEY, self.client.session)

    @patch("gateway.itch._request")
    def test_network_failure_and_invalid_profiles_fail_closed(self, send):
        for replies in [
            [TimeoutError()],
            [ValueError()],
            [{"access_token": ""}],
            [{"access_token": "a"}, {"user": {"id": True, "username": "Name"}}],
            [{"access_token": "a"}, {"user": {"id": 10, "username": "a" * 151}}],
            [{"access_token": "a"}, {"errors": ["oops"]}],
        ]:
            with self.subTest(replies=replies):
                send.side_effect = replies
                callback = self.get(
                    "/auth/callback", {"code": "ok", "state": self.start()["state"]}
                )
                self.assertEqual(callback.url, itch.FAILED)
                self.assertNotIn(itch.SESSION_KEY, self.client.session)
                self.assertFalse(User.objects.exists())

    @patch("gateway.itch._profile")
    def test_slower_callback_preserves_a_newer_login_during_exchange(self, profile):
        def overlap(code, attempt):
            self.start(jam=4)
            if code == "timeout":
                raise TimeoutError
            return 111, "Old"

        for code in ("ok", "timeout"):
            with self.subTest(code=code):
                self.client.logout()
                first = self.start(jam=3)
                profile.side_effect = overlap
                stale = self.get(
                    "/auth/callback", {"state": first["state"], "code": code}
                )
                self.assertEqual(stale.url, itch.FAILED)
                self.assertNotIn(settings.SESSION_COOKIE_NAME, stale.cookies)
                self.assertFalse(User.objects.filter(itch_id=111).exists())
                newer = self.client.session[itch.SESSION_KEY]
                self.assertEqual(newer["jam_id"], 4)
                profile.side_effect = None
                profile.return_value = (222, "Current")
                current = self.get(
                    "/auth/callback", {"state": newer["state"], "code": "second"}
                )
                self.assertEqual(current.url, "/dashboard/jams/4")
                self.assertEqual(
                    self.get("/api/session").json()["user"]["name"], "Current"
                )

    @patch("gateway.itch._profile")
    def test_slow_callback_cannot_undo_a_concurrent_logout(self, profile):
        def sign_out(code, attempt):
            self.client.logout()
            return 111, "Old"

        profile.side_effect = sign_out
        query = self.start(jam=3)
        stale = self.get("/auth/callback", {"state": query["state"], "code": "ok"})
        self.assertEqual(stale.url, itch.FAILED)
        self.assertNotIn(settings.SESSION_COOKIE_NAME, stale.cookies)
        self.assertIsNone(self.get("/api/session").json()["user"])
        self.assertFalse(User.objects.exists())


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row locks")
@override_settings(ITCH_CLIENT_ID="score-test-client")
class ConcurrentLoginTests(TransactionTestCase):
    @patch("gateway.itch._profile")
    def test_only_one_callback_consumes_a_shared_login_attempt(self, profile):
        opts = {"secure": True, "HTTP_HOST": settings.SITE_HOST}
        self.client.get("/auth/login", {"jam": 4}, **opts)
        session = self.client.session
        state = session[itch.SESSION_KEY]["state"]
        both_exchanging = Barrier(2, timeout=10)

        def exchange(code, attempt):
            # Both calls must reach the provider without holding a row lock.
            both_exchanging.wait()
            return 222, "Ada"

        def complete(code):
            tab = Client()
            tab.cookies[settings.SESSION_COOKIE_NAME] = session.session_key
            response = tab.get("/auth/callback", {"state": state, "code": code}, **opts)
            return response.url, settings.SESSION_COOKIE_NAME in response.cookies

        profile.side_effect = exchange
        self.assertCountEqual(
            race(complete, "first", "second"),
            [("/dashboard/jams/4", True), (itch.FAILED, False)],
        )
        self.assertEqual(User.objects.count(), 1)
