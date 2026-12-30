"""Public production reads. Only the registration action varies by session."""

import unicodedata

from django.core.exceptions import ValidationError
from django.db.models import Count, Prefetch
from django.http import Http404
from django.shortcuts import get_object_or_404
from ninja import Router

from jams import queries, services
from jams.models import Environment, Game, Jam, Participation, Unlock

router = Router(auth=None)
PAGE_SIZE = 100


def page_offset(page):
    if not 1 <= page < 2**53:
        raise ValidationError("Invalid page number.")
    return (page - 1) * PAGE_SIZE


def title_order(game):
    title = unicodedata.normalize("NFKD", game.title.casefold())
    return "".join(c for c in title if not unicodedata.combining(c)), game.pk


def jam_info(jam):
    return {"id": jam.pk, "name": jam.name}


def registrations(request, jam_id=None):
    """A removed game reserves its owner's slot. Never return its details."""
    if not request.user.is_authenticated:
        return {}
    games = Game.objects.filter(owner=request.user)
    if jam_id is not None:
        games = games.filter(jam_id=jam_id)
    return {
        pk: "unavailable" if removed_at else "owned"
        for pk, removed_at in games.values_list("jam_id", "removed_at")
    }


def production():
    return Participation.objects.active().filter(
        player__environment=Environment.PRODUCTION
    )


@router.get("/jams")
def jams(request):
    owned = registrations(request)
    games = dict(Game.objects.active().values_list("jam_id").annotate(n=Count("pk")))
    players = dict(
        production()
        .values_list("game__jam_id")
        .annotate(n=Count("player", distinct=True))
    )
    return {
        "jams": [
            {
                **jam_info(jam),
                "registration": owned.get(jam.pk, "open"),
                "game_count": games.get(jam.pk, 0),
                "player_count": players.get(jam.pk, 0),
            }
            for jam in Jam.objects.active().order_by("-pk")
        ]
    }


@router.get("/jams/{jam_id}")
def jam_detail(request, jam_id: int, page: int = 1, q: str = ""):
    jam = get_object_or_404(Jam.objects.active(), pk=jam_id)
    rows, total = queries.board_page(
        queries.standings(jam, Environment.PRODUCTION), PAGE_SIZE, page_offset(page), q
    )
    players = dict(
        production()
        .filter(game__jam=jam)
        .values_list("game_id")
        .annotate(n=Count("pk"))
    )
    return {
        **jam_info(jam),
        "registration": registrations(request, jam.pk).get(jam.pk, "open"),
        "games": [
            {
                "id": game.pk,
                "title": game.title,
                "player_count": players.get(game.pk, 0),
            }
            for game in sorted(jam.games.active(), key=title_order)
        ],
        "standings": rows,
        "total": total,
    }


@router.get("/games/{game_id}")
def game_detail(request, game_id: int, page: int = 1, q: str = ""):
    game = get_object_or_404(Game.objects.active().select_related("jam"), pk=game_id)
    return {
        "id": game.pk,
        "title": game.title,
        "jam": jam_info(game.jam),
        **queries.leaderboard(
            game, Environment.PRODUCTION, PAGE_SIZE, page_offset(page), q=q
        ),
        "achievements": queries.achievements(game, Environment.PRODUCTION),
    }


@router.get("/jams/{jam_id}/players/{name}")
def player_detail(request, jam_id: int, name: str):
    jam = get_object_or_404(Jam.objects.active(), pk=jam_id)
    name = services.normalize_name(name)
    unlocks = (
        Unlock.objects.active()
        .select_related("achievement")
        .order_by("achievement__identifier")
    )
    results = (
        production()
        .filter(player__jam=jam, player__name=name)
        .select_related("game")
        .prefetch_related(Prefetch("unlocks", queryset=unlocks, to_attr="earned"))
    )
    if not results:
        raise Http404
    return {
        "name": name,
        "jam": jam_info(jam),
        "total": sum(item.progress for item in results),
        "games": [
            {
                "id": item.game_id,
                "title": item.game.title,
                "unit": item.game.unit,
                "direction": item.game.direction,
                "progress": item.progress,
                "highscore": item.highscore,
                "achievements": [
                    {
                        "identifier": entry.achievement.identifier,
                        "name": entry.achievement.name,
                        "description": entry.achievement.description,
                    }
                    for entry in item.earned
                ],
            }
            for item in sorted(results, key=lambda row: title_order(row.game))
        ],
    }
