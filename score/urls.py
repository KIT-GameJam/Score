from django.contrib import admin
from django.urls import path
from django.views.generic import RedirectView

from gateway import itch, signin, website

urlpatterns = [
    path("admin", RedirectView.as_view(url="/admin/", permanent=True)),
    path("admin/login/", signin.admin_login),
    path("admin/", admin.site.urls),
    path("api/", website.api.urls),
    path("auth/login", itch.start, name="itch-login"),
    path("auth/callback", itch.callback, name="itch-callback"),
]
