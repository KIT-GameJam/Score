from django.conf import settings


def route_by_host(get_response):
    def middleware(request):
        host = request.get_host().partition(":")[0].lower().rstrip(".")
        if host == settings.API_HOST:
            request.urlconf = "gateway.api_urls"
        return get_response(request)

    return middleware


def api_origin(request):
    port = f":{request.get_port()}" if settings.DEBUG else ""
    return {"api_url": f"{request.scheme}://{settings.API_HOST}{port}"}
