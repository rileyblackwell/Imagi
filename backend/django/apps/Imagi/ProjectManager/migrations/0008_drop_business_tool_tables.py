"""
Drop the tables of the removed Sell, Marketing and Operate apps.

Those apps (products, orders and Stripe settings; text campaigns, contacts and
ad connections; the ledger and app monitoring) were never fully built out and
have been taken out of Imagi. Their tables would otherwise stay behind in
databases that ran their migrations, and every one of them has a foreign key
to ProjectManager_project, so a leftover row would make deleting its project
fail. So this drops them, children first, and forgets those apps' migration
records, content types and permissions.

Databases that never had the apps (new ones, and the test database) have
none of these tables, and the migration does nothing there. It cannot be
reversed: the data is gone.
"""

from django.db import migrations
from django.db.migrations.recorder import MigrationRecorder

APP_LABELS = ('Sell', 'Marketing', 'Operate')

# Children before the tables they point at, so each drop is clean even where
# the database won't cascade (SQLite).
TABLES = (
    'Sell_usageevent',
    'Sell_orderitem',
    'Sell_subscription',
    'Sell_order',
    'Sell_customer',
    'Sell_product',
    'Sell_sellsettings',
    'Marketing_message',
    'Marketing_campaign',
    'Marketing_contact',
    'Marketing_addraft',
    'Marketing_adcampaign',
    'Marketing_adconnection',
    'Marketing_marketingsettings',
    'Operate_transaction',
    'Operate_invoice',
    'Operate_operationstask',
    'Operate_uptimecheck',
    'Operate_pageview',
    'Operate_appmonitor',
)


def drop_business_tool_tables(apps, schema_editor):
    connection = schema_editor.connection
    existing = set(connection.introspection.table_names())
    cascade = ' CASCADE' if connection.vendor == 'postgresql' else ''
    migrations_table = MigrationRecorder.Migration._meta.db_table
    with connection.cursor() as cursor:
        for table in TABLES:
            if table in existing:
                cursor.execute(f'DROP TABLE {schema_editor.quote_name(table)}{cascade}')
        cursor.execute(
            f'DELETE FROM {schema_editor.quote_name(migrations_table)} WHERE app IN (%s, %s, %s)',
            list(APP_LABELS),
        )
    # Their permissions (and admin log entries' links) go with the content types.
    ContentType = apps.get_model('contenttypes', 'ContentType')
    ContentType.objects.filter(app_label__in=APP_LABELS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('ProjectManager', '0007_project_last_opened_at'),
        ('contenttypes', '__latest__'),
        ('auth', '__latest__'),
        ('admin', '__latest__'),
    ]

    operations = [
        migrations.RunPython(drop_business_tool_tables, migrations.RunPython.noop),
    ]
