from django.contrib import admin

from .actions import ManagedAdmin, undo_action
from .models import Action


@admin.register(Action)
class ActionAdmin(ManagedAdmin):
    actions = (undo_action,)
    list_display = (
        "__str__",
        "actor",
        "created_at",
        "jam",
        "game",
        "environment",
        "affected_count",
        "skipped_count",
        "reversal",
    )
    list_select_related = ("actor", "jam", "game", "reversal", "reverses")
    list_filter = ("jam", "game", "environment", "scope")
    readonly_fields = (
        "created_at",
        "snapshot",
        "affected_count",
        "skipped_count",
        "reversal",
    )
