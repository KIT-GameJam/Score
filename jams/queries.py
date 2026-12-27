"""Read models scoped to one environment, with moderation filters applied."""

from django.core.exceptions import ValidationError
from django.db.models import Count, F, OuterRef, Subquery, Sum, Window
from django.db.models.functions import Coalesce, Rank

from .models import Achievement, Participation, Unlock
from .units import Direction


def standings(jam, environment):
    return list(
        Participation.objects.active()
        .filter(player__jam=jam, player__environment=environment)
        .values(name=F("player__name"))
        .annotate(total=Sum("progress"))
        .annotate(rank=Window(Rank(), order_by=F("total").desc()))
        .order_by("-total", "name")
    )


def leaderboard(game, environment, limit=25, offset=0):
    if (
        (limit is not None and (type(limit) is not int or not 1 <= limit <= 100))
        or type(offset) is not int
        or not 0 <= offset <= 2**63 - 1
    ):
        raise ValidationError("Invalid leaderboard page.", code="invalid_input")
    order = (
        F("highscore").asc()
        if game.direction == Direction.LOWER
        else F("highscore").desc()
    )
    board = (
        Participation.objects.active()
        .filter(game=game, player__environment=environment, highscore__isnull=False)
        .values(name=F("player__name"), value=F("highscore"))
        .annotate(rank=Window(Rank(), order_by=order))
        .order_by(order, "name")
    )
    page = board[offset:] if limit is None else board[offset : offset + limit]
    entries = list(page)
    return {
        "unit": game.unit,
        "direction": game.direction,
        "total": len(entries) if limit is None and not offset else board.count(),
        "entries": entries,
    }


def achievements(game, environment):
    # Read both counts in one snapshot so a concurrent unlock can never
    # make the displayed share larger than 100%.
    players = (
        Participation.objects.active()
        .filter(game_id=OuterRef("game_id"), player__environment=environment)
        .values("game_id")
        .annotate(n=Count("pk"))
    )
    earned = (
        Unlock.objects.active()
        .filter(
            achievement_id=OuterRef("pk"),
            participation__player__environment=environment,
        )
        .values("achievement_id")
        .annotate(n=Count("pk"))
    )
    rows = (
        Achievement.objects.active()
        .filter(game=game)
        .values("identifier", "name", "description")
        .annotate(
            players=Coalesce(Subquery(players.values("n")), 0),
            unlocks=Coalesce(Subquery(earned.values("n")), 0),
        )
        .order_by("identifier")
    )
    for row in rows:
        row["rarity"] = (
            100 * row["unlocks"] / row["players"] if row["players"] else None
        )
    return list(rows)
