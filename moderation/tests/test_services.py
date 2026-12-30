from concurrent.futures import ThreadPoolExecutor
from unittest import skipUnless

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.test import TransactionTestCase

from jams.models import Game, Jam, Participation, Player, Unlock, User
from jams.queries import achievements, leaderboard, standings
from jams.services import (
    NameUnavailable,
    configure_game,
    confirm,
    lookup,
    register_game,
    resolve_key,
    rotate_key,
    submit_highscore,
    submit_progress,
    unlock,
)
from jams.tests.base import DEV, PROD, race
from moderation.models import Action
from moderation.services import can_manage, remove, reset_game, undo

from .base import ModerationCase


class ResetTests(ModerationCase):
    def test_owner_can_reset_only_development_and_admin_can_reverse_it(self):
        self.play(PROD)
        self.play(DEV)
        old = lookup(self.game, PROD, "sam")
        for actor in (self.other, self.staff, AnonymousUser(), None):
            with self.assertRaises(PermissionDenied):
                reset_game(actor, self.game, DEV, "full")
        with self.assertRaises(PermissionDenied):
            reset_game(self.owner, self.game, PROD, "highscore")
        with self.assertRaises(ValidationError):
            reset_game(self.admin, self.game, "combined", "full")
        with self.assertRaises(ValidationError):
            reset_game(self.owner, self.game, DEV, "unknown")
        self.assertFalse(Action.objects.exists())
        action = reset_game(self.owner, self.game, DEV, "full")
        self.assertEqual(action.actor, self.owner)
        self.assertEqual((action.environment, action.affected_count), (DEV, 1))
        self.assertFalse(lookup(self.game, DEV, "sam")["exists_in_jam"])
        self.assertIsNone(achievements(self.game, DEV)[0]["rarity"])
        self.assertEqual(lookup(self.game, PROD, "sam"), old)
        self.assertEqual(achievements(self.game, PROD)[0]["rarity"], 100)
        with self.assertRaises(PermissionDenied):
            undo(self.owner, action)
        reversal = undo(self.admin, action)
        self.assertEqual((reversal.actor, reversal.reverses), (self.admin, action))
        self.assertEqual(lookup(self.game, DEV, "sam"), old)
        self.assertEqual(achievements(self.game, DEV)[0]["rarity"], 100)
        for event in (action, reversal):
            with self.assertRaises(ValidationError):
                undo(self.admin, event)
        self.assertEqual(Action.objects.count(), 2)

    def test_full_reset_leaves_other_games_and_undo_preserves_unrelated_play(self):
        self.play(PROD)
        submit_progress(self.second, PROD, "sam", 10)
        key = rotate_key(self.owner, self.game, PROD)
        action = reset_game(self.admin, self.game, PROD, "full")
        self.assertEqual(resolve_key(key).game, self.game)
        self.assertEqual(standings(self.jam, PROD)[0]["total"], 10)
        status = lookup(self.game, PROD, "sam")
        self.assertTrue(status["exists_in_jam"])
        self.assertFalse(status["played_this_game"])
        self.assertIsNone(status["progress"])
        confirm(self.game, PROD, "kim")
        undo(self.admin, action)
        self.assertEqual(standings(self.jam, PROD)[0]["total"], 55)
        self.assertTrue(lookup(self.game, PROD, "kim")["played_this_game"])
        self.assertEqual(achievements(self.game, PROD)[0]["rarity"], 50)

    def test_highscore_only_reset_preserves_progress_unlocks_and_other_boards(self):
        self.play(PROD)
        self.play(DEV)
        submit_highscore(self.second, PROD, "sam", 15)
        action = reset_game(self.admin, self.game, PROD, "highscore")
        status = lookup(self.game, PROD, "sam")
        self.assertTrue(status["played_this_game"])
        self.assertEqual(status["progress"], 45)
        self.assertIsNone(status["highscore"])
        self.assertEqual(achievements(self.game, PROD)[0]["rarity"], 100)
        self.assertEqual(lookup(self.game, DEV, "sam")["highscore"], 0)
        self.assertEqual(lookup(self.second, PROD, "sam")["highscore"], 15)
        submit_progress(self.game, PROD, "sam", 75)
        undo(self.admin, action)
        self.assertEqual(lookup(self.game, PROD, "sam")["progress"], 75)
        self.assertEqual(lookup(self.game, PROD, "sam")["highscore"], 0)

    def test_new_play_still_blocks_the_entire_full_reset_undo(self):
        self.play(DEV)
        self.play(DEV, "ada")
        action = reset_game(self.admin, self.game, DEV, "full")
        submit_highscore(self.game, DEV, "sam", 9)
        with self.assertRaises(ValidationError) as raised:
            undo(self.admin, action)
        self.assertEqual(raised.exception.code, "moderation_conflict")
        self.assertEqual(lookup(self.game, DEV, "sam")["highscore"], 9)
        self.assertFalse(lookup(self.game, DEV, "ada")["played_this_game"])
        self.assertFalse(Action.objects.filter(reverses=action).exists())

    def test_restore_only_missing_highscores_and_keep_both_audit_records(self):
        submit_highscore(self.game, PROD, "Alice", 90)
        submit_highscore(self.game, PROD, "Bob", 70)
        alice = Participation.objects.get(player__name="ALICE")
        action = reset_game(self.admin, self.game, PROD, "highscore")
        submit_highscore(self.game, PROD, "Alice", 20)
        submit_progress(self.game, PROD, "Bob", 85)
        unlock(self.game, PROD, "Bob", "first")
        submit_highscore(self.game, PROD, "New", 30)

        reversal = undo(self.admin, action)
        self.assertEqual(lookup(self.game, PROD, "Alice")["highscore"], 20)
        self.assertEqual(lookup(self.game, PROD, "Bob")["highscore"], 70)
        self.assertEqual(lookup(self.game, PROD, "Bob")["progress"], 85)
        self.assertEqual(achievements(self.game, PROD)[0]["unlocks"], 1)
        self.assertEqual(lookup(self.game, PROD, "New")["highscore"], 30)
        action.refresh_from_db()
        reversal.refresh_from_db()
        self.assertEqual(action.affected_count, 2)
        self.assertEqual(action.snapshot[str(alice.pk)], 90)
        self.assertEqual(reversal.snapshot, {"skipped": [str(alice.pk)]})
        self.assertEqual((reversal.affected_count, reversal.skipped_count), (1, 1))
        with self.assertRaises(ValidationError):
            undo(self.admin, action)
        self.assertEqual(Action.objects.count(), 2)

    def test_do_not_transfer_a_reset_score_to_a_replacement_participation(self):
        self.play(PROD, "sam")
        self.play(PROD, "ada")
        action = reset_game(self.admin, self.game, PROD, "highscore")
        original = Participation.objects.get(player__name="SAM")
        remove(self.admin, original)
        confirm(self.game, PROD, "Sam")
        reversal = undo(self.admin, action)
        self.assertEqual(reversal.snapshot, {"skipped": [str(original.pk)]})
        self.assertIsNone(lookup(self.game, PROD, "sam")["highscore"])
        self.assertEqual(lookup(self.game, PROD, "ada")["highscore"], 0)
        original.refresh_from_db()
        self.assertIsNotNone(original.removed_at)
        self.assertIsNone(original.highscore)

    def test_all_new_scores_are_kept_even_zero_on_a_lower_is_better_board(self):
        configure_game(self.owner, self.game, "time_ms")
        submit_highscore(self.game, DEV, "sam", 500)
        submit_highscore(self.game, DEV, "ada", 200)
        action = reset_game(self.owner, self.game, DEV, "highscore")
        submit_highscore(self.game, DEV, "sam", 0)
        submit_highscore(self.game, DEV, "ada", 300)
        reversal = undo(self.admin, action)
        self.assertEqual((reversal.affected_count, reversal.skipped_count), (0, 2))
        self.assertEqual(lookup(self.game, DEV, "sam")["highscore"], 0)
        self.assertEqual(lookup(self.game, DEV, "ada")["highscore"], 300)
        with self.assertRaises(ValidationError):
            undo(self.admin, action)

    def test_changed_direction_alone_prevents_highscore_undo(self):
        self.play(PROD)
        action = reset_game(self.admin, self.game, PROD, "highscore")
        configure_game(self.owner, self.game, "points", "lower")
        with self.assertRaisesMessage(ValidationError, "ranking direction changed"):
            undo(self.admin, action)
        self.assertFalse(Action.objects.filter(reverses=action).exists())
        self.assertIsNone(lookup(self.game, PROD, "sam")["highscore"])

    def test_hidden_player_cannot_reintroduce_an_incompatible_best(self):
        self.play(PROD)
        hidden = remove(self.admin, Player.objects.get())
        for unit, direction in [("count", "higher"), ("points", "lower")]:
            with self.assertRaises(ValidationError) as raised:
                configure_game(self.owner, self.game, unit, direction)
            self.assertEqual(raised.exception.code, "board_not_empty")
        action = reset_game(self.admin, self.game, PROD, "highscore")
        configure_game(self.owner, self.game, "time_ms")
        undo(self.admin, hidden)
        self.assertIsNone(lookup(self.game, PROD, "sam")["highscore"])
        with self.assertRaisesMessage(
            ValidationError, "unit or ranking direction changed"
        ):
            undo(self.admin, action)

    def test_empty_resets_leave_no_audit_entry(self):
        self.assertIsNone(reset_game(self.owner, self.game, DEV, "full"))
        confirm(self.game, PROD, "sam")
        self.assertIsNone(reset_game(self.admin, self.game, PROD, "highscore"))
        self.assertTrue(lookup(self.game, PROD, "sam")["played_this_game"])
        self.assertFalse(Action.objects.exists())
        action = reset_game(self.admin, self.game, PROD, "full")
        self.assertIsNone(reset_game(self.admin, self.game, PROD, "full"))
        self.assertEqual(Action.objects.count(), 1)
        undo(self.admin, action)
        self.assertTrue(lookup(self.game, PROD, "sam")["played_this_game"])

    def test_newer_resets_must_be_reversed_first(self):
        self.play(PROD)
        first = reset_game(self.admin, self.game, PROD, "highscore")
        submit_highscore(self.game, PROD, "sam", 50)
        second = reset_game(self.admin, self.game, PROD, "highscore")
        with self.assertRaisesMessage(ValidationError, "newer resets"):
            undo(self.admin, first)
        undo(self.admin, second)
        self.assertEqual(lookup(self.game, PROD, "sam")["highscore"], 50)


class RemovalTests(ModerationCase):
    def setUp(self):
        self.play(PROD)

    def test_staff_permission_required_across_all_jams(self):
        inactive = User.objects.create_superuser(username="disabled", is_active=False)
        for user in (None, AnonymousUser(), self.owner, self.staff, inactive):
            self.assertFalse(can_manage(user))
            with self.assertRaises(PermissionDenied):
                remove(user, self.game)
        with self.assertRaises(ValidationError):
            remove(self.admin, self.owner)
        self.assertFalse(Action.objects.exists())
        undo(self.admin, remove(self.admin, self.elsewhere))
        undo(self.admin, remove(self.admin, self.jam))

    def test_hidden_player_reserves_only_the_affected_scope(self):
        player = Player.objects.get()
        action = remove(self.admin, player)
        self.assertEqual(
            (action.jam, action.target_type, action.environment),
            (self.jam, "player", PROD),
        )
        self.assertEqual(list(standings(self.jam, PROD)), [])
        self.assertEqual(leaderboard(self.game, PROD)["total"], 0)
        self.assertIsNone(achievements(self.game, PROD)[0]["rarity"])
        for operation in (lookup, confirm):
            with self.assertRaises(NameUnavailable):
                operation(self.second, PROD, "sam")
        confirm(self.game, DEV, "sam")
        confirm(self.elsewhere, PROD, "sam")
        undo(self.admin, action)
        self.assertEqual(standings(self.jam, PROD)[0]["total"], 45)

    def test_hidden_ancestors_and_repeated_removal(self):
        key = rotate_key(self.owner, self.game, PROD)
        game_removal = remove(self.admin, self.game)
        self.assertIsNone(resolve_key(key))
        with self.assertRaises(ValidationError):
            remove(self.admin, self.game)
        jam_removal = remove(self.admin, self.jam)
        with self.assertRaises(ValidationError):
            undo(self.admin, game_removal)
        undo(self.admin, jam_removal)
        self.assertIsNone(resolve_key(key))
        undo(self.admin, game_removal)
        self.assertEqual(resolve_key(key).game, self.game)
        self.assertEqual(standings(self.jam, PROD)[0]["total"], 45)

    def test_individual_result_and_unlock_reappearance_conflicts(self):
        award = remove(self.admin, Unlock.objects.get())
        self.assertEqual(achievements(self.game, PROD)[0]["rarity"], 0)
        unlock(self.game, PROD, "sam", "first")
        with self.assertRaises(ValidationError):
            undo(self.admin, award)
        self.assertEqual(Unlock.objects.active().count(), 1)
        entry = remove(self.admin, Participation.objects.get())
        self.assertFalse(lookup(self.game, PROD, "sam")["played_this_game"])
        submit_progress(self.game, PROD, "sam", 1)
        with self.assertRaises(ValidationError):
            undo(self.admin, entry)
        self.assertEqual(lookup(self.game, PROD, "sam")["progress"], 1)
        self.assertFalse(Unlock.objects.active().exists())

    def test_restoring_a_badge_or_result_restores_statistics(self):
        for target in [self.badge, Unlock.objects.get(), Participation.objects.get()]:
            action = remove(self.admin, target)
            self.assertFalse(Unlock.objects.active().exists())
            undo(self.admin, action)
            self.assertEqual(achievements(self.game, PROD)[0]["rarity"], 100)


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row locks")
class UndoRaceTests(TransactionTestCase):
    def test_reset_removal_and_undo_lock_the_game_against_other_writers(self):
        admin = User.objects.create_superuser(username="admin")
        game = register_game(admin, Jam.objects.create(name="Jam"), "Game")
        submit_highscore(game, PROD, "sam", 25)

        def can_lock_game():
            # NO KEY UPDATE ignores locks due only to the audit foreign key.
            try:
                with transaction.atomic():
                    return (
                        Game.objects.select_for_update(skip_locked=True, no_key=True)
                        .filter(pk=game.pk)
                        .exists()
                    )
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=1) as other:
            with transaction.atomic():
                action = reset_game(admin, game, PROD, "highscore")
                self.assertFalse(other.submit(can_lock_game).result())
            with transaction.atomic():
                undo(admin, action)
                self.assertFalse(other.submit(can_lock_game).result())
            with transaction.atomic():
                remove(admin, Participation.objects.get())
                self.assertFalse(other.submit(can_lock_game).result())
            self.assertTrue(other.submit(can_lock_game).result())

    def test_at_most_one_reversal_per_action(self):
        admin = User.objects.create_superuser(username="admin")
        game = register_game(admin, Jam.objects.create(name="Jam"), "Game")
        submit_highscore(game, PROD, "sam", 25)
        action = reset_game(admin, game, PROD, "highscore")

        def reverse(_):
            try:
                undo(admin, action)
            except ValidationError as exc:
                return exc.code
            return "restored"

        self.assertCountEqual(race(reverse, 1, 2), ["restored", "moderation_conflict"])
        self.assertEqual(Action.objects.count(), 2)
        self.assertEqual(lookup(game, PROD, "sam")["highscore"], 25)
