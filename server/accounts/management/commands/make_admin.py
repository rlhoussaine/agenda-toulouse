"""Open the administration to an account."""

from argparse import ArgumentParser

from django.core.management.base import BaseCommand, CommandError

from accounts.models import User


class Command(BaseCommand):
    """Open the administration to an account that already exists."""

    help = "Open the administration to an account that already exists."

    def add_arguments(self, parser: ArgumentParser) -> None:
        """Read the address."""
        parser.add_argument("email")

    def handle(self, *args: object, **options: str) -> None:
        """Change the account."""
        del args
        if not User.objects.filter(email=options["email"].lower()).update(
            is_staff=True, is_superuser=True
        ):
            msg = "No account with this address"
            raise CommandError(msg)
