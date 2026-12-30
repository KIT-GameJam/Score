from unittest.mock import patch

from django.conf import settings
from django.test import Client
from django.utils import timezone

from integrations import TARGETS
from jams import services
from jams.models import GameKey, Jam, Participation, Player, Unlock
from jams.tests.base import DEV, PROD, JamCase


class WebsiteCase(JamCase):
    def setUp(self):
        self.site = Client(enforce_csrf_checks=True, HTTP_HOST=settings.SITE_HOST)
        self.root = f"/api/dashboard/games/{self.game.pk}"

    def get(self, path, **headers):
        return self.site.get(path, secure=True, **headers)

    def post(self, path, data, **headers):
        options = {
            "HTTP_X_CSRFTOKEN": self.site.cookies["csrftoken"].value,
            "HTTP_ORIGIN": f"https://{settings.SITE_HOST}",
        }
        options.update(headers)
        return self.site.post(
            path, data, secure=True, content_type="application/json", **options
        )

    def login(self, user):
        self.site.force_login(user)
        return self.get("/api/session").json()


class DashboardTests(WebsiteCase):
    def test_authentication_and_host_boundaries(self):
        session = self.get("/api/session")
        self.assertIsNone(session.json()["user"])
        self.assertIn("no-store", session["Cache-Control"])
        self.assertIn("csrftoken", session.cookies)
        self.assertEqual(self.get("/api/dashboard").status_code, 401)
        self.assertEqual(self.post("/api/dashboard/games", {}).status_code, 401)
        key = services.rotate_key(self.owner, self.game, DEV)
        self.assertEqual(
            self.get("/api/dashboard", HTTP_X_API_KEY=key).status_code, 401
        )
        self.assertEqual(
            self.login(self.owner)["user"], {"name": "dev", "staff": False}
        )
        for path in [
            "/api/session",
            "/api/dashboard",
            "/api/jams",
            "/auth/login",
            "/auth/callback",
        ]:
            self.assertEqual(
                self.get(path, HTTP_HOST=settings.API_HOST).status_code, 404
            )
        for headers in [
            {"HTTP_X_CSRFTOKEN": ""},
            {"HTTP_ORIGIN": "https://other.invalid"},
        ]:
            response = self.post(
                self.root + "/keys",
                {"action": "rotate", "environment": PROD},
                **headers,
            )
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.json()["error"]["code"], "forbidden")
        self.assertFalse(GameKey.objects.filter(environment=PROD).exists())
        self.assertEqual(self.post("/api/logout", {}).json(), {"ok": True})
        self.assertIsNone(self.get("/api/session").json()["user"])

    def test_owner_scope_and_downloads(self):
        key = services.rotate_key(self.owner, self.game, DEV)
        self.login(self.other)
        response = self.get("/api/dashboard")
        self.assertEqual([g["id"] for g in response.json()["games"]], [self.second.pk])
        self.assertNotContains(response, key[:8])
        for path, body in [
            ("settings", {"unit": "time_ms", "title": "New", "direction": "lower"}),
            ("achievements", {"identifier": "win", "name": "Win", "create": True}),
            ("keys", {"action": "revoke", "environment": DEV}),
            ("reset", {"environment": DEV, "scope": "full"}),
        ]:
            with self.subTest(path=path):
                self.assertEqual(
                    self.post(self.root + "/" + path, body).status_code, 404
                )
        self.assertEqual(self.get(self.root + "/clients/python").status_code, 404)
        self.assertIsNotNone(services.resolve_key(key))
        session = self.login(self.owner)
        for target, filename in TARGETS.items():
            reply = self.get(self.root + "/clients/" + target)
            self.assertEqual(
                reply["Content-Disposition"], f'attachment; filename="{filename}"'
            )
            self.assertContains(reply, session["api_base_url"])
            self.assertNotContains(reply, key)
            self.assertNotContains(reply, key[:8])
        self.assertEqual(self.get(self.root + "/clients/other").status_code, 404)

    def test_one_time_keys_revocation_and_rotation(self):
        self.login(self.owner)
        body = {"action": "create", "environment": DEV}
        response = self.post(self.root + "/keys", body)
        self.assertIn("no-store", response["Cache-Control"])
        key = response.json()["key"]
        self.assertIn(
            {"prefix": key[:8], "environment": DEV, "active": True},
            response.json()["game"]["keys"],
        )
        dashboard = self.get("/api/dashboard")
        self.assertNotContains(dashboard, key)
        self.assertNotContains(dashboard, GameKey.objects.get().digest)
        self.assertContains(dashboard, key[:8])
        rotated = self.post(self.root + "/keys", {**body, "action": "rotate"})
        replacement = rotated.json()["key"]
        self.assertIsNone(services.resolve_key(key))
        self.assertIsNotNone(services.resolve_key(replacement))
        revoked = self.post(self.root + "/keys", {**body, "action": "revoke"}).json()
        self.assertIsNone(revoked["key"])
        self.assertFalse(revoked["game"]["keys"])
        self.assertIsNone(services.resolve_key(replacement))

    def test_stale_create_does_not_replace_an_active_key(self):
        self.login(self.owner)
        path = self.root + "/keys"
        body = {"action": "create", "environment": PROD}
        original = self.post(path, body).json()["key"]
        stale = self.post(path, body)
        self.assertEqual(stale.status_code, 400)
        self.assertEqual(stale.json()["error"]["code"], "key_exists")
        self.assertNotIn("key", stale.json())
        self.assertEqual(services.resolve_key(original), GameKey.objects.get())

    def test_immediate_registration_and_configuration(self):
        self.login(self.owner)
        jam = Jam.objects.create(name="Autumn")
        data = {"title": "Flight", "jam_id": jam.pk}
        self.assertEqual(
            self.post(
                "/api/dashboard/games", {**data, "owner": self.other.pk}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.post("/api/dashboard/games", data).json()["jam"]["id"], jam.pk
        )
        self.assertEqual(
            self.post("/api/dashboard/games", data).json()["error"]["code"],
            "already_registered",
        )
        settings_data = {"title": "New", "unit": "survival_ms", "direction": "lower"}
        game = self.post(self.root + "/settings", settings_data).json()
        self.assertEqual({key: game[key] for key in settings_data}, settings_data)
        self.assertFalse(game["board_locked"])
        definition = {"identifier": "win", "name": "Win", "description": "Beat it!"}
        path = self.root + "/achievements"
        self.assertEqual(
            self.post(path, {**definition, "create": True}).json()["achievements"],
            [definition],
        )
        self.assertEqual(
            self.post(path, {**definition, "create": True}).json()["error"]["code"],
            "duplicate_achievement",
        )
        renamed = dict(definition, name="Victory")
        self.assertEqual(
            self.post(path, {**renamed, "create": False}).json()["achievements"],
            [renamed],
        )

    def test_five_definitions_per_game_including_hidden_ones(self):
        self.login(self.owner)
        path = self.root + "/achievements"
        data = {"create": True, "name": "Win"}
        for i in range(5):
            self.assertEqual(
                self.post(path, {**data, "identifier": str(i)}).status_code, 200
            )
        self.game.achievements.filter(identifier="1").update(removed_at=timezone.now())
        games = self.get("/api/dashboard").json()["games"]
        owned = next(g for g in games if g["id"] == self.game.pk)
        self.assertEqual(owned["achievement_count"], owned["achievement_limit"])
        self.assertEqual(owned["achievement_limit"], 5)
        self.assertEqual(len(owned["achievements"]), 4)
        response = self.post(path, {**data, "identifier": "six"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "achievement_limit")
        self.assertEqual(self.game.achievements.count(), 5)
        self.assertEqual(
            self.post(
                path, {"identifier": "0", "name": "Changed", "create": False}
            ).status_code,
            200,
        )

    def test_owner_resets_are_development_only(self):
        self.login(self.owner)
        services.save_achievement(self.owner, self.game, "one", "One")
        for environment in (DEV, PROD):
            services.submit_progress(self.game, environment, "Sam", 50)
            services.submit_highscore(self.game, environment, "Sam", 90)
            services.unlock(self.game, environment, "Sam", "one")
        reset = self.root + "/reset"
        config = {"title": "Game", "unit": "time_ms", "direction": "lower"}
        self.assertEqual(
            self.post(reset, {"scope": "full", "environment": PROD}).status_code, 400
        )
        self.assertTrue(
            self.post(reset, {"scope": "highscore", "environment": DEV}).json()[
                "board_locked"
            ]
        )
        self.assertEqual(services.lookup(self.game, DEV, "sam")["progress"], 50)
        self.assertIsNone(services.lookup(self.game, DEV, "sam")["highscore"])
        conflict = self.post(self.root + "/settings", config)
        self.assertEqual(conflict.status_code, 400)
        rejected = conflict.json()
        self.assertEqual(rejected["error"]["code"], "board_not_empty")
        self.assertTrue(rejected["board_locked"])
        self.assertEqual(
            (rejected["unit"], rejected["direction"]), ("points", "higher")
        )
        self.assertEqual(
            self.post(reset, {"scope": "full", "environment": DEV}).status_code, 200
        )
        self.assertFalse(services.lookup(self.game, DEV, "sam")["played_this_game"])
        self.assertEqual(services.lookup(self.game, PROD, "sam")["highscore"], 90)
        self.assertEqual(Unlock.objects.active().count(), 1)


class PublicTests(WebsiteCase):
    def setUp(self):
        super().setUp()
        self.jam_url = f"/api/jams/{self.jam.pk}"
        self.game_url = f"/api/games/{self.game.pk}"
        self.player_url = self.jam_url + "/players/"
        services.configure_game(self.owner, self.game, "time_ms", "lower")
        services.save_achievement(self.owner, self.game, "beat", "Win", "First")
        services.unlock(self.game, DEV, "Private", "beat")
        services.submit_highscore(self.game, DEV, "Private", 1)
        services.submit_progress(self.elsewhere, PROD, "Sam", 99)

    def test_paged_standings_and_name_search_keep_global_ranks(self):
        people = Player.objects.bulk_create(
            Player(jam=self.jam, name=f"P{i:03}", environment=PROD) for i in range(105)
        )
        # A tie for 100th spans two pages. Time is lower-is-better here.
        Participation.objects.bulk_create(
            Participation(
                game=self.game,
                player=player,
                progress=max(100 - i, 1),
                highscore=min(i, 99),
            )
            for i, player in enumerate(people)
        )
        for path, field in ((self.jam_url, "standings"), (self.game_url, "entries")):
            with self.subTest(path=path):
                first = self.get(path).json()
                self.assertEqual((len(first[field]), first["total"]), (100, 105))
                self.assertEqual(first[field][-1]["rank"], 100)
                last = self.get(path + "?page=2").json()
                self.assertEqual((len(last[field]), last["total"]), (5, 105))
                self.assertEqual(last[field][0]["name"], "P100")
                self.assertEqual(last[field][0]["rank"], 100)
                search = self.get(path + "?q=p10").json()
                self.assertEqual(search[field], last[field])
                self.assertEqual(search["total"], 5)
                for params, total in (("q=P10&page=2", 5), ("page=3", 105), ("q=ß", 0)):
                    empty = self.get(path + "?" + params).json()
                    self.assertEqual((empty[field], empty["total"]), ([], total))
                for page in ("-1", "0", "999999999999999999999", "bad"):
                    self.assertEqual(self.get(path + "?page=" + page).status_code, 400)

    def test_titles_sorted_without_case_or_diacritics(self):
        for game, title in ((self.game, "zebra"), (self.second, "Äpfel")):
            game.title = title
            game.save(update_fields=["title"])
            services.confirm(game, PROD, "Sam")
        for url in (self.jam_url, self.player_url + "SAM"):
            self.assertEqual(
                [g["title"] for g in self.get(url).json()["games"]], ["Äpfel", "zebra"]
            )

    def test_jam_registration_link_reflects_only_the_current_owner(self):
        response = self.get(self.jam_url)
        self.assertIn("no-store", response["Cache-Control"])
        anonymous = response.json()
        self.assertEqual(anonymous["registration"], "open")
        self.login(self.owner)
        self.assertEqual(
            self.get(self.jam_url).json(), {**anonymous, "registration": "owned"}
        )
        self.game.removed_at = timezone.now()
        self.game.save(update_fields=["removed_at"])
        for path in (self.jam_url, "/api/jams"):
            result = self.get(path).json()
            jam = (
                next(j for j in result["jams"] if j["id"] == self.jam.pk)
                if "jams" in result
                else result
            )
            self.assertEqual(jam["registration"], "unavailable")
            self.assertNotIn(
                self.game.title, [g["title"] for g in jam.get("games", [])]
            )
        self.assertEqual(self.post("/api/logout", {}).status_code, 200)
        self.assertEqual(self.get(self.jam_url).json()["registration"], "open")

    def test_empty_and_development_only_data_never_leak(self):
        jam = self.get(self.jam_url).json()
        self.assertEqual(jam["standings"], [])
        self.assertEqual([g["player_count"] for g in jam["games"]], [0, 0])
        game = self.get(self.game_url).json()
        self.assertEqual(game["entries"], [])
        self.assertIsNone(game["achievements"][0]["rarity"])
        for name in ("Private", "Sam", "Missing"):
            self.assertEqual(self.get(self.player_url + name).status_code, 404)
        self.assertEqual(self.get(self.player_url + "ab").status_code, 400)
        self.assertEqual(self.get("/api/jams/0").status_code, 404)

    def test_jam_and_player_read_models(self):
        services.submit_progress(self.game, PROD, "Sam", 60)
        services.submit_progress(self.second, PROD, "sam", 50)
        services.submit_highscore(self.game, PROD, "Sam", 0)
        services.unlock(self.game, PROD, "sAm", "beat")
        services.unlock(self.game, PROD, "Ana", "beat")
        services.confirm(self.game, PROD, "Ben")
        self.assertEqual(
            self.get("/api/jams").json()["jams"][-1],
            {
                "id": self.jam.pk,
                "name": "Winter",
                "registration": "open",
                "game_count": 2,
                "player_count": 3,
            },
        )
        jam = self.get(self.jam_url).json()
        self.assertEqual([g["player_count"] for g in jam["games"]], [3, 1])
        self.assertEqual(
            jam["standings"],
            [
                {"rank": 1, "name": "SAM", "total": 110},
                {"rank": 2, "name": "ANA", "total": 0},
                {"rank": 2, "name": "BEN", "total": 0},
            ],
        )
        game = self.get(self.game_url).json()
        self.assertEqual(game["entries"], [{"name": "SAM", "value": 0, "rank": 1}])
        self.assertEqual(game["direction"], "lower")
        self.assertEqual(game["unit"], "time_ms")
        self.assertAlmostEqual(game["achievements"][0]["rarity"], 200 / 3)
        profile = self.get(self.player_url + "SaM").json()
        self.assertEqual(profile["total"], 110)
        self.assertEqual(profile["name"], "SAM")
        self.assertEqual(profile["games"][0]["highscore"], 0)
        self.assertEqual(len(profile["games"]), 2)
        unlocked = self.get(self.player_url + "ana").json()["games"][0]
        self.assertIsNone(unlocked["highscore"])
        self.assertEqual(
            unlocked["achievements"],
            [{"identifier": "beat", "name": "Win", "description": "First"}],
        )

    def test_removed_entries_are_excluded_everywhere(self):
        services.unlock(self.game, PROD, "One", "beat")
        services.submit_highscore(self.game, PROD, "Two", 40)
        services.submit_progress(self.second, PROD, "Three", 80)
        Player.objects.filter(name="ONE").update(removed_at=timezone.now())
        Participation.objects.filter(player__name="TWO").update(
            removed_at=timezone.now()
        )
        self.second.removed_at = timezone.now()
        self.second.save()
        self.assertEqual(self.get(self.jam_url).json()["standings"], [])
        self.assertEqual(self.get("/api/jams").json()["jams"][-1]["player_count"], 0)
        self.assertEqual(self.get(self.game_url).json()["entries"], [])
        self.assertEqual(
            self.get(self.game_url).json()["achievements"][0]["unlocks"], 0
        )
        for name in ("One", "Two", "Three"):
            self.assertEqual(self.get(self.player_url + name).status_code, 404)
        Jam.objects.filter(pk=self.jam.pk).update(removed_at=timezone.now())
        self.assertEqual(self.get(self.jam_url).status_code, 404)
        self.assertEqual(self.get(self.game_url).status_code, 404)

    def test_server_error_keeps_diagnostics_private(self):
        with (
            patch(
                "gateway.public.queries.standings", side_effect=ValueError("private")
            ),
            self.assertLogs("django.request", level="ERROR"),
        ):
            result = self.get(self.jam_url)
        self.assertEqual(result.status_code, 500)
        self.assertEqual(result.json()["error"]["code"], "internal_error")
        self.assertNotContains(result, "private", status_code=500)
