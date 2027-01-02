"""Accounts of the visitors."""

from django.apps import AppConfig
from django.contrib.admin.apps import AdminConfig


class AccountsConfig(AppConfig):
    """Accounts of the visitors."""

    name = "accounts"
    verbose_name = "Comptes"


class SecureAdminConfig(AdminConfig):
    """Replaces the administration of Django."""

    default_site = "accounts.sites.SecureAdminSite"
