import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
import django.db.models
import uuid


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("businesses", "0001_initial"),
        ("places", "0002_placephoto_place_placeamenity"),
    ]

    operations = [
        migrations.AddField(
            model_name="business",
            name="status",
            field=models.CharField(
                choices=[
                    ("DRAFT", "Draft"),
                    ("PENDING", "Pending"),
                    ("APPROVED", "Approved"),
                    ("REJECTED", "Rejected"),
                    ("SUSPENDED", "Suspended"),
                ],
                db_index=True,
                default="PENDING",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="business",
            name="website",
            field=models.URLField(blank=True, max_length=255),
        ),
        migrations.AlterField(
            model_name="business",
            name="owner",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="businesses",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.CreateModel(
            name="BusinessUpdate",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("update_type", models.CharField(
                    choices=[
                        ("TEMPORARY_CLOSURE", "Temporary closure"),
                        ("WIFI_OUTAGE", "WiFi outage"),
                        ("POWER_OUTAGE", "Power outage"),
                        ("SPECIAL_EVENT", "Special event"),
                        ("HOURS_CHANGE", "Hours change"),
                        ("OTHER", "Other"),
                    ],
                    max_length=30,
                )),
                ("message", models.TextField()),
                ("start_at", models.DateTimeField()),
                ("expires_at", models.DateTimeField()),
                ("status", models.CharField(
                    choices=[
                        ("DRAFT", "Draft"),
                        ("ACTIVE", "Active"),
                        ("EXPIRED", "Expired"),
                        ("CANCELLED", "Cancelled"),
                    ],
                    db_index=True,
                    default="ACTIVE",
                    max_length=20,
                )),
                ("business", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="updates",
                    to="businesses.business",
                )),
                ("created_by", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="business_updates",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("place", models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="business_updates",
                    to="places.place",
                )),
            ],
            options={
                "ordering": ["-start_at"],
                "indexes": [
                    models.Index(fields=["business", "status", "expires_at"], name="businesses__busines_03b30f_idx"),
                    models.Index(fields=["place", "status", "expires_at"], name="businesses__place_i_a2584a_idx"),
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("expires_at__gt", models.F("start_at"))),
                        name="business_update_valid_range",
                    ),
                ],
            },
        ),
    ]
