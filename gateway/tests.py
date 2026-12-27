from django.conf import settings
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
        for host, expected in [(settings.SITE_HOST, 302), (settings.API_HOST, 404)]:
            with self.subTest(host=host):
                response = self.client.get("/admin/", secure=True, HTTP_HOST=host)
                self.assertEqual(response.status_code, expected)

    def test_unknown_host_is_rejected(self):
        response = self.client.get("/health", secure=True, HTTP_HOST="invalid.example")
        self.assertEqual(response.status_code, 400)
