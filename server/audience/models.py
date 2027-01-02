"""Daily totals. Nothing here describes a visitor."""

from typing import ClassVar

from django.db import models


class Kind(models.TextChoices):
    """What is counted."""

    PAGE = "page", "page vue"
    SOURCE = "source", "arrivée depuis un autre site"
    VENUE = "venue", "clic vers un lieu"
    SHOW = "show", "clic vers un spectacle"


class DailyCount(models.Model):
    """How many times something happened in a day."""

    day = models.DateField("jour")
    kind = models.CharField("sorte", max_length=10, choices=Kind)
    name = models.CharField("nom", max_length=300)
    total = models.PositiveIntegerField(default=1)

    class Meta:
        """One line per thing and per day."""

        constraints: ClassVar = [
            models.UniqueConstraint(fields=["day", "kind", "name"], name="one_count_per_day")
        ]

    def __str__(self) -> str:
        """Return what is counted."""
        return f"{self.day} {self.name}"
