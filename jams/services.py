"""Writes shared by the website, game API and local administration."""

import hashlib
import re
import secrets

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from .models import (
    Achievement,
    Environment,
    Game,
    GameKey,
    Jam,
    Participation,
    Player,
    Unlock,
    validate_title,
)
from .units import MAX_SCORE, UNITS, Direction

MAX_ACHIEVEMENTS = 5
MAX_PLAYERS = 1000


class NameUnavailable(PermissionDenied):
    """A moderated name remains reserved until restored."""


class PlayerLimit(PermissionDenied):
    """This game has already accepted its maximum number of distinct names."""


class InvalidKey(PermissionDenied):
    """A game key ceased to be valid before a write obtained the game lock."""


def _text(value, limit, required=True):
    if not isinstance(value, str) or re.search(r"[\x00\ud800-\udfff]", value):
        raise ValidationError("Invalid text.", code="invalid_input")
    value = value.strip()
    if len(value) > limit or (required and not value):
        raise ValidationError("Invalid text length.", code="invalid_input")
    if required:
        validate_title(value)
    return value


def _check_environment(environment):
    if environment not in Environment.values:
        raise ValidationError("Unknown environment.", code="invalid_input")


def _lock_game(game, key=None):
    # One lock order for settings, submissions and resets. Refresh the unit
    # and direction in case configuration changed after key resolution.
    try:
        game = Game.objects.active().select_for_update(of=("self",)).get(pk=game.pk)
    except Game.DoesNotExist as exc:
        raise PermissionDenied from exc
    # Recheck after acquiring the lock shared with revocation and rotation.
    if key is not None and not game.keys.active().filter(pk=key.pk).exists():
        raise InvalidKey
    return game


def _owned_game(actor, game):
    game = _lock_game(game)
    if not actor or not actor.is_active or game.owner_id != actor.pk:
        raise PermissionDenied
    return game


@transaction.atomic
def register_game(owner, jam, title):
    if not owner or not owner.is_active or not owner.pk:
        raise PermissionDenied
    if not Jam.objects.active().select_for_update().filter(pk=jam.pk).exists():
        raise PermissionDenied
    if Game.objects.filter(jam=jam, owner=owner).exists():
        raise ValidationError(
            "Already registered for this jam.", code="already_registered"
        )
    return Game.objects.create(jam=jam, owner=owner, title=_text(title, 120))


@transaction.atomic
def configure_game(actor, game, unit, direction=None, title=None):
    game = _owned_game(actor, game)
    if not isinstance(unit, str) or unit not in UNITS:
        raise ValidationError("Unknown unit.", code="invalid_input")
    if direction is None:
        direction = UNITS[unit].direction
    if direction not in Direction.values:
        raise ValidationError("Unknown direction.", code="invalid_input")
    # A hidden player may be restored later. Only a board reset or a
    # removed participation makes its best safe to disregard.
    ranking_changed = (game.unit, game.direction) != (unit, direction)
    if (
        ranking_changed
        and game.participations.filter(
            removed_at=None, highscore__isnull=False
        ).exists()
    ):
        raise ValidationError(
            "Reset populated boards before changing units or direction.",
            code="board_not_empty",
            params={"unit": game.unit, "direction": game.direction},
        )
    if title is not None:
        game.title = _text(title, 120)
    game.unit = unit
    game.direction = direction
    game.save(update_fields=["title", "unit", "direction"])
    return game


def _achievement_id(identifier):
    if not isinstance(identifier, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{1,64}", identifier
    ):
        raise ValidationError("Invalid achievement identifier.", code="invalid_input")
    return identifier


def _find_achievement(game, identifier):
    try:
        return game.achievements.active().get(identifier=_achievement_id(identifier))
    except Achievement.DoesNotExist as exc:
        raise ValidationError(
            "Unknown achievement.", code="unknown_achievement"
        ) from exc


@transaction.atomic
def save_achievement(actor, game, identifier, name, description="", *, create=True):
    game = _owned_game(actor, game)
    if create:
        identifier = _achievement_id(identifier)
        if game.achievements.filter(identifier=identifier).exists():
            raise ValidationError(
                "Achievement identifier in use.", code="duplicate_achievement"
            )
        if game.achievements.count() >= MAX_ACHIEVEMENTS:
            raise ValidationError(
                "A game can have up to five achievements.", code="achievement_limit"
            )
        achievement = Achievement(game=game, identifier=identifier)
    else:
        achievement = _find_achievement(game, identifier)
    achievement.name = _text(name, 120)
    achievement.description = _text(description, 500, required=False)
    achievement.save()
    return achievement


def _digest(raw):
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


@transaction.atomic
def revoke_key(actor, game, environment):
    game = _owned_game(actor, game)
    _check_environment(environment)
    game.keys.filter(environment=environment, revoked_at=None).update(
        revoked_at=timezone.now()
    )


@transaction.atomic
def rotate_key(actor, game, environment, *, replace=True):
    game = _owned_game(actor, game)
    _check_environment(environment)
    # Each environment's latest key carries its budget, even between
    # revocation and reissue. Wait for any in-flight counter update first.
    previous = (
        game.keys.select_for_update()
        .filter(environment=environment)
        .order_by("-pk")
        .first()
    )
    if previous and not previous.revoked_at:
        if not replace:
            raise ValidationError("An active key already exists.", code="key_exists")
        previous.revoked_at = timezone.now()
        previous.save(update_fields=["revoked_at"])
    raw = secrets.token_urlsafe(32)
    GameKey.objects.create(
        game=game,
        environment=environment,
        prefix=raw[:8],
        digest=_digest(raw),
        window_start=previous.window_start if previous else None,
        requests=previous.requests if previous else 0,
    )
    return raw


def resolve_key(raw, *, lock=False):
    if not isinstance(raw, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{43}", raw):
        return None
    keys = GameKey.objects.active().select_related("game__jam")
    if lock:
        keys = keys.select_for_update(of=("self",))
    return keys.filter(digest=_digest(raw)).first()


def normalize_name(name):
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9]{3,32}", name):
        raise ValidationError(
            "Use 3 to 32 ASCII letters or digits.", code="invalid_input"
        )
    return name.upper()


def _status(name, participation, known=True):
    return {
        "name": name,
        "exists_in_jam": known,
        "played_this_game": participation is not None,
        "progress": participation.progress if participation else None,
        "highscore": participation.highscore if participation else None,
    }


def lookup(game, environment, name):
    _check_environment(environment)
    name = normalize_name(name)
    if not Game.objects.active().filter(pk=game.pk).exists():
        raise PermissionDenied
    player = Player.objects.filter(
        jam_id=game.jam_id, environment=environment, name=name
    ).first()
    if not player:
        return _status(name, None, known=False)
    if player.removed_at:
        raise NameUnavailable
    played = player.participations.active()
    here = played.filter(game=game).first()
    return _status(name, here, known=here is not None or played.exists())


def _participate(game, environment, name):
    _check_environment(environment)
    player, _ = Player.objects.select_for_update().get_or_create(
        jam_id=game.jam_id, environment=environment, name=normalize_name(name)
    )
    if player.removed_at:
        raise NameUnavailable
    entry, created = Participation.objects.select_for_update().get_or_create(
        player=player, game=game, removed_at=None
    )
    # All callers hold the game lock. Count a returning name once, including
    # after a reset, and roll back both inserts if the game is already full.
    if created and (
        game.participations.filter(player__environment=environment)
        .values("player_id")
        .distinct()
        .count()
        > MAX_PLAYERS
    ):
        raise PlayerLimit
    return entry, created


@transaction.atomic
def confirm(game, environment, name, *, key=None):
    participation, _ = _participate(_lock_game(game, key), environment, name)
    return _status(participation.player.name, participation)


@transaction.atomic
def submit_progress(game, environment, name, progress, *, key=None):
    if type(progress) is not int or not 0 <= progress <= 100:
        raise ValidationError(
            "Progress must be an integer from 0 to 100.", code="invalid_input"
        )
    entry, created = _participate(_lock_game(game, key), environment, name)
    improved = progress > entry.progress
    if improved:
        entry.progress = progress
        entry.save(update_fields=["progress"])
    return {"updated": created or improved, "progress": entry.progress}


@transaction.atomic
def submit_highscore(game, environment, name, value, *, key=None):
    if type(value) is not int or not -MAX_SCORE <= value <= MAX_SCORE:
        raise ValidationError(
            "High score must be a safe integer.", code="invalid_input"
        )
    game = _lock_game(game, key)
    entry, _ = _participate(game, environment, name)
    best = entry.highscore
    improved = best is None or (
        value < best if game.direction == Direction.LOWER else value > best
    )
    if improved:
        entry.highscore = value
        entry.save(update_fields=["highscore"])
    return {"updated": improved, "highscore": entry.highscore}


@transaction.atomic
def unlock(game, environment, name, achievement, *, key=None):
    game = _lock_game(game, key)
    definition = _find_achievement(game, achievement)
    entry, _ = _participate(game, environment, name)
    _, created = Unlock.objects.get_or_create(
        participation=entry, achievement=definition, removed_at=None
    )
    return {"updated": created, "achievement": achievement, "unlocked": True}
