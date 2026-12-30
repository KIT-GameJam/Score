from io import StringIO

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from jams.models import Game, GameKey, Jam, User
from jams.services import (
    configure_game,
    lookup,
    register_game,
    resolve_key,
    revoke_key,
    rotate_key,
    save_achievement,
    submit_progress,
)

from .base import DEV, PROD, JamCase


class RegistrationTests(JamCase):
    def test_owner_per_jam_constraint_including_hidden_games(self):
        self.assertEqual(self.game.title, self.elsewhere.title)
        self.assertNotEqual(self.game.jam_id, self.elsewhere.jam_id)
        Game.objects.filter(pk=self.game.pk).update(removed_at=timezone.now())
        with self.assertRaises(ValidationError) as raised:
            register_game(self.owner, self.jam, "Different title")
        self.assertEqual(raised.exception.code, "already_registered")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Game.objects.create(owner=self.owner, jam=self.jam, title="Still invalid")

    def test_title_reuse_allowed_and_registration_does_not_depend_on_time(self):
        third = User.objects.create_user(username="third")
        game = register_game(third, self.jam, self.game.title)
        self.assertEqual(game.title, self.game.title)
        submit_progress(game, PROD, "sam", 10)
        self.assertEqual(lookup(game, PROD, "SAM")["progress"], 10)

    def test_inactive_anonymous_removed_jam_and_invalid_title(self):
        inactive = User.objects.create_user(username="inactive", is_active=False)
        fresh = Jam.objects.create(name="Summer")
        for owner in [inactive, AnonymousUser(), None]:
            with self.assertRaises(PermissionDenied):
                register_game(owner, fresh, "Game")
        for title in [
            " ",
            "x" * 121,
            "nul\0",
            None,
            "\u200b\u200d",
            "\u3164",
            "\u2800",
            "\u0301",
            "ab\u202ecd",
            "ab\u2066cd",
        ]:
            with self.assertRaises(ValidationError):
                register_game(self.owner, fresh, title)
        Jam.objects.filter(pk=fresh.pk).update(removed_at=timezone.now())
        with self.assertRaises(PermissionDenied):
            register_game(self.owner, fresh, "Game")
        self.assertFalse(fresh.games.exists())

    def test_visible_international_titles_and_emoji(self):
        for title in ["Äpfel", "ゲーム", "👩‍🚀", "مرحبا"]:
            self.assertEqual(
                configure_game(self.owner, self.game, "points", title=title).title,
                title,
            )
        with self.assertRaises(ValidationError):
            save_achievement(self.owner, self.game, "win", "\u200d")

    def test_owner_permissions(self):
        raw = rotate_key(self.owner, self.game, DEV)
        for actor in [self.other, AnonymousUser(), None]:
            for operation, args in [
                (configure_game, ("points", "lower")),
                (save_achievement, ("first", "First")),
                (rotate_key, (DEV,)),
                (revoke_key, (DEV,)),
            ]:
                with (
                    self.subTest(operation=operation.__name__, actor=actor),
                    self.assertRaises(PermissionDenied),
                ):
                    operation(actor, self.game, *args)
        self.assertIsNotNone(resolve_key(raw))
        self.assertFalse(self.game.achievements.exists())
        self.game.refresh_from_db()
        self.assertEqual(self.game.direction, "higher")

    def test_separate_keys_and_replacement_preserve_results(self):
        raw = rotate_key(self.owner, self.game, DEV)
        production = rotate_key(self.owner, self.game, PROD)
        development = resolve_key(raw, lock=True)
        self.assertEqual(development.prefix, raw[:8])
        self.assertNotIn(raw, str(GameKey.objects.values().get(pk=development.pk)))
        self.assertEqual((development.game, development.environment), (self.game, DEV))
        self.assertEqual(resolve_key(production).environment, PROD)
        submit_progress(development.game, development.environment, "alex", 17)
        replacement = rotate_key(self.owner, self.game, DEV)
        self.assertNotEqual(raw, replacement)
        self.assertIsNone(resolve_key(raw))
        self.assertEqual(resolve_key(replacement).game, self.game)
        self.assertEqual(lookup(self.game, DEV, "alex")["progress"], 17)
        self.assertFalse(lookup(self.game, PROD, "alex")["exists_in_jam"])
        revoke_key(self.owner, self.game, DEV)
        self.assertIsNone(resolve_key(replacement))
        self.assertIsNotNone(resolve_key(production))
        for invalid in [None, "", production + " ", "ü" * 43, "X" * 43]:
            self.assertIsNone(resolve_key(invalid))
        with self.assertRaises(ValidationError):
            rotate_key(self.owner, self.game, "invalid")

    def test_local_command_requires_explicit_replacement(self):
        args = ["issue_game_key", str(self.game.pk), DEV]
        first = call_command(*args, stdout=StringIO())
        with self.assertRaises(CommandError):
            call_command(*args, stdout=StringIO())
        self.assertIsNotNone(resolve_key(first))
        last = call_command(*args, "--replace", stdout=StringIO())
        self.assertIsNone(resolve_key(first))
        self.assertEqual(resolve_key(last).game, self.game)


class AdminTests(JamCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser(username="admin"))
        self.site = {"secure": True, "HTTP_HOST": settings.SITE_HOST}

    def test_create_jam_and_game_through_admin(self):
        hidden = self.client.post(
            reverse("admin:jams_jam_add"), {"name": "\u200b"}, **self.site
        )
        self.assertTrue(hidden.context["adminform"].form.errors)
        response = self.client.post(
            reverse("admin:jams_jam_add"), {"name": "Third"}, **self.site
        )
        self.assertEqual(response.status_code, 302)
        jam = Jam.objects.get(name="Third")
        data = {"owner": self.owner.pk, "jam": jam.pk, "title": "New"}
        response = self.client.post(reverse("admin:jams_game_add"), data, **self.site)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(jam.games.get().title, "New")
        response = self.client.post(reverse("admin:jams_game_add"), data, **self.site)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["adminform"].form.errors)
        self.assertEqual(jam.games.count(), 1)

    def test_itch_identity_readonly_and_key_digest_hidden(self):
        response = self.client.get(
            reverse("admin:jams_user_change", args=[self.owner.pk]), **self.site
        )
        self.assertContains(response, "itch.io")
        for name in ("itch_id", "itch_username"):
            self.assertNotIn(name, response.context["adminform"].form.fields)
        raw = rotate_key(self.owner, self.game, DEV)
        key = resolve_key(raw)
        response = self.client.get(
            reverse("admin:jams_gamekey_change", args=[key.pk]), **self.site
        )
        self.assertContains(response, key.prefix)
        self.assertNotContains(response, raw)
        self.assertNotContains(response, key.digest)
