"""Short-lived login limits for the two website sign-in paths."""

import math
from datetime import timedelta

from django.conf import settings
from django.contrib import admin
from django.core.cache import cache
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.cache import never_cache

from .models import LoginWindow

ITCH_ATTEMPT_KEY = "itch_login"


def throttle(request, scope, limit):
    # Only Caddy can reach Gunicorn. It overwrites forwarded addresses.
    # The standalone development server never trusts a forwarded header.
    address = request.META["REMOTE_ADDR"]
    if settings.SECURE_PROXY_SSL_HEADER:
        address = request.headers.get("X-Forwarded-For", address)
    client = salted_hmac("login." + scope, address, algorithm="sha256").hexdigest()

    # Limit maintenance to once per worker per ten minutes of sign-in traffic.
    if cache.add("purge-expired-logins", True, timeout=600):
        request.session.clear_expired()
        LoginWindow.objects.filter(expires_at__lte=timezone.now()).delete()

    with transaction.atomic():
        window, _ = LoginWindow.objects.select_for_update().get_or_create(
            client=client, defaults={"expires_at": timezone.now()}
        )
        now = timezone.now()
        if window.expires_at <= now:
            window.expires_at = now + timedelta(minutes=1)
            window.attempts = 0
        if window.attempts >= limit:
            return HttpResponse(
                "Too many sign-in attempts. Try again in a minute.",
                status=429,
                headers={
                    "Retry-After": str(
                        math.ceil((window.expires_at - now).total_seconds())
                    )
                },
            )
        window.attempts += 1
        window.save(update_fields=["attempts", "expires_at"])
    return None


@never_cache
def admin_login(request):
    if request.method == "POST" and (limited := throttle(request, "admin", 10)):
        return limited
    response = admin.site.login(request)
    if (
        request.method == "POST"
        and response.status_code == 302
        and request.user.is_authenticated
    ):
        # Django keeps anonymous session data when logging in. An old callback
        # must neither replace the admin account nor shorten its new session.
        request.session.pop(ITCH_ATTEMPT_KEY, None)
        request.session.set_expiry(None)
    return response
