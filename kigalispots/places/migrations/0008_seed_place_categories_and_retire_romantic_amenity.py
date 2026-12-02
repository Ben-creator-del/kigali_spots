from django.db import migrations


CATEGORY_SEEDS = (
    ("Cafe", "cafe", "Coffee shops, cafes and casual places to eat."),
    ("Restaurant", "restaurant", "Restaurants and full-service dining."),
    ("Hotel", "hotel", "Hotels and accommodation."),
    ("Coworking space", "coworking-space", "Shared workspaces and work hubs."),
)


def align_existing_taxonomy(apps, schema_editor):
    alias = schema_editor.connection.alias
    Amenity = apps.get_model("places", "Amenity")
    Category = apps.get_model("places", "Category")
    Place = apps.get_model("places", "Place")
    PlaceCategory = apps.get_model("places", "PlaceCategory")
    Intent = apps.get_model("intents", "Intent")
    PlaceIntent = apps.get_model("intents", "PlaceIntent")

    Amenity.objects.using(alias).filter(slug="romantic").update(is_active=False)
    date_intent = Intent.objects.using(alias).filter(slug="date").first()
    romantic = Amenity.objects.using(alias).filter(slug="romantic").first()
    if date_intent and romantic:
        for place_id in Place.objects.using(alias).filter(
            place_amenities__amenity_id=romantic.pk
        ).values_list("pk", flat=True).iterator():
            PlaceIntent.objects.using(alias).get_or_create(
                place_id=place_id,
                intent_id=date_intent.pk,
            )

    categories = {
        slug: Category.objects.using(alias).get_or_create(
            name=name,
            defaults={"slug": slug, "description": description, "is_active": True},
        )[0]
        for name, slug, description in CATEGORY_SEEDS
    }
    for place in Place.objects.using(alias).only("pk", "name").iterator():
        name = place.name.casefold()
        if "cafe" in name or "coffee" in name:
            category = categories["cafe"]
        elif "restaurant" in name or name == "pili pili":
            category = categories["restaurant"]
        elif "hotel" in name or "retreat" in name:
            category = categories["hotel"]
        elif "impact hub" in name:
            category = categories["coworking-space"]
        else:
            continue
        primary_exists = PlaceCategory.objects.using(alias).filter(
            place_id=place.pk,
            is_primary=True,
        ).exists()
        PlaceCategory.objects.using(alias).get_or_create(
            place_id=place.pk,
            category_id=category.pk,
            defaults={"is_primary": not primary_exists},
        )


class Migration(migrations.Migration):

    dependencies = [
        ("intents", "0002_intent_description_intent_is_active_and_more"),
        ("places", "0007_postgis_location_index"),
    ]

    operations = [
        migrations.RunPython(
            align_existing_taxonomy,
            migrations.RunPython.noop,
        ),
    ]
