from django.conf import settings
from django.http import HttpResponseNotFound


def route_by_host(get_response):
    def middleware(request):
        host = request.get_host().partition(":")[0].lower().rstrip(".")
        if host == settings.API_HOST:
            if request.path_info.startswith(settings.STATIC_URL):
                return HttpResponseNotFound()
            request.urlconf = "gateway.api_urls"
        return get_response(request)

    return middleware
