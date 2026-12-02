from django.db import migrations


def approve_existing_public_businesses(apps, schema_editor):
    Business = apps.get_model("businesses", "Business")
    Business.objects.using(schema_editor.connection.alias).filter(
        status="PENDING",
        places__verified=True,
        places__listing_status="PUBLISHED",
        places__verification_status="VERIFIED",
    ).update(status="APPROVED")


class Migration(migrations.Migration):

    dependencies = [
        ("businesses", "0003_businessplan_businesssubscription_contactevent_and_more"),
        ("places", "0006_savedplace_signalreport_and_more"),
    ]

    operations = [
        migrations.RunPython(
            approve_existing_public_businesses,
            migrations.RunPython.noop,
        ),
    ]
