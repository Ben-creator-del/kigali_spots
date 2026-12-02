from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from core.models import BaseModel
from core.utils import unique_slugify


class Business(BaseModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        SUSPENDED = "SUSPENDED", "Suspended"

    name = models.CharField(max_length=255, db_index=True)
    slug = models.SlugField(unique=True, db_index=True)
    description = models.TextField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(max_length=255, blank=True)
    logo = models.ImageField(upload_to="businesses/logos/", blank=True, null=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="businesses",
        db_index=True,
    )

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["slug"]),
            models.Index(fields=["owner"]),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug and self.name:
            self.slug = unique_slugify(self, self.name)
        super().save(*args, **kwargs)

    def can_manage(self, user, capability="places"):
        if not getattr(user, "is_authenticated", False):
            return False
        if user.is_staff or self.owner_id == user.pk:
            return True
        membership = self.members.filter(
            user=user,
            status=BusinessMember.Status.ACTIVE,
        ).first()
        if membership is None:
            return False
        if capability in {"settings", "members", "billing", "ownership"}:
            return False
        if capability == "updates":
            return membership.role == BusinessMember.Role.MANAGER
        return membership.role in {BusinessMember.Role.MANAGER, BusinessMember.Role.EDITOR}


class BusinessMember(BaseModel):
    class Role(models.TextChoices):
        MANAGER = "MANAGER", "Manager"
        EDITOR = "EDITOR", "Editor"

    class Status(models.TextChoices):
        INVITED = "INVITED", "Invited"
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        REMOVED = "REMOVED", "Removed"

    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="business_memberships")
    role = models.CharField(max_length=12, choices=Role.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.INVITED, db_index=True)
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_business_invitations",
    )
    invited_at = models.DateTimeField(default=timezone.now)
    accepted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["business", "user"], name="unique_business_member"),
            models.CheckConstraint(
                condition=models.Q(role__in=["MANAGER", "EDITOR"]),
                name="business_member_valid_role",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["INVITED", "ACTIVE", "SUSPENDED", "REMOVED"]),
                name="business_member_valid_status",
            ),
        ]
        indexes = [models.Index(fields=["user", "status"])]

    def clean(self):
        super().clean()
        if self.business_id and self.user_id and self.business.owner_id == self.user_id:
            raise ValidationError({"user": "The business owner is authoritative in Business.owner and is not a member row."})
        if self.status == self.Status.ACTIVE and self.accepted_at is None:
            self.accepted_at = timezone.now()
        if self.status != self.Status.ACTIVE:
            self.accepted_at = None


class BusinessUpdate(BaseModel):
    class UpdateType(models.TextChoices):
        TEMPORARY_CLOSURE = "TEMPORARY_CLOSURE", "Temporary closure"
        WIFI_OUTAGE = "WIFI_OUTAGE", "WiFi outage"
        POWER_OUTAGE = "POWER_OUTAGE", "Power outage"
        SPECIAL_EVENT = "SPECIAL_EVENT", "Special event"
        HOURS_CHANGE = "HOURS_CHANGE", "Hours change"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ACTIVE = "ACTIVE", "Active"
        EXPIRED = "EXPIRED", "Expired"
        CANCELLED = "CANCELLED", "Cancelled"

    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="updates")
    place = models.ForeignKey("places.Place", on_delete=models.SET_NULL, null=True, blank=True, related_name="business_updates")
    update_type = models.CharField(max_length=30, choices=UpdateType.choices)
    message = models.TextField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="business_updates")
    start_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True)

    class Meta:
        ordering = ["-start_at"]
        indexes = [
            models.Index(fields=["business", "status", "expires_at"]),
            models.Index(fields=["place", "status", "expires_at"]),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("start_at")), name="business_update_valid_range"),
        ]


class BusinessPlan(BaseModel):
    class BillingInterval(models.TextChoices):
        MONTHLY = "MONTHLY", "Monthly"
        YEARLY = "YEARLY", "Yearly"
        ONE_TIME = "ONE_TIME", "One time"

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    currency = models.CharField(
        max_length=3,
        default="RWF",
        validators=[RegexValidator(r"^[A-Za-z]{3}$", "Use a three-letter currency code.")],
    )
    billing_interval = models.CharField(max_length=12, choices=BillingInterval.choices)
    features = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["price", "name"]
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gte=0), name="business_plan_nonnegative_price"),
            models.CheckConstraint(
                condition=models.Q(billing_interval__in=["MONTHLY", "YEARLY", "ONE_TIME"]),
                name="business_plan_valid_interval",
            ),
        ]

    def clean(self):
        super().clean()
        if self.currency and (len(self.currency) != 3 or not self.currency.isalpha()):
            raise ValidationError({"currency": "Use a three-letter currency code."})


class BusinessSubscription(BaseModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACTIVE = "ACTIVE", "Active"
        PAST_DUE = "PAST_DUE", "Past due"
        CANCELLED = "CANCELLED", "Cancelled"
        EXPIRED = "EXPIRED", "Expired"

    class PaymentStatus(models.TextChoices):
        UNVERIFIED = "UNVERIFIED", "Unverified"
        PENDING = "PENDING", "Pending"
        PAID = "PAID", "Paid"
        NOT_REQUIRED = "NOT_REQUIRED", "Not required"
        FAILED = "FAILED", "Failed"
        REFUNDED = "REFUNDED", "Refunded"

    business = models.ForeignKey(Business, on_delete=models.PROTECT, related_name="subscriptions")
    plan = models.ForeignKey(BusinessPlan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    payment_status = models.CharField(max_length=16, choices=PaymentStatus.choices, default=PaymentStatus.UNVERIFIED)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    renewal_at = models.DateTimeField(null=True, blank=True)
    provider_reference = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-starts_at"]
        indexes = [models.Index(fields=["business", "status", "ends_at"])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=["PENDING", "ACTIVE", "PAST_DUE", "CANCELLED", "EXPIRED"]),
                name="business_subscription_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(payment_status__in=["UNVERIFIED", "PENDING", "PAID", "NOT_REQUIRED", "FAILED", "REFUNDED"]),
                name="business_subscription_valid_payment",
            ),
            models.CheckConstraint(
                condition=models.Q(ends_at__isnull=True) | models.Q(ends_at__gt=models.F("starts_at")),
                name="business_subscription_valid_range",
            ),
            models.UniqueConstraint(
                fields=["business"],
                condition=models.Q(status="ACTIVE"),
                name="one_active_business_subscription",
            ),
        ]

    def is_entitled(self, at=None):
        now = at or timezone.now()
        return (
            self.status == self.Status.ACTIVE
            and self.payment_status in {self.PaymentStatus.PAID, self.PaymentStatus.NOT_REQUIRED}
            and self.starts_at <= now
            and (self.ends_at is None or self.ends_at > now)
        )

    def has_feature(self, feature, at=None):
        return self.is_entitled(at) and bool(self.plan.features.get(feature, False))

    def can_activate(self, at=None):
        now = at or timezone.now()
        return (
            self.status == self.Status.PENDING
            and self.plan.is_active
            and (self.starts_at <= now)
            and (self.ends_at is None or self.ends_at > now)
            and (
                self.payment_status in {
                    self.PaymentStatus.PAID,
                    self.PaymentStatus.NOT_REQUIRED,
                }
            )
        )

    def cancel(self, actor):
        if not getattr(actor, "is_staff", False) and not self.business.can_manage(actor, "billing"):
            raise PermissionDenied("You cannot cancel this subscription.")
        if self.status in {self.Status.CANCELLED, self.Status.EXPIRED}:
            raise ValidationError("This subscription is already terminal.")
        self.status = self.Status.CANCELLED
        self.save(update_fields=["status", "updated_at"])

    def expire_if_needed(self, at=None):
        now = at or timezone.now()
        if self.status == self.Status.ACTIVE and self.ends_at is not None and self.ends_at <= now:
            self.status = self.Status.EXPIRED
            self.save(update_fields=["status", "updated_at"])
        return self


class FeaturedPlacement(BaseModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACTIVE = "ACTIVE", "Active"
        PAUSED = "PAUSED", "Paused"
        CANCELLED = "CANCELLED", "Cancelled"
        EXPIRED = "EXPIRED", "Expired"

    class PlacementType(models.TextChoices):
        HOMEPAGE = "HOMEPAGE", "Homepage"
        SEARCH = "SEARCH", "Search"
        CATEGORY = "CATEGORY", "Category"

    business = models.ForeignKey(Business, on_delete=models.PROTECT, related_name="featured_placements")
    place = models.ForeignKey(
        "places.Place",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="featured_placements",
    )
    subscription = models.ForeignKey(
        BusinessSubscription,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="featured_placements",
    )
    placement_type = models.CharField(max_length=12, choices=PlacementType.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    payment_status = models.CharField(
        max_length=12,
        choices=BusinessSubscription.PaymentStatus.choices,
        default=BusinessSubscription.PaymentStatus.UNVERIFIED,
    )

    class Meta:
        indexes = [models.Index(fields=["status", "starts_at", "ends_at"])]
        constraints = [
            models.CheckConstraint(condition=models.Q(ends_at__gt=models.F("starts_at")), name="featured_placement_valid_range"),
            models.CheckConstraint(
                condition=models.Q(status__in=["PENDING", "ACTIVE", "PAUSED", "CANCELLED", "EXPIRED"]),
                name="featured_placement_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(payment_status__in=["UNVERIFIED", "PENDING", "PAID", "NOT_REQUIRED", "FAILED", "REFUNDED"]),
                name="featured_placement_valid_payment",
            ),
        ]

    def clean(self):
        super().clean()
        if self.place_id and self.business_id and self.place.business_id != self.business_id:
            raise ValidationError({"place": "A business can only feature its own place."})
        if self.subscription_id and self.business_id and self.subscription.business_id != self.business_id:
            raise ValidationError({"subscription": "The subscription must belong to this business."})
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": "The placement end date must be after its start date."})
        if self.status == self.Status.ACTIVE:
            overlaps = FeaturedPlacement.objects.filter(
                business_id=self.business_id,
                status=self.Status.ACTIVE,
                starts_at__lt=self.ends_at,
                ends_at__gt=self.starts_at,
                placement_type=self.placement_type,
            )
            if self.pk:
                overlaps = overlaps.exclude(pk=self.pk)
            if overlaps.exists():
                raise ValidationError({"starts_at": "This placement overlaps another active placement."})

    def is_live(self, at=None):
        from places.models import Place

        now = at or timezone.now()
        return (
            self.status == self.Status.ACTIVE
            and self.payment_status in {
                BusinessSubscription.PaymentStatus.PAID,
                BusinessSubscription.PaymentStatus.NOT_REQUIRED,
            }
            and self.starts_at <= now < self.ends_at
            and self.subscription is not None
            and self.subscription.is_entitled(now)
            and self.subscription.has_feature("featured_placement", now)
            and (
                self.place_id is None
                or Place.objects.public().filter(pk=self.place_id, business_id=self.business_id).exists()
            )
        )


class ContactEvent(BaseModel):
    class EventType(models.TextChoices):
        WHATSAPP = "WHATSAPP", "WhatsApp"
        PHONE = "PHONE", "Phone"
        DIRECTIONS = "DIRECTIONS", "Directions"
        WEBSITE = "WEBSITE", "Website"

    business = models.ForeignKey(Business, on_delete=models.PROTECT, related_name="contact_events")
    place = models.ForeignKey(
        "places.Place",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contact_events",
    )
    event_type = models.CharField(max_length=12, choices=EventType.choices, db_index=True)

    class Meta:
        indexes = [models.Index(fields=["business", "event_type", "created_at"])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(event_type__in=["WHATSAPP", "PHONE", "DIRECTIONS", "WEBSITE"]),
                name="contact_event_valid_type",
            ),
        ]

    def clean(self):
        super().clean()
        if self.place_id and self.business_id and self.place.business_id != self.business_id:
            raise ValidationError({"place": "The place must belong to the selected business."})
