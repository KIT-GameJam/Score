"""Version 1 of the cookie-free game API."""

import math
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from ninja import NinjaAPI, Schema
from ninja.errors import Throttled
from ninja.security import APIKeyHeader
from pydantic import ConfigDict

from jams import queries, services
from jams.models import Achievement

from .errors import install_handlers


class GameAuth(APIKeyHeader):
    param_name = "X-API-Key"

    @transaction.atomic
    def authenticate(self, request, key):
        # The current key holds its game and environment's shared counter.
        credential = services.resolve_key(key, lock=True)
        if credential is None:
            return None

        now = timezone.now()
        window = timedelta(minutes=1)
        if not credential.window_start or now >= credential.window_start + window:
            credential.window_start = now
            credential.requests = 0
        if credential.requests >= settings.GAME_REQUESTS_PER_MINUTE:
            raise Throttled(
                math.ceil((credential.window_start + window - now).total_seconds())
            )
        credential.requests += 1
        credential.save(update_fields=["window_start", "requests"])
        return credential


api = NinjaAPI(
    title="Score game API",
    version="1",
    urls_namespace="games",
    auth=GameAuth(),
    docs_url=None,
    openapi_url=None,
)
install_handlers(api, game=True)


class PlayerInput(Schema):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str


class ProgressInput(PlayerInput):
    progress: int


class HighScoreInput(PlayerInput):
    value: int


class AchievementInput(PlayerInput):
    achievement: str


def scope(request, *allowed_query):
    # Reject even an attempted override of a key's game or environment.
    for field, values in request.GET.lists():
        if field not in allowed_query or len(values) != 1:
            raise ValidationError("Unexpected or duplicate query parameter.")
    return request.auth.game, request.auth.environment


@api.get("/player")
def player(request, name: str):
    return services.lookup(*scope(request, "name"), name)


@api.post("/player/confirm")
def confirm(request, data: PlayerInput):
    return services.confirm(*scope(request), data.name, key=request.auth)


@api.post("/progress")
def progress(request, data: ProgressInput):
    return services.submit_progress(
        *scope(request), data.name, data.progress, key=request.auth
    )


@api.post("/highscore")
def highscore(request, data: HighScoreInput):
    return services.submit_highscore(
        *scope(request), data.name, data.value, key=request.auth
    )


@api.post("/achievement")
def achievement(request, data: AchievementInput):
    return services.unlock(
        *scope(request), data.name, data.achievement, key=request.auth
    )


@api.get("/achievements")
def achievements(request):
    game, _ = scope(request)
    definitions = Achievement.objects.active().filter(game=game).order_by("identifier")
    return {
        "achievements": [
            {
                "achievement": item.identifier,
                "name": item.name,
                "description": item.description,
            }
            for item in definitions
        ]
    }


@api.get("/leaderboard")
def leaderboard(request, limit: int = 25, offset: int = 0):
    return queries.leaderboard(*scope(request, "limit", "offset"), limit, offset)
