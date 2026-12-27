"""Export an explicit allowlist of public result fields for one environment."""

import csv
import json

from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Prefetch
from django.http import HttpResponse, JsonResponse

from jams.models import Environment, Game, Jam, Participation, Unlock

from .services import can_manage


def _results(jam_id, game_id, environment):
    rows = Participation.objects.active().filter(
        game__jam_id=jam_id, player__environment=environment
    )
    if game_id is not None:
        rows = rows.filter(game_id=game_id)
    rows = (
        rows.select_related("game", "player")
        .prefetch_related(
            Prefetch(
                "unlocks",
                queryset=Unlock.objects.active()
                .select_related("achievement")
                .order_by("achievement__identifier"),
            )
        )
        .order_by("game_id", "player__name")
    )
    for row in rows:
        yield {
            "game_id": row.game_id,
            "name": row.player.name,
            "progress": row.progress,
            "highscore": row.highscore,
            "unit": row.game.unit,
            "direction": row.game.direction,
            "achievements": [
                unlock.achievement.identifier for unlock in row.unlocks.all()
            ],
        }


def export_results(actor, target, environment, file_format):
    if not can_manage(actor):
        raise PermissionDenied
    if (
        type(target) not in (Jam, Game)
        or environment not in Environment.values
        or file_format not in ("json", "csv")
    ):
        raise ValidationError(
            "Choose a jam or game, environment and format.", code="invalid_input"
        )
    target = type(target).objects.active().filter(pk=target.pk).first()
    if not target:
        raise ValidationError(
            "Restore the jam or game before exporting it.", code="invalid_input"
        )
    game_id = target.pk if isinstance(target, Game) else None
    jam_id = target.jam_id if game_id else target.pk
    scope = {"jam_id": jam_id, "game_id": game_id, "environment": environment}
    results = _results(**scope)
    if file_format == "json":
        response = JsonResponse({"scope": scope, "results": list(results)})
    else:
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        writer = csv.DictWriter(
            response,
            fieldnames=[
                "jam_id",
                "selected_game_id",
                "environment",
                "game_id",
                "name",
                "progress",
                "highscore",
                "unit",
                "direction",
                "achievements",
            ],
        )
        writer.writeheader()
        for result in results:
            # Only numeric IDs, integers, controlled enums and alphanumeric
            # arcade names are standalone cells. IDs with punctuation stay
            # inside a JSON array, never in the first position of a cell.
            result["achievements"] = json.dumps(result["achievements"])
            writer.writerow(
                dict(
                    result,
                    jam_id=jam_id,
                    selected_game_id=game_id,
                    environment=environment,
                )
            )

    stem = f"jam-{jam_id}" + (f"-game-{game_id}" if game_id else "")
    response["Content-Disposition"] = (
        f'attachment; filename="{stem}-{environment}.{file_format}"'
    )
    response["Cache-Control"] = "private, no-store"
    return response
