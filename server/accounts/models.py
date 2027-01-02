"""The account of a visitor."""

from typing import ClassVar
from uuid import uuid4

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


class UserManager(BaseUserManager):
    """Creates the accounts."""

    def create_user(self, email: str, **fields: object) -> "User":
        """Create an account without password: one signs in with a code or with Google."""
        user = self.model(email=self.normalize_email(email).lower(), **fields)
        user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, **fields: object) -> "User":
        """Create the account of an administrator."""
        fields.pop("password", None)
        return self.create_user(email, is_staff=True, is_superuser=True, **fields)


class User(AbstractBaseUser, PermissionsMixin):
    """An account, with as little personal data as possible: an e-mail address."""

    # Random, so that it tells neither the number of accounts nor their order.
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    email = models.EmailField("adresse e-mail", unique=True)
    is_active = models.BooleanField("actif", default=True)
    is_staff = models.BooleanField("administrateur", default=False)
    created_at = models.DateTimeField("créé le", auto_now_add=True)

    objects: ClassVar[UserManager] = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    class Meta:
        """Names displayed by the administration."""

        verbose_name = "compte"
        verbose_name_plural = "comptes"

    def __str__(self) -> str:
        """Return the address."""
        return self.email
