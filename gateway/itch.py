"""itch.io authorization code flow. Keep the verifier on the server."""

import base64
import hashlib
import json
import re
import secrets
import time
from contextlib import contextmanager
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import SESSION_KEY as AUTH_SESSION_KEY
from django.contrib.auth import login
from django.contrib.auth.hashers import make_password
from django.contrib.sessions.models import Session
from django.db import transaction
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from jams.models import User

from .signin import ITCH_ATTEMPT_KEY as SESSION_KEY
from .signin import throttle

FAILED = "/dashboard?error=login_failed"
ATTEMPT_SECONDS = 600


@contextmanager
def _login_session(request):
    """Serialize login attempts and callbacks on the existing database session."""
    original = request.session
    key = original.session_key
    if not key:
        yield original
        return
    with transaction.atomic():
        Session.objects.select_for_update().filter(pk=key).exists()
        # Discard any session snapshot cached before the provider round trip.
        current = type(original)(session_key=key)
        request.session = current
        yield current
        if not current.modified:
            # A stale callback must not expire another tab's session cookie.
            request.session = original
        elif current.session_key == key:
            # Save in-place changes under the lock. A later middleware save
            # could overwrite the next attempt. Django handles new cookies.
            current.save()
            current.modified = False


@require_GET
@never_cache
def start(request):
    if not settings.ITCH_CLIENT_ID:
        return redirect(FAILED)
    jam_id = None
    if values := request.GET.getlist("jam"):
        # A canonical positive JavaScript safe integer, never a return URL.
        if len(values) != 1 or not re.fullmatch(r"[1-9][0-9]{0,15}", values[0]):
            return redirect(FAILED)
        jam_id = int(values[0])
        if jam_id >= 2**53:
            return redirect(FAILED)

    # A jam venue may share one public IP. Allow a whole jam to sign in.
    if limited := throttle(request, "itch", 120):
        return limited
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    callback = request.build_absolute_uri(reverse("itch-callback"))
    state = secrets.token_urlsafe(32)
    with _login_session(request) as session:
        if AUTH_SESSION_KEY not in session:
            # A new attempt needs a full ten minutes on the browser cookie
            # as well as the database row. In-place updates set no cookie.
            if session.session_key:
                session.cycle_key()
            session.set_expiry(ATTEMPT_SECONDS)
        session[SESSION_KEY] = {
            "state": state,
            "verifier": verifier,
            "callback": callback,
            "jam_id": jam_id,
            "expires": time.time() + ATTEMPT_SECONDS,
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
    if not attempt:
        return redirect(FAILED)
    states = request.GET.getlist("state")
    if len(states) != 1 or not constant_time_compare(attempt["state"], states[0]):
        return redirect(FAILED)
    jam_id = attempt.get("jam_id")
    dashboard = f"/dashboard/jams/{jam_id}" if jam_id is not None else "/dashboard"
    failed = f"{dashboard}?error=login_failed"
    codes = request.GET.getlist("code")
    errors = request.GET.getlist("error")
    profile = None
    if (
        attempt["expires"] > time.time()
        and settings.ITCH_CLIENT_ID
        and not errors
        and len(codes) == 1
        and codes[0]
    ):
        try:
            profile = _profile(codes[0], attempt)
        except OSError, HTTPException, ValueError, TypeError, KeyError:
            pass

    # Never hold a session lock during a call to itch.io. Recheck and consume
    # the attempt together with login, which can rotate the session key.
    with _login_session(request) as session:
        if session.get(SESSION_KEY) != attempt:
            return redirect(FAILED)
        del session[SESSION_KEY]
        if attempt["expires"] <= time.time():
            return redirect(failed)
        if errors == ["access_denied"] and not codes:
            return redirect(f"{dashboard}?error=login_cancelled")
        if profile is None or not _sign_in(request, *profile):
            return redirect(failed)
        request.session.set_expiry(None)
        return redirect(dashboard)


def _sign_in(request, user_id, username):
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
        return False
    if not created and user.itch_username != username:
        user.itch_username = username
        user.save(update_fields=["itch_username"])
    login(request, user)
    return True
