"""itch.io authorization code flow. Keep the verifier on the server."""

import base64
import hashlib
import json
import secrets
import time
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.hashers import make_password
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from jams.models import User

FAILED = "/dashboard?error=login_failed"
SESSION_KEY = "itch_login"


@require_GET
@never_cache
def start(request):
    if not settings.ITCH_CLIENT_ID:
        return redirect(FAILED)
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    callback = request.build_absolute_uri(reverse("itch-callback"))
    state = secrets.token_urlsafe(32)
    request.session[SESSION_KEY] = {
        "state": state,
        "verifier": verifier,
        "callback": callback,
        "expires": time.time() + 600,
    }
    query = urlencode(
        {
            "client_id": settings.ITCH_CLIENT_ID,
            "scope": "profile:me",
            "redirect_uri": callback,
            "response_type": "code",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "state": state,
        }
    )
    return redirect("https://itch.io/user/oauth?" + query)


def _request(method, path, headers, body=None):
    # Fixed endpoint, no redirects and no token in a loggable URL.
    conn = HTTPSConnection("api.itch.io", timeout=5)
    try:
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("itch.io request rejected")
        return json.loads(response.read(65536))
    finally:
        conn.close()


def _profile(code, attempt):
    token = _request(
        "POST",
        "/oauth/token",
        {"Content-Type": "application/x-www-form-urlencoded"},
        urlencode(
            {
                "client_id": settings.ITCH_CLIENT_ID,
                "grant_type": "authorization_code",
                "code": code,
                "code_verifier": attempt["verifier"],
                "redirect_uri": attempt["callback"],
            }
        ),
    )["access_token"]
    if not isinstance(token, str) or not token:
        raise ValueError("Missing token")
    profile = _request("GET", "/profile", {"Authorization": f"Bearer {token}"})["user"]
    user_id, username = profile["id"], profile["username"]
    if type(user_id) is not int or not 0 < user_id < 2**63:
        raise ValueError("Invalid user ID")
    if (
        not isinstance(username, str)
        or not 1 <= len(username) <= 150
        or "\0" in username
    ):
        raise ValueError("Invalid username")
    username.encode("utf-8")
    return user_id, username


@require_GET
@never_cache
def callback(request):
    attempt = request.session.get(SESSION_KEY)
    if not settings.ITCH_CLIENT_ID or not attempt:
        return redirect(FAILED)
    if attempt["expires"] < time.time():
        del request.session[SESSION_KEY]
        return redirect(FAILED)
    if not constant_time_compare(attempt["state"], request.GET.get("state", "")):
        return redirect(FAILED)
    # A stale callback from another tab must not cancel the current login.
    del request.session[SESSION_KEY]
    if request.GET.get("error") == "access_denied":
        return redirect("/dashboard?error=login_cancelled")
    if not request.GET.get("code") or request.GET.get("error"):
        return redirect(FAILED)

    try:
        user_id, username = _profile(request.GET["code"], attempt)
    except (OSError, HTTPException, ValueError, TypeError, KeyError):
        return redirect(FAILED)

    # Never match a local administrator (or a previous username) by name.
    user, created = User.objects.get_or_create(
        itch_id=user_id,
        defaults={
            "username": "itch_" + secrets.token_hex(16),
            "itch_username": username,
            "password": make_password(None),
        },
    )
    if not user.is_active:
        return redirect(FAILED)
    if not created and user.itch_username != username:
        user.itch_username = username
        user.save(update_fields=["itch_username"])
    login(request, user)
    return redirect("/dashboard")
