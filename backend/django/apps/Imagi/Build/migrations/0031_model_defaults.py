from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("Build", "0030_superseded_models"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ModelDefaults",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("coordinator_model_name", models.CharField(max_length=50)),
                ("coordinator_reasoning_effort", models.CharField(max_length=10)),
                (
                    "coordinator_service_tier",
                    models.CharField(
                        blank=True,
                        choices=[("", "Standard"), ("fast", "Fast"), ("ultrafast", "Ultrafast")],
                        default="",
                        max_length=10,
                    ),
                ),
                ("thread_model_name", models.CharField(max_length=50)),
                ("thread_reasoning_effort", models.CharField(max_length=10)),
                (
                    "thread_service_tier",
                    models.CharField(
                        blank=True,
                        choices=[("", "Standard"), ("fast", "Fast"), ("ultrafast", "Ultrafast")],
                        default="",
                        max_length=10,
                    ),
                ),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "user",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="model_defaults",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
        ),
    ]
