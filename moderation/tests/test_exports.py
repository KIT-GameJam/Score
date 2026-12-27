import csv
import json
from io import StringIO

from django.core.exceptions import PermissionDenied, ValidationError

from jams.models import GameKey, Player, Unlock
from jams.services import (
    configure_game,
    confirm,
    rotate_key,
    save_achievement,
    submit_highscore,
    unlock,
)
from jams.tests.base import DEV, PROD
from moderation.exports import export_results
from moderation.services import remove, reset_game

from .base import ModerationCase


class ExportTests(ModerationCase):
    def setUp(self):
        self.play(PROD)
        self.play(DEV, "TestOnly")
        self.play(PROD, "Hidden")
        remove(self.admin, Player.objects.get(name="HIDDEN"))
        configure_game(
            self.other, self.second, "time_ms", title="=hidden()", direction="lower"
        )
        submit_highscore(self.second, PROD, "Jules", -1)
        confirm(self.second, PROD, "Kim")
        confirm(self.elsewhere, PROD, "Outside")
        remove(
            self.admin, Unlock.objects.active().get(participation__player__name="SAM")
        )
        save_achievement(self.owner, self.game, "-first", "Private text")
        unlock(self.game, PROD, "sam", "-first")

    def formats(self, target, environment):
        raw = export_results(self.admin, target, environment, "json")
        tabular = export_results(self.admin, target, environment, "csv")
        document = json.loads(raw.content)
        scope, results = document["scope"], document["results"]
        rows = list(csv.DictReader(StringIO(tabular.content.decode())))
        self.assertEqual(len(rows), len(results))
        for row, expected in zip(rows, results, strict=True):
            self.assertEqual(int(row.pop("jam_id")), scope["jam_id"])
            self.assertEqual(row.pop("selected_game_id"), str(scope["game_id"] or ""))
            self.assertEqual(row.pop("environment"), scope["environment"])
            row["game_id"] = int(row["game_id"])
            row["progress"] = int(row["progress"])
            row["highscore"] = int(row["highscore"]) if row["highscore"] else None
            self.assertTrue(row["achievements"].startswith("["))
            row["achievements"] = json.loads(row["achievements"])
            self.assertEqual(row, expected)
        return scope, results

    def test_equivalent_scoped_data_without_removed_players_or_unlocks(self):
        scope, jam = self.formats(self.jam, PROD)
        self.assertEqual(
            scope, {"jam_id": self.jam.pk, "game_id": None, "environment": PROD}
        )
        self.assertEqual([row["name"] for row in jam], ["SAM", "JULES", "KIM"])
        self.assertEqual([row["highscore"] for row in jam], [0, -1, None])
        self.assertEqual(jam[1]["unit"], "time_ms")
        scope, game = self.formats(self.game, PROD)
        self.assertEqual(scope["game_id"], self.game.pk)
        self.assertEqual(
            game,
            [
                {
                    "game_id": self.game.pk,
                    "name": "SAM",
                    "progress": 45,
                    "highscore": 0,
                    "unit": "points",
                    "direction": "higher",
                    "achievements": ["-first"],
                }
            ],
        )
        _, development = self.formats(self.game, DEV)
        self.assertEqual([row["name"] for row in development], ["TESTONLY"])
        reset_game(self.admin, self.game, PROD, "full")
        self.assertEqual(self.formats(self.game, PROD)[1], [])
        remove(self.admin, self.second)
        self.assertEqual(self.formats(self.jam, PROD)[1], [])

    def test_permissions_secrets_and_cell_safety(self):
        raw = rotate_key(self.owner, self.game, DEV)
        key = GameKey.objects.get()
        for file_format in ("csv", "json"):
            for actor in [self.owner, self.staff, None]:
                with self.assertRaises(PermissionDenied):
                    export_results(actor, self.game, PROD, file_format)
            response = export_results(self.admin, self.jam, PROD, file_format)
            for private in [
                raw,
                key.digest,
                key.prefix,
                self.owner.username,
                "Private text",
                "=hidden()",
                "password",
                "session",
            ]:
                self.assertNotIn(private, response.content.decode())
        for target, env, fmt in [
            (self.owner, PROD, "csv"),
            (self.jam, "both", "json"),
            (self.game, DEV, "html"),
        ]:
            with self.assertRaises(ValidationError):
                export_results(self.admin, target, env, fmt)
        remove(self.admin, self.jam)
        with self.assertRaises(ValidationError):
            export_results(self.admin, self.game, PROD, "json")
