from django.conf import settings
from django.templatetags.static import static
from django.test import TestCase


class HostRoutingTests(TestCase):
    def test_api_health(self):
        response = self.client.get("/health", secure=True, HTTP_HOST=settings.API_HOST)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_health_is_api_only(self):
        response = self.client.get("/health", secure=True, HTTP_HOST=settings.SITE_HOST)
        self.assertEqual(response.status_code, 404)

    def test_admin_is_website_only(self):
        response = self.client.get("/admin", secure=True, HTTP_HOST=settings.SITE_HOST)
        self.assertEqual((response.status_code, response.url), (301, "/admin/"))
        self.assertEqual(
            self.client.get(
                "/admin", secure=True, HTTP_HOST=settings.API_HOST
            ).status_code,
            404,
        )
        for host, expected in [(settings.SITE_HOST, 302), (settings.API_HOST, 404)]:
            with self.subTest(host=host):
                response = self.client.get("/admin/", secure=True, HTTP_HOST=host)
                self.assertEqual(response.status_code, expected)

    def test_admin_login_renders_and_serves_its_stylesheet(self):
        website = {"secure": True, "HTTP_HOST": settings.SITE_HOST}
        login = self.client.get("/admin/login/", **website)
        self.assertEqual(login.status_code, 200)
        stylesheet = static("admin/css/base.css")
        self.assertContains(login, stylesheet)
        response = self.client.get(stylesheet, **website)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"].split(";")[0], "text/css")
        self.assertTrue(b"".join(response.streaming_content))

    def test_api_does_not_expose_admin_login_or_static_files(self):
        for path in ("/admin/login/", static("admin/css/base.css")):
            with self.subTest(path=path):
                response = self.client.get(
                    path, secure=True, HTTP_HOST=settings.API_HOST
                )
                self.assertEqual(response.status_code, 404)

    def test_unknown_host_is_rejected(self):
        with self.assertLogs("django.security.DisallowedHost", level="ERROR"):
            response = self.client.get(
                "/health", secure=True, HTTP_HOST="invalid.example"
            )
        self.assertEqual(response.status_code, 400)
