from django.db import migrations


def create_geography_index(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        with schema_editor.connection.cursor() as cursor:
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS places_place_location_geog_gix "
                "ON places_place USING GIST ((location::geography))"
            )


def drop_geography_index(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        with schema_editor.connection.cursor() as cursor:
            cursor.execute("DROP INDEX IF EXISTS places_place_location_geog_gix")


class Migration(migrations.Migration):

    dependencies = [
        ("businesses", "0004_approve_businesses_with_live_places"),
        ("places", "0006_savedplace_signalreport_and_more"),
    ]

    operations = [
        migrations.RunPython(create_geography_index, drop_geography_index),
    ]
