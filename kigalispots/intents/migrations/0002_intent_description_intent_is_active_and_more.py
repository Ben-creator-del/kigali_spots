import django.db.models
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("intents", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="intent",
            name="description",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="intent",
            name="is_active",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="intent",
            name="sort_order",
            field=models.PositiveIntegerField(default=0),
        ),
    ]
