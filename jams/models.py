import unicodedata

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q

from .units import MAX_SCORE, UNITS, Direction, unit_choices

BIDI_CONTROLS = (
    "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
)
BLANK_GLYPHS = "\u115f\u1160\u2800\u3164\uffa0"


def validate_title(value):
    # Keep international names and emoji sequences, including their joiners.
    # Ignore blank glyphs that Unicode classifies as letters or symbols.
    if not value:
        return
    if any(
        unicodedata.category(c) in {"Cc", "Cs"} or c in BIDI_CONTROLS for c in value
    ) or not any(
        unicodedata.category(c)[0] in "LNPS" and c not in BLANK_GLYPHS for c in value
    ):
        raise ValidationError(
            "Enter a visible title without control characters.", code="invalid_input"
        )


class User(AbstractUser):
    itch_id = models.PositiveBigIntegerField(null=True, blank=True, unique=True)
    itch_username = models.CharField(max_length=150, blank=True)


class Environment(models.TextChoices):
    DEVELOPMENT = "development", "Development"
    PRODUCTION = "production", "Production"


class VisibleQuerySet(models.QuerySet):
    def active(self):
        return self.filter(removed_at__isnull=True).filter(self.model.visible_parents)


class Moderated(models.Model):
    removed_at = models.DateTimeField(null=True, blank=True, editable=False)
    objects = VisibleQuerySet.as_manager()
    visible_parents = Q()

    class Meta:
        abstract = True


class Jam(Moderated):
    name = models.CharField(max_length=120)

    def clean(self):
        validate_title(self.name)

    def __str__(self):
        return self.name


class Game(Moderated):
    jam = models.ForeignKey(Jam, models.PROTECT, related_name="games")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, related_name="games"
    )
    title = models.CharField(max_length=120)
    unit = models.CharField(max_length=32, choices=unit_choices, default="points")
    direction = models.CharField(
        max_length=6, choices=Direction, default=Direction.HIGHER
    )
    visible_parents = Q(jam__removed_at__isnull=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "jam"], name="one_game_per_owner_jam"
            ),
            models.CheckConstraint(condition=Q(unit__in=list(UNITS)), name="game_unit"),
            models.CheckConstraint(
                condition=Q(direction__in=Direction.values), name="game_direction"
            ),
        ]

    def clean(self):
        validate_title(self.title)

    def __str__(self):
        return self.title


class KeyQuerySet(models.QuerySet):
    def active(self):
        return self.filter(
            revoked_at__isnull=True,
            game__owner__is_active=True,
            game__removed_at__isnull=True,
            game__jam__removed_at__isnull=True,
        )


class GameKey(models.Model):
    game = models.ForeignKey(Game, models.PROTECT, related_name="keys")
    environment = models.CharField(max_length=11, choices=Environment)
    prefix = models.CharField(max_length=8, editable=False)
    digest = models.CharField(max_length=64, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True, editable=False)
    window_start = models.DateTimeField(null=True, blank=True, editable=False)
    requests = models.PositiveIntegerField(default=0, editable=False)
    objects = KeyQuerySet.as_manager()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(environment__in=Environment.values),
                name="game_key_environment",
            ),
            models.UniqueConstraint(
                fields=["game", "environment"],
                condition=Q(revoked_at__isnull=True),
                name="one_active_game_key",
            ),
        ]

    def __str__(self):
        return f"{self.environment} · {self.prefix}…"


class Player(Moderated):
    jam = models.ForeignKey(Jam, models.PROTECT, related_name="players")
    environment = models.CharField(max_length=11, choices=Environment)
    name = models.CharField(max_length=32)
    visible_parents = Q(jam__removed_at__isnull=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(environment__in=Environment.values),
                name="player_environment",
            ),
            models.CheckConstraint(
                condition=Q(name__regex=r"\A[A-Z0-9]{3,32}\Z"),
                name="player_name_format",
            ),
            models.UniqueConstraint(
                fields=["jam", "environment", "name"], name="one_player_per_name"
            ),
        ]

    def __str__(self):
        return self.name


class Participation(Moderated):
    player = models.ForeignKey(Player, models.PROTECT, related_name="participations")
    game = models.ForeignKey(Game, models.PROTECT, related_name="participations")
    progress = models.PositiveSmallIntegerField(default=0)
    highscore = models.BigIntegerField(null=True, blank=True)
    visible_parents = Q(
        player__removed_at__isnull=True,
        game__removed_at__isnull=True,
        game__jam__removed_at__isnull=True,
        player__jam_id=models.F("game__jam_id"),
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["player", "game"],
                condition=Q(removed_at__isnull=True),
                name="one_active_participation",
            ),
            models.CheckConstraint(
                condition=Q(progress__range=(0, 100)), name="progress_range"
            ),
            models.CheckConstraint(
                condition=Q(highscore__range=(-MAX_SCORE, MAX_SCORE)),
                name="highscore_range",
            ),
        ]
        indexes = [
            models.Index(
                fields=["game", "highscore"],
                condition=Q(removed_at__isnull=True),
                name="game_scores",
            ),
        ]

    def clean(self):
        if self.player.jam_id != self.game.jam_id:
            raise ValidationError("Player and game must be in the same jam.")


class Achievement(Moderated):
    game = models.ForeignKey(Game, models.PROTECT, related_name="achievements")
    identifier = models.CharField(
        max_length=64,
        validators=[RegexValidator(r"\A[A-Za-z0-9_-]{1,64}\Z")],
    )
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=500, blank=True)
    visible_parents = Q(
        game__removed_at__isnull=True, game__jam__removed_at__isnull=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["game", "identifier"], name="game_achievement_id"
            )
        ]

    def __str__(self):
        return self.identifier


class Unlock(Moderated):
    participation = models.ForeignKey(
        Participation, models.PROTECT, related_name="unlocks"
    )
    achievement = models.ForeignKey(Achievement, models.PROTECT, related_name="unlocks")
    visible_parents = Q(
        achievement__removed_at__isnull=True,
        participation__removed_at__isnull=True,
        participation__player__removed_at__isnull=True,
        participation__game__removed_at__isnull=True,
        participation__game__jam__removed_at__isnull=True,
        participation__player__jam_id=models.F("participation__game__jam_id"),
        achievement__game_id=models.F("participation__game_id"),
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["participation", "achievement"],
                condition=Q(removed_at__isnull=True),
                name="one_active_unlock",
            )
        ]

    def clean(self):
        if self.participation.game_id != self.achievement.game_id:
            raise ValidationError(
                "Achievement and participation must be in the same game."
            )
