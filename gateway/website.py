"""Same-origin website API. Session authentication enforces CSRF on writes."""

from typing import Literal

from django.conf import settings
from django.contrib.auth import logout
from django.db.models import Count, Exists, OuterRef, Prefetch
from django.http import Http404, HttpResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from ninja import NinjaAPI, Schema
from ninja.security import django_auth
from pydantic import ConfigDict

from integrations import TARGETS, render_client
from jams import services
from jams.models import Achievement, Game, GameKey, Jam, Participation
from moderation.services import reset_game

from . import public
from .errors import install_handlers

api = NinjaAPI(
    title="Score website",
    version="0.1.0",
    urls_namespace="website",
    auth=django_auth,
    docs_url=None,
    openapi_url=None,
)
install_handlers(api)
api.add_router("", public.router)


def api_base_url(request):
    if settings.LOCAL_GAME_API:
        return settings.LOCAL_GAME_API
    _, separator, port = request.get_host().partition(":")
    return f"https://{settings.API_HOST}{separator}{port}/v1"


@api.get("/session", auth=None)
def session(request):
    get_token(request)
    user = request.user
    return {
        "user": {
            "name": user.itch_username or user.username,
            "staff": user.is_staff,
        }
        if user.is_authenticated
        else None,
        "login_available": bool(settings.ITCH_CLIENT_ID),
        "api_base_url": api_base_url(request),
    }


@api.post("/logout")
def sign_out(request):
    logout(request)
    return {"ok": True}


class Input(Schema):
    model_config = ConfigDict(extra="forbid", strict=True)


class Registration(Input):
    jam_id: int
    title: str


class Settings(Input):
    title: str
    unit: str
    direction: str


class Definition(Input):
    identifier: str
    name: str
    description: str = ""
    create: bool


class KeyChange(Input):
    environment: Literal["development", "production"]
    action: Literal["create", "rotate", "revoke"]


class Reset(Input):
    environment: Literal["development"]
    scope: Literal["full", "highscore"]


def owner_games(owner):
    # A hidden player can return later. Use the same rule as configure_game.
    scores = Participation.objects.filter(
        game_id=OuterRef("pk"), removed_at=None, highscore__isnull=False
    )
    return (
        Game.objects.active()
        .filter(owner=owner)
        .select_related("jam")
        .annotate(
            board_locked=Exists(scores),
            achievement_count=Count("achievements"),
        )
        .prefetch_related(
            Prefetch(
                "keys",
                queryset=GameKey.objects.active()
                .only("game_id", "environment", "prefix")
                .order_by("environment"),
                to_attr="current_keys",
            ),
            Prefetch(
                "achievements",
                queryset=Achievement.objects.active().order_by("identifier"),
                to_attr="definitions",
            ),
        )
        .order_by("-jam_id")
    )


def owner_game(game):
    return {
        "id": game.pk,
        "title": game.title,
        "jam": public.jam_info(game.jam),
        "unit": game.unit,
        "direction": game.direction,
        "board_locked": game.board_locked,
        "achievement_count": game.achievement_count,
        "achievement_limit": services.MAX_ACHIEVEMENTS,
        "keys": [
            {"environment": k.environment, "prefix": k.prefix, "active": True}
            for k in game.current_keys
        ],
        "achievements": [
            {"identifier": a.identifier, "name": a.name, "description": a.description}
            for a in game.definitions
        ],
    }


def owned(request, game_id):
    return get_object_or_404(Game.objects.active(), pk=game_id, owner=request.auth)


def refreshed(request, game):
    return owner_game(get_object_or_404(owner_games(request.auth), pk=game.pk))


@api.get("/dashboard")
def dashboard(request):
    return {"games": [owner_game(game) for game in owner_games(request.auth)]}


@api.post("/dashboard/games")
def register(request, data: Registration):
    jam = get_object_or_404(Jam.objects.active(), pk=data.jam_id)
    game = services.register_game(request.auth, jam, data.title)
    return refreshed(request, game)


@api.post("/dashboard/games/{game_id}/settings")
def configure(request, game_id: int, data: Settings):
    game = owned(request, game_id)
    services.configure_game(request.auth, game, **data.model_dump())
    return refreshed(request, game)


@api.post("/dashboard/games/{game_id}/achievements")
def define(request, game_id: int, data: Definition):
    game = owned(request, game_id)
    services.save_achievement(request.auth, game, **data.model_dump())
    return refreshed(request, game)


@api.post("/dashboard/games/{game_id}/keys")
def keys(request, game_id: int, data: KeyChange):
    game = owned(request, game_id)
    if data.action == "revoke":
        services.revoke_key(request.auth, game, data.environment)
        key = None
    else:
        key = services.rotate_key(
            request.auth, game, data.environment, replace=data.action == "rotate"
        )
    return {"game": refreshed(request, game), "key": key}


@api.post("/dashboard/games/{game_id}/reset")
def reset(request, game_id: int, data: Reset):
    game = owned(request, game_id)
    reset_game(request.auth, game, data.environment, data.scope)
    return refreshed(request, game)


@api.get("/dashboard/games/{game_id}/clients/{target}")
def download(request, game_id: int, target: str):
    owned(request, game_id)
    if target not in TARGETS:
        raise Http404
    filename, content = render_client(target, api_base_url(request))
    response = HttpResponse(content, content_type="text/plain; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
