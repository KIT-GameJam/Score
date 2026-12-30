from unittest import skipUnless
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TransactionTestCase

from jams.models import GameKey, Jam, Participation, Player, Unlock, User
from jams.queries import standings
from jams.services import (
    PlayerLimit,
    configure_game,
    confirm,
    lookup,
    register_game,
    resolve_key,
    rotate_key,
    save_achievement,
    submit_highscore,
    submit_progress,
    unlock,
)

from .base import PROD, race


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row locks")
class ConcurrentWrites(TransactionTestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner")
        self.jam = Jam.objects.create(name="Jam")
        self.game = register_game(self.owner, self.jam, "Game")

    def test_progress_and_lower_wins_keep_the_best(self):
        submit_progress(self.game, PROD, "sam", 20)
        race(lambda n: submit_progress(self.game, PROD, "sam", n), 45, 70)
        # A request holding an old Game instance must still see the new direction.
        configure_game(self.owner, self.game, "time_ms")
        race(lambda n: submit_highscore(self.game, PROD, "sam", n), 23, 17, 21)
        status = lookup(self.game, PROD, "sam")
        self.assertEqual((status["progress"], status["highscore"]), (70, 17))

    def test_first_writes_from_two_games_share_one_player(self):
        second = register_game(
            User.objects.create_user(username="other"), self.jam, "Other"
        )
        race(lambda game: submit_progress(game, PROD, "sam", 50), self.game, second)
        self.assertEqual(Player.objects.count(), 1)
        self.assertEqual(Participation.objects.count(), 2)
        self.assertEqual(standings(self.jam, PROD)[0]["total"], 100)

    def test_only_one_first_unlock(self):
        save_achievement(self.owner, self.game, "first", "First")
        results = race(
            lambda name: unlock(self.game, PROD, name, "first"), "sam", "SAM"
        )
        self.assertEqual(sum(r["updated"] for r in results), 1)
        self.assertEqual(Unlock.objects.count(), 1)
        self.assertEqual(Participation.objects.count(), 1)

    def test_duplicate_registration_and_key_rotation(self):
        def register(title):
            try:
                register_game(self.owner, other_jam, title)
            except ValidationError as exc:
                return exc.code
            return "created"

        other_jam = Jam.objects.create(name="Other")
        self.assertCountEqual(
            race(register, "First", "Second"), ["created", "already_registered"]
        )
        keys = race(lambda _: rotate_key(self.owner, self.game, PROD), 1, 2)
        self.assertEqual(GameKey.objects.active().count(), 1)
        self.assertEqual(sum(resolve_key(k) is not None for k in keys), 1)

    @patch("jams.services.MAX_PLAYERS", 1)
    @patch("jams.services.MAX_ACHIEVEMENTS", 1)
    def test_two_writers_compete_for_the_last_slot(self):
        def play(name):
            try:
                confirm(self.game, PROD, name)
            except PlayerLimit:
                return "full"
            return "played"

        def define(identifier):
            try:
                save_achievement(self.owner, self.game, identifier, "Won")
            except ValidationError as exc:
                return exc.code
            return "created"

        self.assertCountEqual(race(play, "Sam", "Ada"), ["played", "full"])
        self.assertEqual(Player.objects.count(), 1)
        self.assertCountEqual(
            race(define, "one", "two"), ["created", "achievement_limit"]
        )
        self.assertEqual(self.game.achievements.count(), 1)
