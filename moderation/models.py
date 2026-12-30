from django.conf import settings
from django.db import models
from django.utils import timezone

from jams.models import Environment, Game, Jam


class Scope(models.TextChoices):
    REMOVE = "remove", "Remove entry"
    FULL = "full", "Full reset"
    HIGHSCORE = "highscore", "High scores only"


class Action(models.Model):
    """Audit events are append-only. A reversal points back to its original."""

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    scope = models.CharField(max_length=9, choices=Scope)
    jam = models.ForeignKey(Jam, models.PROTECT)
    game = models.ForeignKey(Game, models.PROTECT, null=True, blank=True)
    environment = models.CharField(max_length=11, choices=Environment, blank=True)
    target_type = models.CharField(max_length=20)
    target_id = models.PositiveBigIntegerField()
    unit = models.CharField(max_length=32, blank=True)
    direction = models.CharField(max_length=6, blank=True)
    # A reset maps participation IDs to previous bests. Removed rows themselves
    # retain progress and unlocks. A partial undo lists the original IDs it
    # skipped. No keys or account details belong here.
    snapshot = models.JSONField(default=dict, editable=False)
    reverses = models.OneToOneField(
        "self", models.PROTECT, null=True, blank=True, related_name="reversal"
    )

    class Meta:
        default_permissions = ()
        permissions = [
            ("manage_results", "Manage all jams, moderate and export results")
        ]
        ordering = ["-pk"]

    @property
    def affected_count(self):
        if self.reverses_id:
            return self.reverses.affected_count - self.skipped_count
        return len(self.snapshot)

    @property
    def skipped_count(self):
        return len(self.snapshot.get("skipped", ()))

    def __str__(self):
        label = (
            f"Undo #{self.reverses_id}"
            if self.reverses_id
            else self.get_scope_display()
        )
        return f"#{self.pk} {label} · {self.target_type} #{self.target_id}"
