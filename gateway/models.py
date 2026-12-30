from django.db import models


class LoginWindow(models.Model):
    """Shared across Gunicorn workers. No username or raw address is stored."""

    client = models.CharField(max_length=64, primary_key=True)
    expires_at = models.DateTimeField(db_index=True)
    attempts = models.PositiveIntegerField(default=0)
