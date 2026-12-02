from decimal import Decimal
from datetime import date, timedelta
import math

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import connection, models
from django.db.models import Avg, Count, OuterRef, Q, Subquery
from django.db.models.expressions import RawSQL
from django.db.models.functions import Lower
from django.utils import timezone

from core.models import BaseModel
from core.utils import RESERVED_SLUGS, unique_slugify
from .fields import WGS84Point, WGS84PointField


class Zone(BaseModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True, db_index=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug and self.name:
            self.slug = unique_slugify(self, self.name)
        super().save(*args, **kwargs)


class Amenity(BaseModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True, db_index=True)
    icon = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    group = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(Lower('name'), name='unique_amenity_name_casefold'),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug and self.name:
            self.slug = unique_slugify(self, self.name)
        super().save(*args, **kwargs)


class PlacePhoto(BaseModel):
    image = models.ImageField(upload_to='places/photos/')
    caption = models.CharField(max_length=255, blank=True)
    alt_text = models.CharField(max_length=255, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    place = models.ForeignKey('places.Place', on_delete=models.CASCADE, related_name='photos')
    uploaded_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='uploaded_place_photos')
    moderation_status = models.CharField(max_length=20, choices=[
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
    ], default='APPROVED', db_index=True)
    reviewed_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_place_photos')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)

    def __str__(self):
        return self.caption or f"Photo {self.pk}"


class PlaceQuerySet(models.QuerySet):
    def public(self):
        """Only published places belonging to approved businesses."""
        return self.filter(
            listing_status=Place.ListingStatus.PUBLISHED,
            verification_status=Place.VerificationStatus.VERIFIED,
            verified=True,
            zone__is_active=True,
            business__status="APPROVED",
        )

    def with_card_data(self):
        """Everything a place card needs, fetched without N+1 queries."""
        return self.select_related('business', 'zone').annotate(
            rating_average=Avg(
                "reviews__rating",
                filter=Q(reviews__moderation_status="APPROVED"),
            ),
            review_count=Count(
                "reviews",
                filter=Q(reviews__moderation_status="APPROVED"),
                distinct=True,
            ),
        ).prefetch_related(
            'place_intents__intent',
            'place_amenities__amenity',
            'place_categories__category',
        )

    def nearby(self, latitude, longitude, radius_meters):
        latitude = float(latitude)
        longitude = float(longitude)
        radius_meters = float(radius_meters)
        if not all(map(math.isfinite, (latitude, longitude, radius_meters))):
            raise ValueError("Coordinates and radius must be finite numbers.")
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError("Latitude and longitude must be valid WGS84 coordinates.")
        if radius_meters <= 0:
            raise ValueError("Radius must be greater than zero.")

        if connection.vendor == "postgresql":
            return self.exclude(location__isnull=True).extra(
                where=[
                    "ST_DWithin(location::geography, "
                    "ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography, %s)"
                ],
                params=[longitude, latitude, radius_meters],
                select={"distance_meters": (
                    "ST_Distance(location::geography, "
                    "ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography)"
                )},
                select_params=[longitude, latitude],
            ).order_by("distance_meters")

        latitude_delta = radius_meters / 110574.0
        longitude_scale = 111256.0 * max(0.01, abs(math.cos(math.radians(latitude))))
        longitude_delta = radius_meters / longitude_scale
        latitude_term = "((latitude - %s) * 110574.0)"
        longitude_term = f"((longitude - %s) * {longitude_scale})"
        distance_sql = f"({latitude_term} * {latitude_term} + {longitude_term} * {longitude_term})"
        distance_params = [latitude, latitude, longitude, longitude]
        return self.exclude(latitude__isnull=True).exclude(longitude__isnull=True).filter(
            latitude__gte=latitude - latitude_delta,
            latitude__lte=latitude + latitude_delta,
            longitude__gte=longitude - longitude_delta,
            longitude__lte=longitude + longitude_delta,
        ).annotate(
            distance_squared=RawSQL(distance_sql, distance_params, output_field=models.FloatField()),
        ).filter(
            distance_squared__lte=radius_meters * radius_meters,
        ).order_by("distance_squared")


class Place(BaseModel):
    class ListingStatus(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING_REVIEW = "PENDING_REVIEW", "Pending review"
        PUBLISHED = "PUBLISHED", "Published"
        REJECTED = "REJECTED", "Rejected"
        SUSPENDED = "SUSPENDED", "Suspended"
        ARCHIVED = "ARCHIVED", "Archived"

    class VerificationStatus(models.TextChoices):
        UNVERIFIED = "UNVERIFIED", "Unverified"
        PENDING_VERIFICATION = "PENDING_VERIFICATION", "Pending verification"
        VERIFIED = "VERIFIED", "Verified"
        REJECTED = "REJECTED", "Rejected"

    business = models.ForeignKey(
        'businesses.Business',
        on_delete=models.PROTECT,
        related_name='places',
        db_index=True,
    )
    zone = models.ForeignKey(
        'places.Zone',
        on_delete=models.PROTECT,
        related_name='places',
        db_index=True,
    )

    name = models.CharField(max_length=255, db_index=True)
    slug = models.SlugField(unique=True, db_index=True)
    description = models.TextField(blank=True)
    address = models.CharField(max_length=255)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    location = WGS84PointField(null=True, blank=True, editable=False)
    price_level = models.PositiveSmallIntegerField(
        choices=[(1, "$"), (2, "$$"), (3, "$$$"), (4, "$$$$")],
        null=True,
        blank=True,
    )
    price_currency = models.CharField(
        max_length=3,
        default="RWF",
        validators=[RegexValidator(r"^[A-Za-z]{3}$", "Use a three-letter currency code.")],
    )
    average_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    price_basis = models.CharField(
        max_length=20,
        choices=[
            ("PER_PERSON", "Per person"),
            ("PER_NIGHT", "Per night"),
            ("PER_ITEM", "Per item"),
            ("PER_SERVICE", "Per service"),
        ],
        default="PER_PERSON",
    )
    price_description = models.CharField(max_length=255, blank=True)
    price_updated_at = models.DateTimeField(null=True, blank=True)
    price_updated_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_place_pricing",
    )
    cover_image = models.ImageField(upload_to='places/covers/', blank=True, null=True)
    verified = models.BooleanField(default=False, db_index=True)
    listing_status = models.CharField(max_length=20, choices=ListingStatus.choices, default=ListingStatus.PENDING_REVIEW, db_index=True)
    verification_status = models.CharField(max_length=30, choices=VerificationStatus.choices, default=VerificationStatus.UNVERIFIED, db_index=True)
    verified_by = models.ForeignKey('accounts.User', on_delete=models.PROTECT, null=True, blank=True, related_name='verified_places')
    verified_at = models.DateTimeField(null=True, blank=True)
    verification_notes = models.TextField(blank=True)

    objects = PlaceQuerySet.as_manager()

    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['listing_status', 'verification_status']),
            models.Index(fields=['latitude', 'longitude']),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(latitude__isnull=True) | models.Q(latitude__gte=-90, latitude__lte=90), name='place_valid_latitude'),
            models.CheckConstraint(condition=models.Q(longitude__isnull=True) | models.Q(longitude__gte=-180, longitude__lte=180), name='place_valid_longitude'),
            models.CheckConstraint(
                condition=(models.Q(latitude__isnull=True, longitude__isnull=True) | models.Q(latitude__isnull=False, longitude__isnull=False)),
                name="place_coordinate_pair",
            ),
            models.CheckConstraint(
                condition=models.Q(average_price__isnull=True) | models.Q(average_price__gte=0),
                name="place_nonnegative_price",
            ),
            models.CheckConstraint(
                condition=models.Q(price_level__isnull=True) | models.Q(price_level__gte=1, price_level__lte=4),
                name="place_valid_price_level",
            ),
            models.CheckConstraint(
                condition=models.Q(verified=False, verification_status__in=["UNVERIFIED", "PENDING_VERIFICATION", "REJECTED"]) | models.Q(verified=True, verification_status="VERIFIED"),
                name="place_verified_status_consistent",
            ),
            models.CheckConstraint(
                condition=models.Q(verified=False) | models.Q(listing_status="PUBLISHED"),
                name="verified_place_is_published",
            ),
        ]

    def __str__(self):
        return self.name

    def current_signals(self):
        return PlaceSignal.objects.current().filter(place=self).select_related('signal_type')

    @property
    def directions_url(self):
        """Google Maps directions link (built with Python so decimals never get localised)."""
        if self.latitude is None or self.longitude is None:
            from urllib.parse import quote

            return f"https://www.google.com/maps/search/?api=1&query={quote(self.address)}"
        return f"https://www.google.com/maps/dir/?api=1&destination={self.latitude},{self.longitude}"

    @property
    def price_level_display(self):
        return "$" * self.price_level if self.price_level else None

    def is_open_now(self, at=None):
        now = timezone.localtime(at or timezone.now())
        today = now.date()
        yesterday = today - timedelta(days=1)
        current_time = now.time()
        active = self.opening_hours.filter(
            Q(valid_from__isnull=True) | Q(valid_from__lte=today),
            Q(valid_until__isnull=True) | Q(valid_until__gte=today),
        )
        today_rows = active.filter(weekday=today.weekday())
        if today_rows.filter(is_closed=True).exists():
            return False
        if today_rows.filter(
            is_closed=False,
            opens_at__lte=current_time,
            closes_at__gt=current_time,
        ).exists():
            return True
        if today_rows.filter(
            is_closed=False,
            opens_at__gt=models.F("closes_at"),
            opens_at__lte=current_time,
        ).exists():
            return True
        return self.opening_hours.filter(
            weekday=yesterday.weekday(),
            is_closed=False,
            opens_at__gt=models.F("closes_at"),
            closes_at__lt=current_time,
        ).filter(
            Q(valid_from__isnull=True) | Q(valid_from__lte=yesterday),
            Q(valid_until__isnull=True) | Q(valid_until__gte=yesterday),
        ).exists()

    def clean(self):
        super().clean()
        errors = {}

        if self.slug and self.slug in RESERVED_SLUGS:
            errors['slug'] = f"'{self.slug}' is reserved. Please choose a different slug."

        if self.latitude is not None and self.longitude is not None:
            lat = Decimal(self.latitude)
            lon = Decimal(self.longitude)
            if lat < Decimal('-90') or lat > Decimal('90'):
                errors['latitude'] = 'Latitude must be between -90 and 90.'
            if lon < Decimal('-180') or lon > Decimal('180'):
                errors['longitude'] = 'Longitude must be between -180 and 180.'
        if self.price_currency and (
            len(self.price_currency) != 3 or not self.price_currency.isalpha()
        ):
            errors["price_currency"] = "Use a three-letter currency code such as RWF."
        if self.location is not None and self.latitude is not None and self.longitude is not None:
            if abs(self.location.x - float(self.longitude)) > 0.00001 or abs(self.location.y - float(self.latitude)) > 0.00001:
                errors["location"] = "The map point must match the latitude and longitude."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if not self.slug and self.name:
            self.slug = unique_slugify(self, self.name)

        if self.pk and not self._state.adding:
            previous = Place.objects.filter(pk=self.pk).values(
                "price_level", "price_currency", "average_price", "price_basis", "price_description"
            ).first()
            current = {
                "price_level": self.price_level,
                "price_currency": self.price_currency,
                "average_price": self.average_price,
                "price_basis": self.price_basis,
                "price_description": self.price_description,
            }
            if previous and any(previous[key] != value for key, value in current.items()):
                self.price_updated_at = timezone.now()
        elif self.price_level is not None or self.average_price is not None:
            self.price_updated_at = self.price_updated_at or timezone.now()

        if self.latitude is not None and self.longitude is not None:
            self.location = WGS84Point(float(self.longitude), float(self.latitude))
        else:
            self.location = None
        self.full_clean()
        super().save(*args, **kwargs)


class PlaceAmenity(BaseModel):
    place = models.ForeignKey('places.Place', on_delete=models.CASCADE, related_name='place_amenities')
    amenity = models.ForeignKey(Amenity, on_delete=models.CASCADE, related_name='amenity_places')
    details = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['place']
        constraints = [
            models.UniqueConstraint(fields=['place', 'amenity'], name='unique_place_amenity')
        ]

    def __str__(self):
        return f"{self.place} - {self.amenity}"


class Category(BaseModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=100, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    parent = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='children',
    )

    class Meta:
        ordering = ['sort_order', 'name']
        indexes = [
            models.Index(fields=['is_active', 'sort_order']),
            models.Index(fields=['parent', 'is_active']),
        ]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="unique_category_name_casefold"),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug and self.name:
            self.slug = unique_slugify(self, self.name)
        super().save(*args, **kwargs)


class PlaceCategory(BaseModel):
    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name='place_categories')
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='category_places')
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ['place', '-is_primary', 'category']
        constraints = [
            models.UniqueConstraint(fields=['place', 'category'], name='unique_place_category'),
            models.UniqueConstraint(
                fields=['place'],
                condition=models.Q(is_primary=True),
                name='unique_primary_place_category',
            ),
        ]

    def clean(self):
        super().clean()
        if self.is_primary:
            existing = PlaceCategory.objects.filter(place=self.place, is_primary=True)
            if self.pk:
                existing = existing.exclude(pk=self.pk)
            if existing.exists():
                raise ValidationError('A place can only have one primary category.')

    def __str__(self):
        return f"{self.place} - {self.category}"


class OpeningHour(BaseModel):
    MONDAY = 0
    WEEKDAYS = (
        (MONDAY, 'Monday'),
        (1, 'Tuesday'),
        (2, 'Wednesday'),
        (3, 'Thursday'),
        (4, 'Friday'),
        (5, 'Saturday'),
        (6, 'Sunday'),
    )

    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name='opening_hours')
    weekday = models.PositiveSmallIntegerField(choices=WEEKDAYS)
    opens_at = models.TimeField(null=True, blank=True)
    closes_at = models.TimeField(null=True, blank=True)
    is_closed = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=0)
    valid_from = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['weekday', 'sort_order']
        constraints = [
            models.UniqueConstraint(fields=['place', 'weekday', 'sort_order'], name='unique_place_weekday_interval'),
            models.CheckConstraint(condition=models.Q(weekday__gte=0, weekday__lte=6), name='opening_hour_valid_weekday'),
            models.CheckConstraint(
                condition=models.Q(is_closed=True) | ~models.Q(opens_at=models.F('closes_at')),
                name='opening_hour_distinct_times',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_closed=True, opens_at__isnull=True, closes_at__isnull=True)
                    | models.Q(is_closed=False, opens_at__isnull=False, closes_at__isnull=False)
                ),
                name='opening_hour_consistent_times',
            ),
            models.CheckConstraint(
                condition=models.Q(valid_until__isnull=True) | models.Q(valid_from__isnull=True) | models.Q(valid_until__gte=models.F("valid_from")),
                name="opening_hour_validity_range",
            ),
        ]

    def clean(self):
        super().clean()
        if not self.is_closed:
            if self.opens_at is None or self.closes_at is None:
                raise ValidationError('Open intervals require opening and closing times.')
            if self.opens_at == self.closes_at:
                raise ValidationError('Opening and closing times must be different.')
        if self.valid_from and self.valid_until and self.valid_until < self.valid_from:
            raise ValidationError({"valid_until": "The end date must not be before the start date."})


class SignalType(BaseModel):
    key = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=100)
    label = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    allowed_values = models.JSONField(default=list)
    default_expiry_duration = models.DurationField(default=timedelta(hours=2))
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.label


class PlaceSignalQuerySet(models.QuerySet):
    def current(self):
        now = timezone.now()
        latest_current = PlaceSignal.objects.filter(
            place_id=OuterRef('place_id'),
            signal_type_id=OuterRef('signal_type_id'),
            moderation_status='APPROVED',
            expires_at__gt=now,
            observed_at__lte=now,
        ).order_by('-observed_at', '-pk')
        return self.filter(
            moderation_status='APPROVED',
            expires_at__gt=now,
            observed_at__lte=now,
            pk=Subquery(latest_current.values('pk')[:1]),
        )


class PlaceSignal(BaseModel):
    class SourceType(models.TextChoices):
        OWNER = "OWNER", "Owner"
        VISITOR = "VISITOR", "Visitor"
        ADMIN = "ADMIN", "Admin"
        SYSTEM = "SYSTEM", "System"

    class ModerationStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name='signals')
    signal_type = models.ForeignKey(SignalType, on_delete=models.PROTECT, related_name='place_signals')
    value = models.CharField(max_length=50)
    note = models.TextField(blank=True)
    source_type = models.CharField(max_length=20, choices=SourceType.choices)
    source_user = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='submitted_place_signals',
    )
    observed_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    confidence = models.PositiveSmallIntegerField(null=True, blank=True)
    moderation_status = models.CharField(
        max_length=20,
        choices=ModerationStatus.choices,
        default=ModerationStatus.APPROVED,
        db_index=True,
    )

    class Meta:
        ordering = ['-observed_at']
        indexes = [
            models.Index(fields=['place', 'signal_type', 'expires_at']),
            models.Index(fields=['moderation_status', 'expires_at']),
            models.Index(fields=['observed_at']),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(expires_at__gt=models.F('observed_at')), name='place_signal_valid_range'),
            models.CheckConstraint(
                condition=models.Q(confidence__isnull=True) | models.Q(confidence__gte=0, confidence__lte=100),
                name='place_signal_valid_confidence',
            ),
        ]
    objects = PlaceSignalQuerySet.as_manager()

    def clean(self):
        super().clean()
        allowed = self.signal_type.allowed_values if self.signal_type_id else []
        if allowed and self.value not in allowed:
            raise ValidationError({'value': 'This value is not allowed for the signal type.'})
        if self.source_type in {self.SourceType.OWNER, self.SourceType.VISITOR} and not self.source_user_id:
            raise ValidationError({"source_user": "Owner and visitor signals must identify their submitter."})


class SignalReport(BaseModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        REVIEWED = "REVIEWED", "Reviewed"
        DISMISSED = "DISMISSED", "Dismissed"

    signal = models.ForeignKey(PlaceSignal, on_delete=models.PROTECT, related_name="reports")
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="signal_reports")
    reason = models.CharField(
        max_length=24,
        choices=[
            ("INCORRECT", "Incorrect"),
            ("OUTDATED", "Outdated"),
            ("ABUSIVE", "Abusive"),
            ("OTHER", "Other"),
        ],
    )
    details = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    reviewed_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_signal_reports",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["signal", "user"], name="unique_signal_reporter"),
            models.CheckConstraint(
                condition=models.Q(status__in=["PENDING", "REVIEWED", "DISMISSED"]),
                name="signal_report_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(reason__in=["INCORRECT", "OUTDATED", "ABUSIVE", "OTHER"]),
                name="signal_report_valid_reason",
            ),
        ]
        indexes = [models.Index(fields=["status", "created_at"])]


class SavedPlace(BaseModel):
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="saved_places")
    place = models.ForeignKey(Place, on_delete=models.PROTECT, related_name="saved_by")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "place"], name="unique_saved_place_per_user"),
        ]
        indexes = [models.Index(fields=["user", "-created_at"])]


class UserCorrection(BaseModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
        RESOLVED = "RESOLVED", "Resolved"

    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name='corrections')
    submitted_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='place_corrections',
    )
    field_name = models.CharField(max_length=100)
    suggested_value = models.TextField()
    explanation = models.TextField(blank=True)
    evidence_url = models.URLField(max_length=500, blank=True)
    evidence_upload = models.ImageField(upload_to='corrections/evidence/', blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    reviewed_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_place_corrections',
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['place', 'status']),
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['submitted_by', 'status']),
        ]
