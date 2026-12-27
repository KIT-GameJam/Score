from django.urls import path

from .game import api
from .views import health

urlpatterns = [
    path("health", health, name="health"),
    path("v1/", api.urls),
]
