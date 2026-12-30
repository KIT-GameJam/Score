from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from moderation.actions import (
    ManagedAdmin,
    download_results,
    remove_entry,
    reset_results,
)
from moderation.services import can_manage

from .models import (
    Achievement,
    Game,
    GameKey,
    Jam,
    Participation,
    Player,
    Unlock,
    User,
)


@admin.register(User)
class DeveloperAdmin(UserAdmin):
    readonly_fields = (*UserAdmin.readonly_fields, "itch_id", "itch_username")
    fieldsets = (
        *UserAdmin.fieldsets,
        ("itch.io", {"fields": ("itch_id", "itch_username")}),
    )


class RegisterAdmin(ManagedAdmin):
    def has_add_permission(self, request):
        return can_manage(request.user)


@admin.register(Jam)
class JamAdmin(RegisterAdmin):
    actions = (remove_entry, download_results)
    list_display = ("id", "name", "removed_at")
    search_fields = ("name",)


@admin.register(Game)
class GameAdmin(RegisterAdmin):
    actions = (remove_entry, reset_results, download_results)
    list_display = ("id", "title", "jam", "owner", "unit", "direction", "removed_at")
    list_filter = ("jam",)
    search_fields = ("title",)
    fields = ("jam", "owner", "title", "unit", "direction")
    readonly_fields = ("unit", "direction")

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "jam":
            kwargs["queryset"] = Jam.objects.active()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(GameKey)
class GameKeyAdmin(ManagedAdmin):
    fields = list_display = (
        "game",
        "environment",
        "prefix",
        "created_at",
        "revoked_at",
    )
    list_filter = ("environment",)


@admin.register(Player)
class PlayerAdmin(ManagedAdmin):
    actions = (remove_entry,)
    list_display = ("name", "jam", "environment", "removed_at")
    list_filter = ("jam", "environment")
    search_fields = ("name",)


@admin.register(Participation)
class ParticipationAdmin(ManagedAdmin):
    actions = (remove_entry,)
    list_display = ("player", "game", "progress", "highscore", "removed_at")
    list_filter = ("game", "player__environment")
    search_fields = ("player__name",)


@admin.register(Achievement)
class AchievementAdmin(ManagedAdmin):
    actions = (remove_entry,)
    list_display = ("identifier", "game", "name", "removed_at")
    list_filter = ("game",)


@admin.register(Unlock)
class UnlockAdmin(ManagedAdmin):
    actions = (remove_entry,)
    list_display = ("id", "participation__player", "achievement", "removed_at")
    list_select_related = ("participation__player", "achievement")
    list_filter = ("achievement__game", "participation__player__environment")
