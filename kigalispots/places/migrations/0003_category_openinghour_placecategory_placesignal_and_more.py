import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from datetime import timedelta
import uuid


def preserve_and_normalize(apps, schema_editor):
    Place = apps.get_model("places", "Place")
    PlacePhoto = apps.get_model("places", "PlacePhoto")
    Amenity = apps.get_model("places", "Amenity")
    PlaceAmenity = apps.get_model("places", "PlaceAmenity")
    SignalType = apps.get_model("places", "SignalType")

    for place in Place.objects.all().iterator():
        if place.verified:
            place.listing_status = "PUBLISHED"
            place.verification_status = "VERIFIED"
        else:
            place.listing_status = "PENDING_REVIEW"
            place.verification_status = "UNVERIFIED"
        place.save(update_fields=["listing_status", "verification_status"])

    PlacePhoto.objects.filter(place__isnull=True).delete()

    canonical = Amenity.objects.filter(slug="wifi").first()
    if canonical is None:
        canonical = Amenity.objects.filter(name__iexact="wifi").order_by("created_at").first()
    if canonical is None:
        canonical = Amenity.objects.create(name="WiFi", slug="wifi", is_active=True)
    canonical.name = "WiFi"
    canonical.slug = "wifi"
    canonical.save(update_fields=["name", "slug"])

    duplicates = Amenity.objects.filter(name__iexact="wifi").exclude(pk=canonical.pk)
    for duplicate in duplicates.iterator():
        for join in PlaceAmenity.objects.filter(amenity=duplicate).iterator():
            if not PlaceAmenity.objects.filter(place_id=join.place_id, amenity_id=canonical.pk).exists():
                join.amenity_id = canonical.pk
                join.save(update_fields=["amenity"])
            else:
                join.delete()
        duplicate.delete()

    signal_types = [
        ("wifi", "WiFi status", "WiFi", "Current WiFi status", ["Stable", "Slow", "Down", "Unknown"], timedelta(hours=2)),
        ("power", "Power status", "Power", "Current power availability", ["Available", "Outage", "Backup power", "Unknown"], timedelta(hours=2)),
        ("crowd", "Crowd level", "Crowd", "Current crowd condition", ["Quiet", "Moderate", "Busy", "Unknown"], timedelta(hours=1)),
    ]
    for key, name, label, description, allowed, expiry in signal_types:
        SignalType.objects.update_or_create(
            key=key,
            defaults={
                "name": name,
                "label": label,
                "description": description,
                "allowed_values": allowed,
                "default_expiry_duration": expiry,
                "is_active": True,
            },
        )


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("businesses", "0001_initial"),
        ("places", "0002_placephoto_place_placeamenity"),
    ]

    operations = [
        migrations.CreateModel(
            name="Category",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("name", models.CharField(max_length=100, unique=True)),
                ("slug", models.SlugField(max_length=100, unique=True)),
                ("description", models.TextField(blank=True)),
                ("icon", models.CharField(blank=True, max_length=100)),
                ("sort_order", models.PositiveIntegerField(default=0)),
                ("is_active", models.BooleanField(default=True)),
                ("parent", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="children", to="places.category")),
            ],
            options={
                "ordering": ["sort_order", "name"],
                "indexes": [
                    models.Index(fields=["is_active", "sort_order"], name="places_cate_is_acti_2481b2_idx"),
                    models.Index(fields=["parent", "is_active"], name="places_cate_parent__f757b8_idx"),
                ],
            },
        ),
        migrations.AddField(model_name="zone", name="is_active", field=models.BooleanField(db_index=True, default=True)),
        migrations.AddField(model_name="amenity", name="group", field=models.CharField(blank=True, max_length=100)),
        migrations.AddField(model_name="amenity", name="is_active", field=models.BooleanField(default=True)),
        migrations.AddField(model_name="placeamenity", name="details", field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name="place", name="listing_status", field=models.CharField(
            choices=[("DRAFT", "Draft"), ("PENDING_REVIEW", "Pending review"), ("PUBLISHED", "Published"), ("REJECTED", "Rejected"), ("SUSPENDED", "Suspended"), ("ARCHIVED", "Archived")],
            db_index=True, default="PENDING_REVIEW", max_length=20,
        )),
        migrations.AddField(model_name="place", name="verification_status", field=models.CharField(
            choices=[("UNVERIFIED", "Unverified"), ("PENDING_VERIFICATION", "Pending verification"), ("VERIFIED", "Verified"), ("REJECTED", "Rejected")],
            db_index=True, default="UNVERIFIED", max_length=30,
        )),
        migrations.AddField(model_name="place", name="verification_notes", field=models.TextField(blank=True)),
        migrations.AddField(model_name="place", name="verified_at", field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name="place", name="verified_by", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="verified_places", to=settings.AUTH_USER_MODEL)),
        migrations.AddField(model_name="placephoto", name="alt_text", field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name="placephoto", name="sort_order", field=models.PositiveSmallIntegerField(default=0)),
        migrations.AddField(model_name="placephoto", name="uploaded_by", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="uploaded_place_photos", to=settings.AUTH_USER_MODEL)),
        migrations.AddField(model_name="placephoto", name="moderation_status", field=models.CharField(
            choices=[("PENDING", "Pending"), ("APPROVED", "Approved"), ("REJECTED", "Rejected")],
            db_index=True, default="APPROVED", max_length=20,
        )),
        migrations.AddField(model_name="placephoto", name="reviewed_by", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="reviewed_place_photos", to=settings.AUTH_USER_MODEL)),
        migrations.AddField(model_name="placephoto", name="reviewed_at", field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name="placephoto", name="rejection_reason", field=models.TextField(blank=True)),
        migrations.CreateModel(
            name="PlaceCategory",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("is_primary", models.BooleanField(default=False)),
                ("category", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="category_places", to="places.category")),
                ("place", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="place_categories", to="places.place")),
            ],
            options={
                "ordering": ["place", "-is_primary", "category"],
                "constraints": [models.UniqueConstraint(fields=("place", "category"), name="unique_place_category")],
            },
        ),
        migrations.CreateModel(
            name="OpeningHour",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("weekday", models.PositiveSmallIntegerField(choices=[(0, "Monday"), (1, "Tuesday"), (2, "Wednesday"), (3, "Thursday"), (4, "Friday"), (5, "Saturday"), (6, "Sunday")])),
                ("opens_at", models.TimeField(blank=True, null=True)),
                ("closes_at", models.TimeField(blank=True, null=True)),
                ("is_closed", models.BooleanField(default=False)),
                ("sort_order", models.PositiveSmallIntegerField(default=0)),
                ("place", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="opening_hours", to="places.place")),
            ],
            options={
                "ordering": ["weekday", "sort_order"],
                "constraints": [
                    models.UniqueConstraint(fields=("place", "weekday", "sort_order"), name="unique_place_weekday_interval"),
                    models.CheckConstraint(condition=models.Q(("weekday__gte", 0), ("weekday__lte", 6)), name="opening_hour_valid_weekday"),
                    models.CheckConstraint(
                        condition=(models.Q(("is_closed", True), ("opens_at__isnull", True), ("closes_at__isnull", True)) | models.Q(("is_closed", False), ("opens_at__isnull", False), ("closes_at__isnull", False))),
                        name="opening_hour_consistent_times",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="SignalType",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("key", models.SlugField(max_length=50, unique=True)),
                ("name", models.CharField(max_length=100)),
                ("label", models.CharField(max_length=100)),
                ("description", models.TextField(blank=True)),
                ("allowed_values", models.JSONField(default=list)),
                ("default_expiry_duration", models.DurationField(default=timedelta(hours=2))),
                ("is_active", models.BooleanField(default=True)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="PlaceSignal",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("value", models.CharField(max_length=50)),
                ("note", models.TextField(blank=True)),
                ("source_type", models.CharField(choices=[("OWNER", "Owner"), ("VISITOR", "Visitor"), ("ADMIN", "Admin"), ("SYSTEM", "System")], max_length=20)),
                ("observed_at", models.DateTimeField()),
                ("expires_at", models.DateTimeField()),
                ("confidence", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("moderation_status", models.CharField(choices=[("PENDING", "Pending"), ("APPROVED", "Approved"), ("REJECTED", "Rejected")], db_index=True, default="APPROVED", max_length=20)),
                ("place", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="signals", to="places.place")),
                ("signal_type", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="place_signals", to="places.signaltype")),
                ("source_user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="submitted_place_signals", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ["-observed_at"],
                "indexes": [
                    models.Index(fields=["place", "signal_type", "expires_at"], name="places_plac_place_i_c64e63_idx"),
                    models.Index(fields=["moderation_status", "expires_at"], name="places_plac_moderat_858aff_idx"),
                    models.Index(fields=["observed_at"], name="places_plac_observe_104f93_idx"),
                ],
                "constraints": [
                    models.CheckConstraint(condition=models.Q(("expires_at__gt", models.F("observed_at"))), name="place_signal_valid_range"),
                    models.CheckConstraint(
                        condition=(models.Q(("confidence__isnull", True)) | models.Q(("confidence__gte", 0), ("confidence__lte", 100))),
                        name="place_signal_valid_confidence",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="UserCorrection",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("field_name", models.CharField(max_length=100)),
                ("suggested_value", models.TextField()),
                ("explanation", models.TextField(blank=True)),
                ("evidence_url", models.URLField(blank=True, max_length=500)),
                ("evidence_upload", models.ImageField(blank=True, upload_to="corrections/evidence/")),
                ("status", models.CharField(choices=[("PENDING", "Pending"), ("ACCEPTED", "Accepted"), ("REJECTED", "Rejected"), ("RESOLVED", "Resolved")], db_index=True, default="PENDING", max_length=20)),
                ("reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("place", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="corrections", to="places.place")),
                ("reviewed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="reviewed_place_corrections", to=settings.AUTH_USER_MODEL)),
                ("submitted_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="place_corrections", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ["-created_at"],
                "indexes": [
                    models.Index(fields=["place", "status"], name="places_user_place_i_043f40_idx"),
                    models.Index(fields=["status", "created_at"], name="places_user_status_6857cb_idx"),
                    models.Index(fields=["submitted_by", "status"], name="places_user_submitt_0c8af6_idx"),
                ],
            },
        ),
        migrations.RunPython(preserve_and_normalize, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="placephoto",
            name="place",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="photos", to="places.place"),
        ),
        migrations.RemoveIndex(model_name="place", name="places_plac_slug_1928e6_idx"),
        migrations.RemoveIndex(model_name="place", name="places_plac_busines_c249dc_idx"),
        migrations.RemoveIndex(model_name="place", name="places_plac_zone_id_447a62_idx"),
        migrations.RemoveIndex(model_name="place", name="places_plac_verifie_68ead1_idx"),
        migrations.AddIndex(
            model_name="place",
            index=models.Index(fields=["listing_status", "verification_status"], name="places_plac_listing_2236f8_idx"),
        ),
        migrations.AddIndex(
            model_name="place",
            index=models.Index(fields=["latitude", "longitude"], name="places_plac_latitud_09f61a_idx"),
        ),
        migrations.AddConstraint(
            model_name="place",
            constraint=models.CheckConstraint(condition=models.Q(("latitude__gte", -90), ("latitude__lte", 90)), name="place_valid_latitude"),
        ),
        migrations.AddConstraint(
            model_name="place",
            constraint=models.CheckConstraint(condition=models.Q(("longitude__gte", -180), ("longitude__lte", 180)), name="place_valid_longitude"),
        ),
    ]
