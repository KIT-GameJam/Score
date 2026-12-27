from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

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


class RegisterAdmin(admin.ModelAdmin):
    """Keep edits and removals on the validated service paths."""

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Jam)
class JamAdmin(RegisterAdmin):
    list_display = ("id", "name", "removed_at")
    search_fields = ("name",)


@admin.register(Game)
class GameAdmin(RegisterAdmin):
    list_display = ("id", "title", "jam", "owner", "unit", "direction", "removed_at")
    list_filter = ("jam",)
    search_fields = ("title",)
    fields = ("jam", "owner", "title", "unit", "direction")
    readonly_fields = ("unit", "direction")

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "jam":
            kwargs["queryset"] = Jam.objects.active()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class InspectAdmin(RegisterAdmin):
    def has_add_permission(self, request):
        return False


@admin.register(GameKey)
class GameKeyAdmin(InspectAdmin):
    fields = list_display = (
        "game",
        "environment",
        "prefix",
        "created_at",
        "revoked_at",
    )
    list_filter = ("environment",)


@admin.register(Player)
class PlayerAdmin(InspectAdmin):
    list_display = ("name", "jam", "environment", "removed_at")
    list_filter = ("jam", "environment")
    search_fields = ("name",)


@admin.register(Participation)
class ParticipationAdmin(InspectAdmin):
    list_display = ("player", "game", "progress", "highscore", "removed_at")
    list_filter = ("game", "player__environment")
    search_fields = ("player__name",)


@admin.register(Achievement)
class AchievementAdmin(InspectAdmin):
    list_display = ("identifier", "game", "name", "removed_at")
    list_filter = ("game",)


@admin.register(Unlock)
class UnlockAdmin(InspectAdmin):
    list_display = ("id", "participation__player", "achievement", "removed_at")
    list_filter = ("achievement__game", "participation__player__environment")
