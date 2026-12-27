from django.contrib.auth.models import Permission

from jams.models import User
from jams.services import save_achievement, submit_highscore, submit_progress, unlock
from jams.tests.base import JamCase


class ModerationCase(JamCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.admin = User.objects.create_user(username="moderator", is_staff=True)
        cls.admin.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="moderation", codename="manage_results"
            )
        )
        cls.staff = User.objects.create_user(username="staff", is_staff=True)
        cls.badge = save_achievement(cls.owner, cls.game, "first", "First")

    def play(self, environment, name="Sam"):
        submit_progress(self.game, environment, name, 45)
        submit_highscore(self.game, environment, name, 0)
        unlock(self.game, environment, name, "first")
