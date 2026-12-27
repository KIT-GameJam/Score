import base64
import hashlib
import json
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.test import TestCase, override_settings

from jams.models import User

from . import itch


@override_settings(ITCH_CLIENT_ID="score-test-client")
class ItchLoginTests(TestCase):
    def get(self, url, params=None):
        return self.client.get(url, params, secure=True, HTTP_HOST=settings.SITE_HOST)

    def start(self):
        response = self.get("/auth/login")
        self.assertIn("no-store", response["Cache-Control"])
        dest = urlsplit(response.url)
        self.assertEqual(
            (dest.scheme, dest.netloc, dest.path), ("https", "itch.io", "/user/oauth")
        )
        query = {key: values[0] for key, values in parse_qs(dest.query).items()}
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
        self.assertNotIn("code_verifier", query)
        self.assertNotIn("client_secret", query)
        conn = connection.return_value
        reply = conn.getresponse.return_value
        reply.status = 200
        reply.read.side_effect = [
            b'{"access_token":"private-token"}',
            b'{"user":{"id":42,"username":"same"}}',
        ]
        params = {"state": query["state"], "code": "short-lived"}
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
            "/auth/callback", {"code": "ok", "state": self.start()["state"]}
        )
        self.assertEqual(response.url, itch.FAILED)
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
        expired = self.start()
        with patch("gateway.itch.time.time", return_value=10**10):
            self.assertEqual(
                self.get(
                    "/auth/callback", {"code": "ok", "state": expired["state"]}
                ).url,
                itch.FAILED,
            )
        denied = self.get(
            "/auth/callback", {"error": "access_denied", "state": self.start()["state"]}
        )
        self.assertEqual(denied.url, "/dashboard?error=login_cancelled")
        profile.assert_not_called()

    @patch("gateway.itch._profile", return_value=(32, "Ada"))
    def test_denial_from_stale_tab_does_not_cancel_current_login(self, profile):
        first, current = self.start(), self.start()
        denial = self.get(
            "/auth/callback", {"state": first["state"], "error": "access_denied"}
        )
        self.assertEqual(denial.url, itch.FAILED)
        profile.assert_not_called()
        success = self.get("/auth/callback", {"state": current["state"], "code": "ok"})
        self.assertEqual(success.url, "/dashboard")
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
