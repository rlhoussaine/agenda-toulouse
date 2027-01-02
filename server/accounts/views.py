"""Pages of the account."""

from typing import TYPE_CHECKING

from allauth.account.decorators import reauthentication_required
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_safe

if TYPE_CHECKING:
    from django.http import HttpRequest, HttpResponse


@require_safe
@login_required
def account(request: "HttpRequest") -> "HttpResponse":
    """Show the account of the visitor."""
    return render(request, "accounts/account.html")


@require_http_methods(["GET", "POST"])
@login_required
@reauthentication_required(allow_get=True)
def delete_account(request: "HttpRequest") -> "HttpResponse":
    """Ask for a confirmation, then delete the account and all its data."""
    if request.method == "POST":
        user = request.user
        logout(request)
        user.delete()
        return redirect("/")
    return render(request, "accounts/delete.html")
