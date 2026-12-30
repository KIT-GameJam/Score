from datetime import timedelta
from unittest import skipUnless
from unittest.mock import patch

from django.conf import settings
from django.db import connection
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from jams import services
from jams.models import GameKey, Jam, Participation, Player, User
from jams.tests.base import race

from .game import scope


class GameAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(username="owner")
        cls.jam = Jam.objects.create(name="Winter")
        cls.game = services.register_game(cls.owner, cls.jam, "Go")
        cls.dev = services.rotate_key(cls.owner, cls.game, "development")
        cls.prod = services.rotate_key(cls.owner, cls.game, "production")

    def setUp(self):
        self.api = Client(
            enforce_csrf_checks=True,
            HTTP_HOST=settings.API_HOST,
            HTTP_ORIGIN="https://games.example",
            HTTP_X_API_KEY=self.dev,
        )

    def get(self, path, **headers):
        return self.api.get("/v1/" + path, secure=True, **headers)

    def post(self, path, body, **headers):
        return self.api.post(
            "/v1/" + path, body, secure=True, content_type="application/json", **headers
        )

    def assert_cors(self, response):
        self.assertEqual(response["Access-Control-Allow-Origin"], "*")
        self.assertNotIn("Access-Control-Allow-Credentials", response)
        self.assertEqual(response["Access-Control-Expose-Headers"], "Retry-After")
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertFalse(response.cookies)

    def assert_error(self, response, status, code):
        self.assertEqual(response.status_code, status, response.content)
        self.assert_cors(response)
        self.assertEqual(response.json()["error"]["code"], code)
        self.assertTrue(response.json()["error"]["message"])
        self.assertNotContains(response, self.dev, status_code=status)

    def test_lookup_confirm_retry_and_progress(self):
        unknown = self.get("player?name=Alex")
        self.assert_cors(unknown)
        expected = {
            "name": "ALEX",
            "exists_in_jam": False,
            "played_this_game": False,
            "progress": None,
            "highscore": None,
        }
        self.assertEqual(unknown.json(), expected)
        self.assertFalse(Player.objects.exists())
        known = dict(expected, exists_in_jam=True, played_this_game=True, progress=0)
        self.assertEqual(self.post("player/confirm", {"name": "alex"}).json(), known)
        for value, updated, best in [
            (20, True, 20),
            (30, True, 30),
            (30, False, 30),
            (10, False, 30),
        ]:
            response = self.post("progress", {"name": "aLEX", "progress": value})
            self.assert_cors(response)
            self.assertEqual(response.json(), {"updated": updated, "progress": best})
        self.assertEqual(
            self.post("player/confirm", {"name": "Alex"}).json(),
            dict(known, progress=30),
        )
        self.assertEqual(
            self.get("player?name=alex", HTTP_X_API_KEY=self.prod).json(), expected
        )
        self.assertEqual(Participation.objects.count(), 1)

    def test_valid_first_results_including_zero(self):
        for path, data, field in [
            ("progress", {"progress": 0}, "progress"),
            ("highscore", {"value": 0}, "highscore"),
        ]:
            with self.subTest(path=path):
                data["name"] = path
                self.assertEqual(
                    self.post(path, data).json(), {"updated": True, field: 0}
                )
                self.assertEqual(
                    self.post(path, data).json(), {"updated": False, field: 0}
                )
                self.assertTrue(
                    self.get("player?name=" + path).json()["played_this_game"]
                )

    def test_reject_invalid_submissions_without_side_effects(self):
        for path, field, values in [
            ("progress", "progress", [-1, 101, 42.0, 3.14, True, "8", None]),
            ("highscore", "value", [False, 1.5, 2**53, -(2**53), "0"]),
            ("achievement", "achievement", ["unknown", "", "a b", 42]),
            ("player/confirm", "name", ["ßa7", "AA", " abc", "A" * 33, "abc\n", 123]),
        ]:
            for value in values:
                with self.subTest(path=path, value=value):
                    self.assert_error(
                        self.post(path, {"name": "Ada", field: value}),
                        400,
                        "invalid_input",
                    )
        self.assert_error(self.post("progress", "{"), 400, "invalid_input")
        self.assert_error(self.post("progress", {}), 400, "invalid_input")
        self.assert_error(self.post("progress", " " * 4097), 413, "body_too_large")
        self.assert_error(self.post("progress", " " * 4096), 400, "invalid_input")
        self.assert_error(
            self.api.post(
                "/v1/progress", {"name": "Alex", "progress": 20}, secure=True
            ),
            400,
            "invalid_input",
        )
        self.assertFalse(Player.objects.exists())

    def test_key_scope_and_website_session_cannot_be_substituted(self):
        self.api.force_login(self.owner)
        for key in ["", "invalid", "x" * 43]:
            self.assert_error(
                self.get("player?name=Alex", HTTP_X_API_KEY=key), 401, "invalid_key"
            )
        for field in ["game", "game_id", "environment"]:
            self.assert_error(
                self.post("player/confirm", {"name": "Alex", field: "other"}),
                400,
                "invalid_input",
            )
            self.assert_error(
                self.get("player?name=Alex&" + field + "=other"), 400, "invalid_input"
            )
        self.assert_error(self.get("player?name=Alex&name=Bert"), 400, "invalid_input")
        new_key = services.rotate_key(self.owner, self.game, "development")
        self.assert_error(
            self.post("player/confirm", {"name": "Alex"}), 401, "invalid_key"
        )
        self.assertEqual(
            self.get("player?name=Alex", HTTP_X_API_KEY=new_key).status_code, 200
        )
        services.revoke_key(self.owner, self.game, "development")
        self.assert_error(
            self.get("player?name=Alex", HTTP_X_API_KEY=new_key), 401, "invalid_key"
        )
        self.assertFalse(Player.objects.exists())

    def test_definition_scope_edit_and_idempotent_unlock(self):
        other = services.register_game(
            self.owner, Jam.objects.create(name="Other"), "Go"
        )
        services.save_achievement(self.owner, other, "hidden", "Hidden")
        services.save_achievement(self.owner, self.game, "beat", "First")
        data = {"name": "Kim", "achievement": "hidden"}
        self.assert_error(self.post("achievement", data), 400, "invalid_input")
        self.assertFalse(Player.objects.exists())
        data["achievement"] = "beat"
        self.assertEqual(
            self.post("achievement", data).json(),
            {"updated": True, "unlocked": True, "achievement": "beat"},
        )
        services.save_achievement(
            self.owner, self.game, "beat", "New", "Win", create=False
        )
        self.assertEqual(
            self.get("achievements").json(),
            {
                "achievements": [
                    {"achievement": "beat", "name": "New", "description": "Win"}
                ]
            },
        )
        self.assertEqual(
            self.post("achievement", data).json(),
            {"updated": False, "unlocked": True, "achievement": "beat"},
        )
        self.assertTrue(self.get("player?name=KIM").json()["played_this_game"])

    def test_disabled_owner_and_revocation_after_authentication(self):
        User.objects.filter(pk=self.owner.pk).update(is_active=False)
        self.assert_error(self.get("achievements"), 401, "invalid_key")
        self.assert_error(
            self.post("player/confirm", {"name": "Ada"}), 401, "invalid_key"
        )
        User.objects.filter(pk=self.owner.pk).update(is_active=True)
        services.save_achievement(self.owner, self.game, "win", "Win")

        def revoke_before_write(request):
            services.revoke_key(self.owner, self.game, "development")
            return scope(request)

        for path, body in (
            ("player/confirm", {}),
            ("progress", {"progress": 10}),
            ("highscore", {"value": 20}),
            ("achievement", {"achievement": "win"}),
        ):
            key = services.rotate_key(self.owner, self.game, "development")
            with (
                self.subTest(path=path),
                patch("gateway.game.scope", side_effect=revoke_before_write),
            ):
                response = self.post(path, {"name": "Ada", **body}, HTTP_X_API_KEY=key)
                self.assert_error(response, 401, "invalid_key")
        self.assertFalse(Player.objects.exists())

    def test_player_limit_is_per_game_and_environment_and_keeps_existing_names(self):
        people = Player.objects.bulk_create(
            Player(jam=self.jam, name=f"P{i:04}", environment="development")
            for i in range(999)
        )
        Participation.objects.bulk_create(
            Participation(game=self.game, player=p) for p in people
        )
        self.assertEqual(self.post("player/confirm", {"name": "Ada"}).status_code, 200)
        services.save_achievement(self.owner, self.game, "win", "Win")
        for path, body in (
            ("player/confirm", {}),
            ("progress", {"progress": 10}),
            ("highscore", {"value": 20}),
            ("achievement", {"achievement": "win"}),
        ):
            with self.subTest(path=path):
                self.assert_error(
                    self.post(path, {"name": "New", **body}), 403, "player_limit"
                )
                self.assertEqual(
                    self.post(path, {"name": "ADA", **body}).status_code, 200
                )
        self.assertFalse(self.get("player?name=New").json()["exists_in_jam"])
        self.assertFalse(Player.objects.filter(name="NEW").exists())
        self.assertEqual(
            self.post(
                "player/confirm", {"name": "New"}, HTTP_X_API_KEY=self.prod
            ).status_code,
            200,
        )
        other = services.register_game(
            User.objects.create_user(username="other"), self.jam, "Other"
        )
        self.assertTrue(
            services.confirm(other, "development", "New")["played_this_game"]
        )
        self.assert_error(
            self.post("player/confirm", {"name": "New"}), 403, "player_limit"
        )
        Participation.objects.filter(player__name="ADA").update(
            removed_at=timezone.now()
        )
        self.assert_error(
            self.post("player/confirm", {"name": "Bob"}), 403, "player_limit"
        )
        self.assertEqual(self.post("player/confirm", {"name": "Ada"}).status_code, 200)

    def test_global_ranks_across_pages(self):
        services.configure_game(self.owner, self.game, "time_ms", "lower")
        for name, value in [("Ann", 10), ("Ben", 20), ("Cat", 20), ("Dan", 30)]:
            self.post("highscore", {"name": name, "value": value})
        self.assertEqual(
            self.get("leaderboard?offset=2&limit=2").json(),
            {
                "unit": "time_ms",
                "direction": "lower",
                "total": 4,
                "entries": [
                    {"rank": 2, "name": "CAT", "value": 20},
                    {"rank": 4, "name": "DAN", "value": 30},
                ],
            },
        )
        self.assertEqual(len(self.get("leaderboard").json()["entries"]), 4)
        for query in [
            "limit=101",
            "limit=-1",
            "limit=0",
            "limit=",
            "limit=2.2",
            "offset=-1",
            "offset=1&offset=2",
        ]:
            with self.subTest(query=query):
                self.assert_error(
                    self.get("leaderboard?" + query), 400, "invalid_input"
                )

    @override_settings(GAME_REQUESTS_PER_MINUTE=2)
    def test_preflight_and_shared_quota(self):
        preflight = self.api.options(
            "/v1/progress",
            secure=True,
            HTTP_X_API_KEY="",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="x-api-key,content-type,x-unity-version",
        )
        self.assertEqual(preflight.status_code, 204)
        self.assert_cors(preflight)
        self.assertIn("X-API-Key", preflight["Access-Control-Allow-Headers"])
        self.assertIn("X-Unity-Version", preflight["Access-Control-Allow-Headers"])
        self.assertEqual(self.get("achievements").status_code, 200)
        self.assertEqual(self.post("player/confirm", {"name": "ABC"}).status_code, 200)
        limited = self.client.get(
            "/v1/leaderboard",
            HTTP_HOST=settings.API_HOST,
            HTTP_X_API_KEY=self.dev,
            secure=True,
        )
        self.assert_error(limited, 429, "rate_limited")
        self.assertIn(int(limited["Retry-After"]), range(1, 61))
        replacement = services.rotate_key(self.owner, self.game, "development")
        self.assert_error(
            self.get("leaderboard", HTTP_X_API_KEY=replacement), 429, "rate_limited"
        )
        services.revoke_key(self.owner, self.game, "development")
        replacement = services.rotate_key(
            self.owner, self.game, "development", replace=False
        )
        self.assert_error(
            self.get("achievements", HTTP_X_API_KEY=replacement), 429, "rate_limited"
        )
        self.assertEqual(
            self.get("leaderboard", HTTP_X_API_KEY=self.prod).status_code, 200
        )
        GameKey.objects.filter(environment="development").update(
            window_start=timezone.now() - timedelta(minutes=1)
        )
        self.assertEqual(
            self.get("leaderboard", HTTP_X_API_KEY=replacement).status_code, 200
        )

    def test_game_cors_scoped_to_api_and_safe_errors(self):
        for host, path in [
            (settings.SITE_HOST, "/v1/progress"),
            (settings.API_HOST, "/health"),
            (settings.API_HOST, "/api/session"),
        ]:
            response = self.client.options(path, secure=True, HTTP_HOST=host)
            self.assertNotIn("Access-Control-Allow-Origin", response)
        self.assertEqual(
            self.get("leaderboard", HTTP_HOST=settings.SITE_HOST).status_code, 404
        )
        self.assert_error(self.get("missing"), 404, "not_found")
        self.assert_error(self.get("progress"), 405, "method_not_allowed")
        with (
            patch(
                "gateway.game.services.lookup",
                side_effect=RuntimeError("private message"),
            ),
            self.assertLogs("django.request", level="ERROR"),
        ):
            failure = self.get("player?name=Alex")
        self.assert_error(failure, 500, "internal_error")
        self.assertNotContains(failure, "private message", status_code=500)

    def test_moderated_name_reserved_and_game_keys_deactivated(self):
        self.post("player/confirm", {"name": "Ada"})
        Player.objects.update(removed_at=timezone.now())
        self.assert_error(self.get("player?name=ada"), 403, "name_unavailable")
        self.assert_error(
            self.post("progress", {"name": "ADA", "progress": 99}),
            403,
            "name_unavailable",
        )
        Jam.objects.update(removed_at=timezone.now())
        self.assert_error(self.get("leaderboard"), 401, "invalid_key")


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row locks")
class ConcurrentQuotaTests(TransactionTestCase):
    def test_rotation_keeps_every_accepted_request_in_the_new_counter(self):
        owner = User.objects.create_user(username="tester")
        game = services.register_game(owner, Jam.objects.create(name="Jam"), "Go")
        key = services.rotate_key(owner, game, "development")

        def request_or_rotate(operation):
            if operation == "rotate":
                services.rotate_key(owner, game, "development")
                return None
            return (
                Client()
                .get(
                    "/v1/achievements",
                    secure=True,
                    HTTP_HOST=settings.API_HOST,
                    HTTP_X_API_KEY=key,
                )
                .status_code
            )

        codes = race(request_or_rotate, "read", "rotate", "read", "read")
        self.assertTrue(set(codes) <= {200, 401, None})
        self.assertEqual(GameKey.objects.active().get().requests, codes.count(200))

    @override_settings(GAME_REQUESTS_PER_MINUTE=2)
    def test_clients_share_a_counter_across_concurrent_requests(self):
        owner = User.objects.create_user(username="tester")
        game = services.register_game(owner, Jam.objects.create(name="Jam"), "Go")
        key = services.rotate_key(owner, game, "development")

        def lookup(name):
            return (
                Client()
                .get(
                    "/v1/player",
                    {"name": name},
                    secure=True,
                    HTTP_HOST=settings.API_HOST,
                    HTTP_X_API_KEY=key,
                )
                .status_code
            )

        statuses = race(lookup, "Ann", "Ben", "Cat", "Dan")
        self.assertCountEqual(statuses, [200, 200, 429, 429])
        self.assertEqual(GameKey.objects.get().requests, 2)
