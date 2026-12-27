"""Stable JSON errors for games and the dashboard. Never echo credentials."""

import logging

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, JsonResponse
from ninja import NinjaAPI
from ninja.errors import AuthenticationError, HttpError, Throttled
from ninja.errors import ValidationError as InputError

from jams.services import NameUnavailable

logger = logging.getLogger("django.request")


def error(status, code, message):
    return JsonResponse({"error": {"code": code, "message": message}}, status=status)


def install_handlers(api: NinjaAPI, *, game=False):
    @api.exception_handler(InputError)
    def invalid_input(request, exc):
        return error(400, "invalid_input", "Check the required fields and their types.")

    @api.exception_handler(ValidationError)
    def invalid_value(request, exc):
        code = getattr(exc, "code", None)
        if game or not code:
            code = "invalid_input"
        return error(400, code, exc.messages[0])

    @api.exception_handler(NameUnavailable)
    def unavailable(request, exc):
        return error(403, "name_unavailable", "Choose another arcade name.")

    @api.exception_handler(AuthenticationError)
    def unauthorized(request, exc):
        if game:
            return error(401, "invalid_key", "A valid game key is required.")
        return error(401, "unauthorized", "Sign in to continue.")

    @api.exception_handler(PermissionDenied)
    def forbidden(request, exc):
        return error(403, "forbidden", "You cannot perform this action.")

    @api.exception_handler(Http404)
    def missing(request, exc):
        return error(404, "not_found", "Resource not found.")

    @api.exception_handler(Throttled)
    def rate_limited(request, exc):
        response = error(429, "rate_limited", "Too many requests. Try again later.")
        response["Retry-After"] = str(exc.wait)
        return response

    @api.exception_handler(HttpError)
    def http_error(request, exc):
        if exc.status_code == 403:
            return forbidden(request, exc)
        return error(exc.status_code, "invalid_input", "Check the JSON request.")

    @api.exception_handler(Exception)
    def unexpected(request, exc):
        logger.exception("Request failed on %s", request.path, exc_info=exc)
        return error(500, "internal_error", "An unexpected error occurred.")
