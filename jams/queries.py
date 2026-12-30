"""Read models scoped to one environment, with moderation filters applied."""

import re

from django.core.exceptions import ValidationError
from django.db.models import Count, F, OuterRef, Q, RowRange, Subquery, Sum, Window
from django.db.models.functions import Coalesce, FirstValue, Rank

from .models import Achievement, Participation, Unlock
from .units import Direction


def standings(jam, environment):
    return (
        Participation.objects.active()
        .filter(player__jam=jam, player__environment=environment)
        .values(name=F("player__name"))
        .annotate(total=Sum("progress"))
        .annotate(rank=Window(Rank(), order_by=F("total").desc()))
        .order_by("-total", "name")
    )


def board_page(board, limit, offset, q=""):
    """Slice ranked rows and count matches in the same database snapshot."""
    q = q.strip()
    if q and not re.fullmatch(r"[A-Za-z0-9]{1,32}", q):
        return [], 0
    count = Count("*")
    if q:
        # A plain WHERE on name would recalculate ranks among matches.
        # Filter on a window expression so Django filters *after* ranking.
        q = q.upper()
        board = board.alias(
            ranked_name=Window(FirstValue("player__name"), frame=RowRange(0, 0))
        ).filter(ranked_name__contains=q)
        count = Count("player__name", filter=Q(player__name__contains=q))
    board = board.annotate(matches=Window(count))
    rows = list(board[offset:] if limit is None else board[offset : offset + limit])
    if not rows:
        return [], board.count() if offset else 0
    total = rows[0]["matches"]
    for row in rows:
        del row["matches"]
    return rows, total


def leaderboard(game, environment, limit=25, offset=0, *, q=""):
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
    entries, total = board_page(board, limit, offset, q)
    return {
        "unit": game.unit,
        "direction": game.direction,
        "total": total,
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
