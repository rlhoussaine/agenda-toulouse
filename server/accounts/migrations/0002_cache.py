"""Create the table of the cache, where the numbers of attempts are counted."""

from django.core.management import call_command
from django.db import migrations


def create_table(_apps: object, schema_editor: object) -> None:
    """Create the table, unless it exists."""
    call_command("createcachetable", database=schema_editor.connection.alias, verbosity=0)


class Migration(migrations.Migration):
    """Create the table of the cache."""

    dependencies = [("accounts", "0001_initial")]
    operations = [migrations.RunPython(create_table, migrations.RunPython.noop)]
