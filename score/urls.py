from django.contrib import admin
from django.urls import path

from gateway import itch, website

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", website.api.urls),
    path("auth/login", itch.start, name="itch-login"),
    path("auth/callback", itch.callback, name="itch-callback"),
]
