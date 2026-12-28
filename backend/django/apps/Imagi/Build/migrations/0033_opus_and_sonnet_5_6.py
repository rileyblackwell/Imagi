from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("Build", "0032_project_memory_entries"),
    ]

    operations = [
        migrations.AlterField(
            model_name="agentconversation",
            name="model_name",
            field=models.CharField(
                choices=[
                    ("claude-haiku-5-5", "Claude Haiku 5.5"),
                    ("claude-sonnet-5-6", "Claude Sonnet 5.6"),
                    ("claude-opus-5-6", "Claude Opus 5.6"),
                    ("claude-fable-5-2", "Claude Fable 5.2"),
                    ("gpt-6-luna", "GPT 6 Luna"),
                    ("gpt-6.1-terra", "GPT 6.1 Terra"),
                    ("gpt-6.2-sol", "GPT 6.2 Sol"),
                    ("gpt-6.3-astra", "GPT 6.3 Astra"),
                    ("gpt-5.6-luna", "gpt-5.6-luna (now Claude Haiku 5.5)"),
                    ("gpt-5.6-terra", "gpt-5.6-terra (now Claude Opus 5.6)"),
                    ("gpt-5.6-sol", "gpt-5.6-sol (now Claude Opus 5.6)"),
                    ("claude-fable-5-1", "claude-fable-5-1 (now Claude Fable 5.2)"),
                    ("gpt-6.1-sol", "gpt-6.1-sol (now GPT 6.2 Sol)"),
                    ("gpt-6-astra", "gpt-6-astra (now GPT 6.3 Astra)"),
                    ("claude-opus-5-5", "claude-opus-5-5 (now Claude Opus 5.6)"),
                    ("claude-sonnet-5-5", "claude-sonnet-5-5 (now Claude Sonnet 5.6)"),
                ],
                max_length=50,
            ),
        ),
    ]
