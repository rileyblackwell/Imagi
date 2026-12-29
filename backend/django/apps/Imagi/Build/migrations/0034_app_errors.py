import django.db.models.deletion
from django.db import migrations, models


def drop_errors_nobody_approved(apps, schema_editor):
    """Errors used to be staged on the coordinator without asking. Any that
    never started would start with its next run, so they are cleared; one
    that is still there is reported again when the app is opened."""
    AgentConversation = apps.get_model('Build', 'AgentConversation')
    AgentConversation.objects.filter(
        kind='lead', queued_prompt__startswith='[App error]',
    ).update(queued_prompt='')


class Migration(migrations.Migration):

    dependencies = [
        ("ProjectManager", "0009_project_check_instructions"),
        ("Build", "0033_opus_and_sonnet_5_6"),
    ]

    operations = [
        migrations.CreateModel(
            name="AppError",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("signature", models.CharField(max_length=40)),
                ("text", models.TextField()),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("waiting", "Waiting for the user"),
                            ("fixing", "Being fixed"),
                            ("dismissed", "Dismissed"),
                        ],
                        default="waiting",
                        max_length=10,
                    ),
                ),
                ("sent_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "project",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="app_errors",
                        to="ProjectManager.project",
                    ),
                ),
                (
                    "sent_to",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="app_errors",
                        to="Build.agentconversation",
                    ),
                ),
            ],
            options={
                "db_table": "Build_apperror",
            },
        ),
        migrations.AddConstraint(
            model_name="apperror",
            constraint=models.UniqueConstraint(fields=("project", "signature"), name="one_row_per_app_error"),
        ),
        migrations.RunPython(drop_errors_nobody_approved, migrations.RunPython.noop),
    ]
