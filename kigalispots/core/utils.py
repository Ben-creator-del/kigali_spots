"""Small shared helpers used across KigaliSpots apps."""

from django.core.exceptions import ValidationError
from django.utils.text import slugify

# Slugs that would collide with fixed URL segments (e.g. /places/create/).
RESERVED_SLUGS = frozenset({"create", "new", "edit", "search"})

# Intents are always shown in this order (matches the product design).
INTENT_ORDER = ["eat", "work", "date", "stay", "meet"]

INTENT_BLURBS = {
    "eat": "Restaurants, cafés, street food and more",
    "work": "Cafés, co-working spaces and quiet places",
    "date": "Romantic spots, cozy restaurants and special places",
    "stay": "Hotels, apartments and guest houses",
    "meet": "Meeting rooms, event spaces and hangout spots",
}


def unique_slugify(instance, value, slug_field_name="slug", reserved=RESERVED_SLUGS):
    """Return a unique slug for ``instance`` that fits the field's max_length.

    * Truncates to the real ``max_length`` of the slug field (SlugField
      defaults to 50, which a long place name can exceed).
    * Appends ``-2``, ``-3`` ... when the slug is already taken.
    * Never returns a reserved slug such as ``create``.
    """
    model = instance.__class__
    max_length = model._meta.get_field(slug_field_name).max_length or 50
    base = slugify(value)[:max_length].strip("-") or "item"

    slug = base
    counter = 2
    while slug in reserved or (
        model.objects.filter(**{slug_field_name: slug}).exclude(pk=instance.pk).exists()
    ):
        suffix = f"-{counter}"
        slug = f"{base[: max_length - len(suffix)]}{suffix}"
        counter += 1
    return slug


def validate_image_size(file, max_mb=5):
    """Reject uploads larger than ``max_mb`` megabytes."""
    if file and getattr(file, "size", 0) > max_mb * 1024 * 1024:
        raise ValidationError(f"Image is too large. Maximum size is {max_mb} MB.")
    return file


def ordered_intents(with_counts=False):
    """Return intents in design order, each with a ``blurb`` attribute.

    With ``with_counts=True`` every intent also gets ``place_total``: the
    number of *verified* places tagged with it.
    """
    from django.db.models import Count, Q

    from intents.models import Intent

    queryset = Intent.objects.filter(is_active=True)
    if with_counts:
        queryset = queryset.annotate(
            place_total=Count(
                "intent_places",
                filter=Q(
                    intent_places__place__verified=True,
                    intent_places__place__listing_status="PUBLISHED",
                    intent_places__place__verification_status="VERIFIED",
                    intent_places__place__zone__is_active=True,
                ) & ~Q(
                    intent_places__place__business__status__in=["SUSPENDED", "REJECTED"],
                ),
            )
        )

    def sort_key(intent):
        try:
            return (INTENT_ORDER.index(intent.slug), intent.name)
        except ValueError:
            return (len(INTENT_ORDER), intent.name)

    intents = sorted(queryset, key=sort_key)
    for intent in intents:
        intent.blurb = INTENT_BLURBS.get(intent.slug, f"Places in Kigali for {intent.name.lower()}")
    return intents
