from __future__ import annotations

import uuid
from datetime import timedelta

from django.db import models
from django.utils import timezone

KEEP_FOR = timedelta(hours=24)


class PlannedRoute(models.Model):
    """A calculated route, kept for a day so its detail endpoints can serve it.

    Both columns are finished API payloads. A forecast goes out of date quickly, so there is
    nothing worth normalizing for the long term.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    route = models.JSONField()
    forecast = models.JSONField()

    @classmethod
    def delete_expired(cls) -> None:
        cls.objects.filter(created_at__lt=timezone.now() - KEEP_FOR).delete()
