from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("ai_agent", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="aimodelconfig",
            name="provider",
            field=models.CharField(
                choices=[
                    ("openai", "OpenAI"),
                    ("anthropic", "Anthropic"),
                    ("groq", "Groq"),
                    ("local", "Local"),
                ],
                default="openai",
                max_length=20,
            ),
        ),
    ]
