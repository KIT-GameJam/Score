from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.generic import TemplateView

from gateway import views

urlpatterns = [
    path("", TemplateView.as_view(template_name="home.html"), name="home"),
    path("login/", LoginView.as_view(template_name="login.html", authentication_form=views.StaffLoginForm), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/keys/", views.create_key, name="create_key"),
    path("dashboard/keys/<int:pk>/revoke/", views.revoke_key, name="revoke_key"),
    path("admin/", admin.site.urls),
]
