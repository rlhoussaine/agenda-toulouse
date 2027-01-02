"""What we change in the behaviour of django-allauth."""

from base64 import urlsafe_b64encode
from hashlib import sha256
from typing import TYPE_CHECKING

from allauth.mfa.adapter import DefaultMFAAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from cryptography.fernet import Fernet
from django.conf import settings

if TYPE_CHECKING:
    from allauth.socialaccount.models import SocialLogin
    from django.http import HttpRequest


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    """Accounts opened with Google."""

    def pre_social_login(self, request: "HttpRequest", sociallogin: "SocialLogin") -> None:
        """Forget what Google says about the person, except the address kept elsewhere."""
        del request
        sociallogin.account.extra_data = {}
        if sociallogin.is_existing:
            sociallogin.account.save(update_fields=["extra_data"])


class MFAAdapter(DefaultMFAAdapter):
    """Two-factor authentication."""

    def encrypt(self, text: str) -> str:
        """Encrypt a secret: a copy of the database is not enough to make the codes."""
        return _make_cipher().encrypt(text.encode()).decode()

    def decrypt(self, encrypted_text: str) -> str:
        """Return the secret."""
        return _make_cipher().decrypt(encrypted_text.encode()).decode()


def _make_cipher() -> Fernet:
    return Fernet(urlsafe_b64encode(sha256(settings.FIELD_KEY.encode()).digest()))
