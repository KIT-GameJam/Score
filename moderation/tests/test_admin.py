from django.conf import settings
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.contrib.messages import get_messages
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from jams.models import Player
from jams.services import confirm, lookup, submit_highscore, unlock
from jams.tests.base import PROD
from moderation.models import Action
from moderation.services import reset_game

from .base import ModerationCase


class AdminTests(ModerationCase):
    def setUp(self):
        self.play(PROD)
        self.client.force_login(self.admin)
        self.site = {"secure": True, "HTTP_HOST": settings.SITE_HOST}

    def action(self, target, operation, **data):
        url = reverse(
            f"admin:{target._meta.app_label}_{target._meta.model_name}_changelist"
        )
        payload = {"action": operation, ACTION_CHECKBOX_NAME: target.pk, **data}
        return self.client.post(url, payload, **self.site)

    def test_staff_permission_grants_review_registration_and_audit(self):
        for path in [
            "jams_jam_add",
            "jams_game_add",
            "jams_gamekey_changelist",
            "jams_participation_changelist",
            "jams_unlock_changelist",
            "moderation_action_changelist",
        ]:
            response = self.client.get(reverse("admin:" + path), **self.site)
            self.assertEqual(response.status_code, 200, path)
        response = self.client.get(reverse("admin:index"), **self.site)
        self.assertContains(response, reverse("admin:jams_jam_add"))
        self.assertContains(response, reverse("admin:moderation_action_changelist"))
        self.assertNotContains(response, reverse("admin:jams_user_changelist"))
        self.assertEqual(
            self.client.get(
                reverse("admin:moderation_action_add"), **self.site
            ).status_code,
            403,
        )
        self.client.force_login(self.staff)
        response = self.action(
            self.game, "reset_results", confirm="yes", environment=PROD, scope="full"
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            self.client.get(
                reverse("admin:moderation_action_changelist"), **self.site
            ).status_code,
            403,
        )
        self.assertFalse(Action.objects.exists())

    def test_unlock_list_queries_do_not_grow_per_player(self):
        url = reverse("admin:jams_unlock_changelist")
        with CaptureQueriesContext(connection) as one:
            self.assertContains(self.client.get(url, **self.site), "SAM")
        for i in range(29):
            unlock(self.game, PROD, f"PLAYER{i}", "first")
        with CaptureQueriesContext(connection) as many:
            response = self.client.get(url, **self.site)
            self.assertContains(response, "PLAYER28")
            self.assertEqual(response.context["cl"].result_count, 30)
        self.assertLessEqual(len(many), len(one))

    def test_empty_reset_reports_no_change(self):
        response = self.action(
            self.second, "reset_results", confirm="yes", environment=PROD, scope="full"
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn(
            "No matching results to reset.",
            [str(message) for message in get_messages(response.wsgi_request)],
        )
        self.assertFalse(Action.objects.exists())

    def test_reset_requires_explicit_scope_and_undo_reports_conflict(self):
        preview = self.action(self.game, "reset_results", index=0)
        for text in [
            self.jam.name,
            self.game.title,
            "Production",
            "Development",
            "Full reset",
            "High scores only",
        ]:
            self.assertContains(preview, text)
        self.assertFalse(Action.objects.exists())
        invalid = self.action(self.game, "reset_results", confirm="yes")
        self.assertTrue(invalid.context["form"].errors)
        self.assertFalse(Action.objects.exists())
        reset = self.action(
            self.game, "reset_results", confirm="yes", environment=PROD, scope="full"
        )
        self.assertEqual(reset.status_code, 302)
        event = Action.objects.get()
        self.assertEqual(event.environment, PROD)
        self.assertFalse(lookup(self.game, PROD, "sam")["played_this_game"])
        self.assertContains(self.action(event, "undo_action"), "Full reset")
        confirm(self.game, PROD, "sam")
        self.assertContains(
            self.action(event, "undo_action", confirm="yes"), "New play"
        )
        self.assertEqual(Action.objects.count(), 1)

    def test_entry_removal_confirmation_and_read_only_audit(self):
        player = Player.objects.get()
        question = self.action(player, "remove_entry")
        self.assertContains(question, player.name)
        self.assertContains(question, PROD)
        self.assertFalse(Action.objects.exists())
        self.assertEqual(
            self.action(player, "remove_entry", confirm="yes").status_code, 302
        )
        action = Action.objects.get()
        detail = reverse("admin:moderation_action_change", args=[action.pk])
        for url in (detail, reverse("admin:moderation_action_changelist")):
            self.assertContains(self.client.get(url, **self.site), self.admin.username)
        self.assertEqual(
            self.client.post(detail, {"scope": "full"}, **self.site).status_code, 403
        )
        self.assertEqual(
            self.action(action, "undo_action", confirm="yes").status_code, 302
        )
        self.assertContains(self.client.get(detail, **self.site), f"Undo #{action.pk}")
        self.assertEqual(Player.objects.active().count(), 1)

    def test_undo_reports_skipped_highscores_and_records_the_restored_count(self):
        self.play(PROD, "Ada")
        action = reset_game(self.admin, self.game, PROD, "highscore")
        self.assertContains(self.action(action, "undo_action"), "Keep newer scores")
        submit_highscore(self.game, PROD, "Sam", 5)
        response = self.action(action, "undo_action", confirm="yes")
        self.assertEqual(response.status_code, 302)
        self.assertIn(
            "1 restored, 1 skipped.",
            [str(message) for message in get_messages(response.wsgi_request)],
        )
        reversal = Action.objects.get(reverses=action)
        self.assertEqual((reversal.affected_count, reversal.skipped_count), (1, 1))
        detail = reverse("admin:moderation_action_change", args=[reversal.pk])
        self.assertContains(self.client.get(detail, **self.site), "Skipped count")

    def test_bulk_selection_and_missing_csrf_cannot_trigger_a_reset(self):
        reset = {
            "action": "reset_results",
            "environment": PROD,
            "scope": "full",
            "confirm": "yes",
            ACTION_CHECKBOX_NAME: [self.game.pk, self.second.pk],
        }
        path = reverse("admin:jams_game_changelist")
        self.assertEqual(self.client.post(path, reset, **self.site).status_code, 302)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.admin)
        reset[ACTION_CHECKBOX_NAME] = self.game.pk
        self.assertEqual(strict.post(path, reset, **self.site).status_code, 403)
        self.assertFalse(Action.objects.exists())

    def test_download_selected_scope_in_both_formats(self):
        for target in (self.game, self.jam):
            preview = self.action(target, "download_results")
            for label in ["Development", "Production", "CSV", "JSON"]:
                self.assertContains(preview, label)
            for file_format in ["json", "csv"]:
                response = self.action(
                    target,
                    "download_results",
                    confirm="yes",
                    environment=PROD,
                    file_format=file_format,
                )
                self.assertEqual(response.status_code, 200)
                self.assertIn(
                    f"production.{file_format}", response["Content-Disposition"]
                )
                self.assertIn("no-store", response["Cache-Control"])
                self.assertContains(response, "SAM")

    def test_logged_highscore_reset_cannot_be_physically_deleted(self):
        event = reset_game(self.admin, self.game, PROD, "highscore")
        url = reverse("admin:moderation_action_delete", args=[event.pk])
        self.assertEqual(
            self.client.post(url, {"post": "yes"}, **self.site).status_code, 403
        )
        self.assertEqual(Action.objects.count(), 1)
