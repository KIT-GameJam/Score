"""Reversible changes, with the same game lock used by score submissions."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from jams.models import (
    Achievement,
    Environment,
    Game,
    Jam,
    Participation,
    Player,
    Unlock,
)

from .models import Action, Scope

TARGETS = {
    model._meta.model_name: model
    for model in (Jam, Game, Player, Participation, Achievement, Unlock)
}


def can_manage(actor):
    return bool(
        actor
        and actor.is_active
        and actor.is_staff
        and actor.has_perm("moderation.manage_results")
    )


def _conflict(message):
    raise ValidationError(message, code="moderation_conflict")


def _lock_game(game_id):
    game = (
        Game.objects.active().select_for_update(of=("self",)).filter(pk=game_id).first()
    )
    if not game:
        _conflict("The game or jam is unavailable. Restore it first.")
    return game


def target_scope(target):
    """Return jam, game and environment. Empty environment means both."""
    if isinstance(target, Jam):
        return target, None, ""
    if isinstance(target, Game):
        return target.jam, target, ""
    if isinstance(target, Player):
        return target.jam, None, target.environment
    if isinstance(target, Achievement):
        return target.game.jam, target.game, ""
    if isinstance(target, Unlock):
        target = target.participation
    if isinstance(target, Participation):
        return target.game.jam, target.game, target.player.environment
    raise ValidationError("Unsupported moderation target.", code="invalid_input")


def _record(actor, scope, target, jam, game, environment, snapshot):
    return Action.objects.create(
        actor=actor,
        scope=scope,
        jam=jam,
        game=game,
        environment=environment,
        target_type=target._meta.model_name,
        target_id=target.pk,
        unit=game.unit if game else "",
        direction=game.direction if game else "",
        snapshot=snapshot,
    )


@transaction.atomic
def remove(actor, target):
    if not can_manage(actor):
        raise PermissionDenied
    _, game, _ = target_scope(target)
    if game:
        _lock_game(game.pk)
    target = (
        type(target)
        .objects.active()
        .select_for_update(of=("self",))
        .filter(pk=target.pk)
        .first()
    )
    if not target:
        _conflict("This entry is already removed or its parent is hidden.")
    previous = target.highscore if isinstance(target, Participation) else None
    action = _record(
        actor, Scope.REMOVE, target, *target_scope(target), {str(target.pk): previous}
    )
    target.removed_at = action.created_at
    target.save(update_fields=["removed_at"])
    return action


@transaction.atomic
def reset_game(actor, game, environment, scope):
    if environment not in Environment.values or scope not in (
        Scope.FULL,
        Scope.HIGHSCORE,
    ):
        raise ValidationError(
            "Choose a reset scope and environment.", code="invalid_input"
        )
    game = _lock_game(game.pk)
    if not can_manage(actor) and not (
        actor
        and actor.is_active
        and actor.pk == game.owner_id
        and environment == Environment.DEVELOPMENT
    ):
        raise PermissionDenied

    # Include hidden players' own results. Restoring a player must not bring
    # back a score in a unit that has since changed.
    entries = game.participations.filter(
        player__environment=environment, removed_at=None
    )
    if scope == Scope.HIGHSCORE:
        entries = entries.filter(highscore__isnull=False)
    snapshot = {str(pk): score for pk, score in entries.values_list("pk", "highscore")}
    if not snapshot:
        return None
    action = _record(actor, scope, game, game.jam, game, environment, snapshot)
    if scope == Scope.FULL:
        entries.update(removed_at=action.created_at)
    else:
        entries.update(highscore=None)
    return action


def _restore_entry(action):
    model = TARGETS[action.target_type]
    target = (
        model.objects.filter(
            model.visible_parents, pk=action.target_id, removed_at=action.created_at
        )
        .select_for_update(of=("self",))
        .first()
    )
    if not target:
        _conflict("Entry changed or its parent must be restored first.")
    if (
        isinstance(target, Participation)
        and Participation.objects.filter(
            player=target.player, game=target.game, removed_at=None
        ).exists()
    ):
        _conflict("This player has played again. Keep the newer results for review.")
    if (
        isinstance(target, Unlock)
        and Unlock.objects.filter(
            participation=target.participation,
            achievement=target.achievement,
            removed_at=None,
        ).exists()
    ):
        _conflict("The achievement has already been unlocked again.")
    target.removed_at = None
    target.save(update_fields=["removed_at"])


def _restore_reset(action):
    entries = Participation.objects.filter(
        game_id=action.game_id, player__environment=action.environment
    )
    saved = entries.filter(pk__in=action.snapshot.keys())
    if action.scope == Scope.FULL:
        saved = saved.filter(removed_at=action.created_at)
        if (
            saved.count() != action.affected_count
            or entries.filter(
                removed_at=None, player_id__in=saved.values("player_id")
            ).exists()
        ):
            _conflict(
                "New play or a changed participation prevents restoring this reset."
            )
        saved.update(removed_at=None)
        return {}

    # The game lock protects these rows from concurrent submissions. A
    # replacement participation must never inherit the old one's score.
    rows = list(saved.filter(removed_at=None, highscore=None))
    skipped = set(action.snapshot)
    for row in rows:
        key = str(row.pk)
        row.highscore = action.snapshot[key]
        skipped.remove(key)
    Participation.objects.bulk_update(rows, ["highscore"])
    return {"skipped": sorted(skipped, key=int)} if skipped else {}


@transaction.atomic
def undo(actor, action):
    if not can_manage(actor):
        raise PermissionDenied
    action = Action.objects.select_for_update().get(pk=action.pk)
    if action.reverses_id or hasattr(action, "reversal"):
        _conflict(
            "Only original actions that have not yet been undone can be reversed."
        )
    removing_game = action.scope == Scope.REMOVE and action.target_type == "game"
    if action.game_id and not removing_game:
        game = _lock_game(action.game_id)
        if any(value is not None for value in action.snapshot.values()) and (
            action.unit != game.unit or action.direction != game.direction
        ):
            _conflict(
                "The score unit or ranking direction changed. Review the saved results."
            )
        if (
            action.environment
            and action.snapshot
            and Action.objects.filter(
                game=game,
                environment=action.environment,
                pk__gt=action.pk,
                scope__in=(Scope.FULL, Scope.HIGHSCORE),
                reverses=None,
                reversal=None,
            )
            .exclude(snapshot={})
            .exists()
        ):
            _conflict(
                "Review and undo newer resets of this game and environment first."
            )
    if action.scope == Scope.REMOVE:
        _restore_entry(action)
        snapshot = {}
    else:
        snapshot = _restore_reset(action)
    return Action.objects.create(
        actor=actor,
        scope=action.scope,
        jam_id=action.jam_id,
        game_id=action.game_id,
        environment=action.environment,
        target_type=action.target_type,
        target_id=action.target_id,
        unit=action.unit,
        direction=action.direction,
        snapshot=snapshot,
        reverses=action,
    )
