"""The administration, open only with two-factor authentication."""

from typing import TYPE_CHECKING

from allauth.mfa.adapter import get_adapter
from django.contrib.admin import AdminSite
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse

if TYPE_CHECKING:
    from django.http import HttpRequest, HttpResponse


class SecureAdminSite(AdminSite):
    """Signs in like the rest of the website, and refuses an account without second factor."""

    site_header = site_title = "Gestion d'Agenda Toulouse"

    def has_permission(self, request: "HttpRequest") -> bool:
        """Return whether this person may open the administration."""
        return super().has_permission(request) and get_adapter().is_mfa_enabled(request.user)

    def login(self, request: "HttpRequest", extra_context: object = None) -> "HttpResponse":
        """Send to the sign-in page, or to the page that sets up the second factor."""
        del extra_context
        if not request.user.is_authenticated:
            return redirect_to_login(reverse("admin:index"))
        if not super().has_permission(request):
            raise PermissionDenied
        return redirect("admin:index" if self.has_permission(request) else "mfa_index")
