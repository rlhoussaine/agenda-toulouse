"""The shows and venues kept by a visitor."""

from typing import ClassVar

from django.conf import settings
from django.db import models


class Favourite(models.Model):
    """A show or a venue kept by an account."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favourites"
    )
    # "theatre-sorano/le-cid", "film/le-cid" or "lieu/theatre-sorano": an identifier of the
    # pages, which does not change when the venue changes its website.
    item = models.CharField(max_length=300)
    added_on = models.DateField()

    class Meta:
        """An account keeps the same thing once."""

        constraints: ClassVar = [
            models.UniqueConstraint(fields=["user", "item"], name="one_favourite_per_item")
        ]

    def __str__(self) -> str:
        """Return the identifier."""
        return self.item
