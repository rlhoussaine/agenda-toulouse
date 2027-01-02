"""Administration of the accounts."""

from typing import ClassVar

from django.contrib import admin

from accounts.models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    """List of the accounts, to close or delete one."""

    list_display = ("email", "created_at", "is_active", "is_staff")
    search_fields = ("email",)
    fields = ("email", "is_active", "created_at", "last_login")
    readonly_fields: ClassVar = ("email", "created_at", "last_login")

    def has_add_permission(self, request: object) -> bool:
        """Refuse: people create their own account."""
        del request
        return False
