"""The shows, and what the visitors thought of them."""

from typing import ClassVar

from django.conf import settings
from django.db import models


class Venue(models.Model):
    """A venue of the agenda."""

    # The identifier of the pages, such as "theatre-sorano".
    id = models.CharField(primary_key=True, max_length=100)
    name = models.CharField("nom", max_length=200)

    class Meta:
        """Names displayed by the administration."""

        verbose_name = "lieu"
        verbose_name_plural = "lieux"

    def __str__(self) -> str:
        """Return the name."""
        return self.name


class Show(models.Model):
    """A show of the agenda. It stays here after its last performance."""

    # The identifier of the pages, such as "theatre-sorano/le-cid".
    id = models.CharField(primary_key=True, max_length=300)
    title = models.TextField("titre")
    venue = models.CharField("lieu", max_length=200)
    first_day = models.DateField("premier jour")
    last_day = models.DateField("dernier jour")

    class Meta:
        """Names displayed by the administration."""

        verbose_name = "spectacle"

    def __str__(self) -> str:
        """Return the title."""
        return self.title


class Opinion(models.IntegerChoices):
    """A quick opinion. There is no text, so nothing to moderate."""

    GOOD = 1, "Je conseille"
    MIXED = 2, "Mitigé"
    BAD = 3, "Déçu"


class Review(models.Model):
    """A show seen by an account, with an opinion or not."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews"
    )
    show = models.ForeignKey(Show, on_delete=models.PROTECT, related_name="reviews")
    opinion = models.PositiveSmallIntegerField("avis", choices=Opinion, null=True)
    created_at = models.DateTimeField("donné le", auto_now_add=True)

    class Meta:
        """An account has one opinion on a show."""

        verbose_name = "avis"
        verbose_name_plural = "avis"
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["user", "show"], name="one_review_per_show")
        ]

    def __str__(self) -> str:
        """Return the show."""
        return str(self.show)
