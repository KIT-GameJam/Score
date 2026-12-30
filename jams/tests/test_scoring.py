from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DataError, IntegrityError, transaction
from django.utils import timezone

from jams.models import Achievement, Game, Jam, Participation, Player, Unlock
from jams.queries import achievements, leaderboard, standings
from jams.services import (
    NameUnavailable,
    configure_game,
    confirm,
    lookup,
    normalize_name,
    resolve_key,
    rotate_key,
    save_achievement,
    submit_highscore,
    submit_progress,
    unlock,
)
from jams.units import MAX_SCORE, UNITS

from .base import DEV, PROD, JamCase


class PlayerTests(JamCase):
    def test_validate_ascii_before_normalizing_and_enforce_storage_format(self):
        for value in ["a01", "0" * 32]:
            self.assertEqual(normalize_name(value), value.upper())
        # Unicode case conversion could otherwise turn the long s or ß into ASCII.
        for value in ["ab", "A_B", "A B", "Éva", "A" * 33, "aſb", "aßz", "ABC\n", None]:
            with self.subTest(value=value), self.assertRaises(ValidationError):
                confirm(self.game, PROD, value)
        for invalid in ["abc", "A_B", "AB", "ABC\n", "A" * 33]:
            with (
                self.subTest(invalid=invalid),
                self.assertRaises((IntegrityError, DataError)),
                transaction.atomic(),
            ):
                Player.objects.create(jam=self.jam, environment=PROD, name=invalid)
        self.assertFalse(Player.objects.exists())

    def test_lookup_and_explicit_confirmation(self):
        unused = {
            "name": "ALEX7",
            "exists_in_jam": False,
            "played_this_game": False,
            "progress": None,
            "highscore": None,
        }
        for name in ["Alex7", "aLeX7"]:
            self.assertEqual(lookup(self.game, PROD, name), unused)
        self.assertFalse(Player.objects.exists())
        expected = dict(unused, exists_in_jam=True, played_this_game=True, progress=0)
        self.assertEqual(confirm(self.game, PROD, "alex7"), expected)
        self.assertEqual(confirm(self.game, PROD, "Alex7"), expected)
        self.assertEqual(lookup(self.game, PROD, "AlEx7"), expected)
        self.assertEqual(
            lookup(self.second, PROD, "ALEX7"), dict(unused, exists_in_jam=True)
        )
        self.assertEqual(lookup(self.elsewhere, PROD, "ALEX7"), unused)
        self.assertEqual(lookup(self.game, DEV, "ALEX7"), unused)
        self.assertEqual(Participation.objects.count(), 1)

    def test_direct_progress_including_zero_and_invalid_first_results(self):
        for invalid in [-1, 101, 2.5, 1.0, False, "42", None]:
            with self.assertRaises(ValidationError):
                submit_progress(self.game, PROD, "sam", invalid)
        for invalid in [MAX_SCORE + 1, -MAX_SCORE - 1, 3.14, True, "2", None]:
            with self.assertRaises(ValidationError):
                submit_highscore(self.game, PROD, "sam", invalid)
        with self.assertRaises(ValidationError):
            unlock(self.game, PROD, "sam", "unknown")
        self.assertFalse(Player.objects.exists())
        self.assertTrue(submit_progress(self.game, PROD, "sam", 0)["updated"])
        self.assertFalse(submit_progress(self.game, PROD, "sam", 0)["updated"])
        self.assertTrue(lookup(self.game, PROD, "SAM")["played_this_game"])
        submit_progress(self.game, PROD, "SaM", 100)
        self.assertEqual(confirm(self.game, PROD, "sam")["progress"], 100)
        self.assertEqual(Participation.objects.count(), 1)

    def test_database_guards_scopes_and_range(self):
        confirm(self.game, PROD, "sam")
        entry = Participation.objects.get()
        for change in [
            {"progress": 101},
            {"progress": -1},
            {"highscore": MAX_SCORE + 1},
        ]:
            with self.assertRaises(IntegrityError), transaction.atomic():
                Participation.objects.update(**change)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Participation.objects.create(player=entry.player, game=self.game)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Player.objects.create(jam=self.jam, environment=PROD, name="SAM")
        with self.assertRaises(ValidationError):
            Participation(player=entry.player, game=self.elsewhere).full_clean()
        badge = save_achievement(self.other, self.second, "winner", "Winner")
        with self.assertRaises(ValidationError):
            Unlock(participation=entry, achievement=badge).full_clean()


class ScoreTests(JamCase):
    def test_progress_totals_and_competition_ranking(self):
        for amount, expected in [(20, True), (30, True), (30, False), (10, False)]:
            result = submit_progress(self.game, PROD, "alex", amount)
            self.assertEqual(result["updated"], expected)
        self.assertEqual(result["progress"], 30)
        submit_progress(self.second, PROD, "Alex", 80)
        for name, amount in [("zoe", 90), ("sam", 90), ("kim", 80)]:
            submit_progress(self.game, PROD, name, amount)
        submit_progress(self.game, DEV, "alex", 100)
        submit_progress(self.elsewhere, PROD, "alex", 100)
        self.assertEqual(
            list(standings(self.jam, PROD)),
            [
                {"name": "ALEX", "total": 110, "rank": 1},
                {"name": "SAM", "total": 90, "rank": 2},
                {"name": "ZOE", "total": 90, "rank": 2},
                {"name": "KIM", "total": 80, "rank": 4},
            ],
        )

    def test_bests_are_safe_signed_integers_and_missing_differs_from_zero(self):
        self.assertIsNone(confirm(self.game, PROD, "sam")["highscore"])
        for value in [-MAX_SCORE, 0, MAX_SCORE]:
            result = submit_highscore(self.game, PROD, "sam", value)
            self.assertEqual(result, {"updated": True, "highscore": value})
            self.assertEqual(lookup(self.game, PROD, "sam")["highscore"], value)
        self.assertFalse(submit_highscore(self.game, PROD, "sam", MAX_SCORE)["updated"])
        self.assertEqual(Participation.objects.count(), 1)

    def test_unit_defaults_direction_overrides_and_both_environment_locks(self):
        for code, unit in UNITS.items():
            game = configure_game(self.owner, self.game, code)
            self.assertEqual(game.direction, unit.direction)
        for unit, direction in [("watts", "higher"), ("points", "sideways")]:
            with self.assertRaises(ValidationError):
                configure_game(self.owner, self.game, unit, direction)
        low = configure_game(self.owner, self.game, "points", "lower")
        for game, environment, best in [(low, DEV, 17), (self.second, PROD, 23)]:
            for value in [23, 17, 21]:
                result = submit_highscore(game, environment, "sam", value)
            self.assertEqual(result, {"updated": False, "highscore": best})
            configure_game(game.owner, game, game.unit, game.direction, "Renamed")
            for unit, direction in [
                ("count", game.direction),
                ("points", "higher" if game == low else "lower"),
            ]:
                with self.assertRaises(ValidationError) as raised:
                    configure_game(game.owner, game, unit, direction)
                self.assertEqual(raised.exception.code, "board_not_empty")

    def test_rank_before_slicing_high_or_low_board(self):
        low = configure_game(self.owner, self.game, "time_ms")
        for game, values in [(low, [10, 20, 20, 30]), (self.second, [100, 90, 90, 80])]:
            for name, value in zip(["kim", "zoe", "alex", "sam"], values):
                submit_highscore(game, PROD, name, value)
            confirm(game, PROD, "none")
            submit_highscore(game, DEV, "alex", 5)
            board = leaderboard(game, PROD, limit=None)
            self.assertEqual(board["total"], 4)
            self.assertEqual(
                [row["name"] for row in board["entries"]], ["KIM", "ALEX", "ZOE", "SAM"]
            )
            self.assertEqual([row["rank"] for row in board["entries"]], [1, 2, 2, 4])
            self.assertEqual(
                leaderboard(game, PROD, 2, 2)["entries"], board["entries"][2:]
            )
            self.assertEqual(leaderboard(game, PROD, 1, 8)["entries"], [])
        for invalid in [{"limit": 101}, {"limit": 0}, {"offset": -1}, {"offset": 1.5}]:
            with self.assertRaises(ValidationError):
                leaderboard(self.game, PROD, **invalid)


class AchievementTests(JamCase):
    def setUp(self):
        self.badge = save_achievement(
            self.owner, self.game, "win-1", "Win", "Play once"
        )

    def test_identifiers_are_scoped_stable_and_checked_before_participation(self):
        with self.assertRaises(ValidationError):
            save_achievement(self.owner, self.game, self.badge.identifier, "Win again")
        with self.assertRaises(ValidationError):
            save_achievement(self.owner, self.game, "missing", "Win", create=False)
        for invalid in ["", " ", "hid\n", "Ü", "w" * 65]:
            with self.assertRaises(ValidationError):
                save_achievement(self.owner, self.game, invalid, "Invalid")
        with self.assertRaises(ValidationError):
            unlock(self.second, PROD, "sam", self.badge.identifier)
        self.assertFalse(Player.objects.exists())
        save_achievement(
            self.other, self.second, self.badge.identifier, "Same identifier"
        )
        unlock(self.game, PROD, "sam", self.badge.identifier)
        edited = save_achievement(
            self.owner, self.game, "win-1", "Victory", "Win once", create=False
        )
        self.assertEqual(edited.pk, self.badge.pk)
        self.assertEqual(Unlock.objects.get().achievement.name, "Victory")
        self.assertEqual(achievements(self.game, PROD)[0]["rarity"], 100)
        self.assertIsNone(achievements(self.second, PROD)[0]["rarity"])

    def test_rarity_counts_explicit_and_implicit_participation_once(self):
        lookup(self.game, PROD, "abc")
        self.assertIsNone(achievements(self.game, PROD)[0]["rarity"])
        for number in range(5):
            name = f"player{number}"
            self.assertTrue(unlock(self.game, PROD, name, "win-1")["updated"])
            self.assertFalse(unlock(self.game, PROD, name, "win-1")["updated"])
            self.assertEqual(confirm(self.game, PROD, name)["progress"], 0)
        for number in range(5, 20):
            confirm(self.game, PROD, f"player{number}")
        confirm(self.second, PROD, "elsewhere")
        unlock(self.game, DEV, "sam", "win-1")
        with self.assertNumQueries(1):
            self.assertEqual(
                achievements(self.game, PROD),
                [
                    {
                        "identifier": "win-1",
                        "name": "Win",
                        "description": "Play once",
                        "players": 20,
                        "unlocks": 5,
                        "rarity": 25,
                    }
                ],
            )

    def test_removed_ancestors_are_excluded_and_player_reservation_is_scoped(self):
        key = rotate_key(self.owner, self.game, PROD)
        unlock(self.game, PROD, "sam", "win-1")
        submit_highscore(self.game, PROD, "sam", 10)
        for model in [Jam, Game, Player, Participation]:
            with self.subTest(model=model.__name__):
                model.objects.update(removed_at=timezone.now())
                self.assertFalse(Unlock.objects.active().exists())
                self.assertEqual(list(standings(self.jam, PROD)), [])
                self.assertEqual(leaderboard(self.game, PROD)["total"], 0)
                if model in (Jam, Game):
                    self.assertIsNone(resolve_key(key))
                    self.assertEqual(achievements(self.game, PROD), [])
                    with self.assertRaises(PermissionDenied):
                        submit_progress(self.game, PROD, "new", 1)
                else:
                    self.assertIsNone(achievements(self.game, PROD)[0]["rarity"])
                if model == Player:
                    for action in (lookup, confirm):
                        with self.assertRaises(NameUnavailable):
                            action(self.second, PROD, "sam")
                    self.assertFalse(lookup(self.game, DEV, "sam")["exists_in_jam"])
                    self.assertFalse(
                        lookup(self.elsewhere, PROD, "sam")["exists_in_jam"]
                    )
                if model == Participation:
                    self.assertFalse(lookup(self.game, PROD, "sam")["exists_in_jam"])
                model.objects.update(removed_at=None)
        Achievement.objects.update(removed_at=timezone.now())
        self.assertFalse(Unlock.objects.active().exists())
        self.assertEqual(achievements(self.game, PROD), [])
        with self.assertRaises(ValidationError):
            unlock(self.game, PROD, "new", "win-1")
