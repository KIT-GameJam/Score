from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError

from jams.models import Environment, Game
from jams.services import rotate_key


class Command(BaseCommand):
    help = "Issue a game key. The full value is printed once to stdout."

    def add_arguments(self, parser):
        parser.add_argument("game_id", type=int)
        parser.add_argument("environment", choices=Environment.values)
        parser.add_argument(
            "--replace", action="store_true", help="Revoke the current key if present."
        )

    def handle(self, *args, **options):
        try:
            game = (
                Game.objects.active().select_related("owner").get(pk=options["game_id"])
            )
            return rotate_key(
                game.owner, game, options["environment"], replace=options["replace"]
            )
        except (Game.DoesNotExist, PermissionDenied) as exc:
            raise CommandError("Game or owner unavailable.") from exc
        except ValidationError as exc:
            raise CommandError("Use --replace to revoke the existing key.") from exc
