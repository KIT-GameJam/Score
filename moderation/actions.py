from django import forms
from django.contrib import admin, messages
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.core.exceptions import PermissionDenied, ValidationError
from django.template.response import TemplateResponse

from jams.models import Environment, Participation, Unlock

from . import services
from .exports import export_results
from .models import Action, Scope


class ManagedAdmin(admin.ModelAdmin):
    """Grant inspection and explicit actions without generic edit or delete."""

    def has_module_permission(self, request):
        return services.can_manage(request.user)

    def has_view_permission(self, request, obj=None):
        return services.can_manage(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class EnvironmentForm(forms.Form):
    environment = forms.ChoiceField(
        choices=Environment.choices, widget=forms.RadioSelect
    )


class ResetForm(EnvironmentForm):
    scope = forms.ChoiceField(
        choices=[
            (
                Scope.FULL,
                "Full reset including participation, progress, high scores and unlocks",
            ),
            (
                Scope.HIGHSCORE,
                "High scores only, keeping participation, progress and unlocks",
            ),
        ],
        widget=forms.RadioSelect,
    )


class ExportForm(EnvironmentForm):
    file_format = forms.ChoiceField(
        choices=[("json", "JSON"), ("csv", "CSV")], widget=forms.RadioSelect
    )


def _confirmation(
    model_admin, request, queryset, operation, label, apply, form_class=forms.Form
):
    if not services.can_manage(request.user):
        raise PermissionDenied
    items = list(queryset[:2])
    if len(items) != 1:
        model_admin.message_user(request, "Select exactly one entry.", messages.ERROR)
        return None
    target = items[0]
    form = form_class(request.POST if request.POST.get("confirm") == "yes" else None)
    if form.is_valid():
        try:
            result = apply(request.user, target, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            if result is None:
                model_admin.message_user(
                    request, "No matching results to reset.", messages.INFO
                )
                return None
            if isinstance(result, Action):
                if result.reverses_id and result.scope == Scope.HIGHSCORE:
                    model_admin.message_user(
                        request,
                        f"{result.affected_count} restored, {result.skipped_count} skipped.",
                        messages.WARNING if result.skipped_count else messages.SUCCESS,
                    )
                else:
                    model_admin.message_user(
                        request, f"Recorded {result}.", messages.SUCCESS
                    )
                return None
            return result
    if isinstance(target, Action):
        jam, game, environment = target.jam, target.game, target.environment
    else:
        jam, game, environment = services.target_scope(target)
    detail = str(target)
    if isinstance(target, Participation):
        detail = f"{target.player.name} · participation #{target.pk}"
    if isinstance(target, Unlock):
        detail = f"{target.participation.player.name} · {target.achievement.identifier}"
    return TemplateResponse(
        request,
        "admin/moderation/confirm.html",
        {
            **model_admin.admin_site.each_context(request),
            "title": label,
            "form": form,
            "opts": model_admin.opts,
            "action": operation.__name__,
            "selected": ACTION_CHECKBOX_NAME,
            "target": target,
            "detail": detail,
            "jam": jam,
            "game": game,
            "environment": environment,
        },
    )


@admin.action(description="Remove an entry…")
def remove_entry(model_admin, request, queryset):
    return _confirmation(
        model_admin, request, queryset, remove_entry, "Remove entry", services.remove
    )


@admin.action(description="Reset game results…")
def reset_results(model_admin, request, queryset):
    return _confirmation(
        model_admin,
        request,
        queryset,
        reset_results,
        "Reset game results",
        services.reset_game,
        ResetForm,
    )


@admin.action(description="Export results as CSV or JSON…")
def download_results(model_admin, request, queryset):
    return _confirmation(
        model_admin,
        request,
        queryset,
        download_results,
        "Download results",
        export_results,
        ExportForm,
    )


@admin.action(description="Undo an action…")
def undo_action(model_admin, request, queryset):
    return _confirmation(
        model_admin, request, queryset, undo_action, "Undo action", services.undo
    )
