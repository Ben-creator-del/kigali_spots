import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def reject_anonymous_reviews(apps, schema_editor):
    Review = apps.get_model("reviews", "Review")
    Review.objects.using(schema_editor.connection.alias).filter(user__isnull=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("reviews", "0002_review_review_valid_moderation_status_and_more"),
    ]

    operations = [
        migrations.RunPython(reject_anonymous_reviews, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="review",
            name="user",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="place_reviews",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddConstraint(
            model_name="review",
            constraint=models.CheckConstraint(
                condition=models.Q(("user__isnull", False)),
                name="review_requires_authenticated_user",
            ),
        ),
    ]
