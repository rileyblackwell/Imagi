from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("Connections", "0003_chatgpt_tokens"),
    ]

    operations = [
        migrations.AddField(
            model_name="aiaccount",
            name="plan_limit_reached_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
