"""Website sessions and the cookie-free game API."""

from django.conf import settings
from django.contrib.sessions.middleware import SessionMiddleware
from django.http import HttpResponse

from .errors import error

MAX_BODY = 4096


class WebsiteSessionMiddleware(SessionMiddleware):
    def process_response(self, request, response):
        # A late poll or callback may carry a key already rotated by another
        # tab. Never send a cookie deletion for a read of a missing session.
        # Explicit logout calls flush(), which marks the session modified.
        session = getattr(request, "session", None)
        if session is not None and not session.modified and session.is_empty():
            request.COOKIES.pop(settings.SESSION_COOKIE_NAME, None)
        return super().process_response(request, response)


def game_requests(get_response):
    def middleware(request):
        if getattr(request, "urlconf", None) != "gateway.api_urls":
            return get_response(request)
        if not request.path_info.startswith("/v1/"):
            return get_response(request)

        request.COOKIES.clear()
        if request.method == "OPTIONS":
            response = HttpResponse(status=204)
            response["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            response["Access-Control-Allow-Headers"] = (
                "Content-Type, X-API-Key, X-Unity-Version"
            )
            response["Access-Control-Max-Age"] = "600"
        elif (
            not (length := request.META.get("CONTENT_LENGTH") or "0").isascii()
            or not length.isdecimal()
        ):
            response = error(400, "invalid_input", "Invalid request length.")
        elif len(length) > 10 or int(length) > MAX_BODY:
            response = error(413, "body_too_large", "JSON bodies cannot exceed 4 KiB.")
        elif request.method == "POST" and request.content_type != "application/json":
            response = error(400, "invalid_input", "Send JSON with application/json.")
        else:
            response = get_response(request)
            if response.status_code == 404:
                response = error(404, "not_found", "Unknown game endpoint.")
            elif response.status_code == 405:
                allowed = response.get("Allow")
                response = error(405, "method_not_allowed", "Check the HTTP method.")
                if allowed:
                    response["Allow"] = allowed
        response["Access-Control-Allow-Origin"] = "*"
        response["Access-Control-Expose-Headers"] = "Retry-After"
        response["Cache-Control"] = "no-store"
        return response

    return middleware
