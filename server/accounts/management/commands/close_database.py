"""Keep the tables for the server alone."""

from itertools import product

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

# Roles through which a host can offer the tables on the web, without passing by this server
# (the "Data API" of Neon or Supabase).
WEB_ROLES = ("PUBLIC", "anon", "anonymous", "authenticated")


class Command(BaseCommand):
    """Take away every right on the tables from the other roles of the database."""

    help = "Take away every right on the tables from the roles open to the web."

    def handle(self, *args: object, **options: object) -> None:
        """Close the tables that exist, and those to come."""
        del args, options
        with connection.cursor() as cursor:
            cursor.execute("SELECT rolname FROM pg_roles")
            roles = {"PUBLIC", *(name for (name,) in cursor.fetchall())}
            closed = [role for role in WEB_ROLES if role in roles]
            for role, target in product(closed, ("TABLES", "SEQUENCES")):
                cursor.execute(f"REVOKE ALL ON ALL {target} IN SCHEMA public FROM {role}")
                # The rights given in advance, for the whole database then for this schema.
                for scope in ("", "IN SCHEMA public"):
                    cursor.execute(
                        f"ALTER DEFAULT PRIVILEGES {scope} REVOKE ALL ON {target} FROM {role}"
                    )
            cursor.execute(
                "SELECT count(*) FROM information_schema.role_table_grants"
                " WHERE table_schema = 'public' AND grantee = ANY(%s)",
                [list(WEB_ROLES)],
            )
            left = cursor.fetchone()[0]
        self.stdout.write(f"Closed to {', '.join(closed)}. Rights left: {left}")
        if left:
            msg = "The tables are still open to the web"
            raise CommandError(msg)
