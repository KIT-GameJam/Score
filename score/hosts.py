from django.conf import settings
from django.http import HttpResponseNotFound
from django.utils.cache import add_never_cache_headers


def route_by_host(get_response):
    def middleware(request):
        host = request.get_host().partition(":")[0].lower().rstrip(".")
        if host == settings.API_HOST:
            if request.path_info.startswith(settings.STATIC_URL):
                return HttpResponseNotFound()
            request.urlconf = "gateway.api_urls"
            return get_response(request)
        response = get_response(request)
        if request.path_info.startswith(("/api/", "/auth/")):
            add_never_cache_headers(response)
            response["Referrer-Policy"] = "no-referrer"
        return response

    return middleware
