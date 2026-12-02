from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from core.models import BaseModel


class Review(BaseModel):
    class ModerationStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        FLAGGED = "FLAGGED", "Flagged"

    place = models.ForeignKey("places.Place", on_delete=models.PROTECT, related_name="reviews")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=False,
        blank=False,
        related_name="place_reviews",
    )
    rating = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=120, blank=True)
    body = models.TextField(max_length=4000)
    visited_on = models.DateField(null=True, blank=True)
    moderation_status = models.CharField(
        max_length=12,
        choices=ModerationStatus.choices,
        default=ModerationStatus.PENDING,
        db_index=True,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="moderated_place_reviews",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(user__isnull=False),
                name="review_requires_authenticated_user",
            ),
            models.CheckConstraint(condition=models.Q(rating__gte=1, rating__lte=5), name="review_rating_1_to_5"),
            models.CheckConstraint(
                condition=models.Q(moderation_status__in=["PENDING", "APPROVED", "REJECTED", "FLAGGED"]),
                name="review_valid_moderation_status",
            ),
            models.UniqueConstraint(fields=["user", "place"], name="one_review_per_user_place"),
        ]
        indexes = [models.Index(fields=["place", "moderation_status", "created_at"])]

    def clean(self):
        super().clean()
        if self.visited_on and self.visited_on > timezone.localdate():
            raise ValidationError({"visited_on": "Visit date cannot be in the future."})

    @property
    def reviewer_name(self):
        return "Visitor"


class ReviewReport(BaseModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        REVIEWED = "REVIEWED", "Reviewed"
        DISMISSED = "DISMISSED", "Dismissed"

    review = models.ForeignKey(Review, on_delete=models.PROTECT, related_name="reports")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="review_reports")
    reason = models.CharField(
        max_length=24,
        choices=[
            ("ABUSIVE", "Abusive"),
            ("SPAM", "Spam"),
            ("IRRELEVANT", "Irrelevant"),
            ("OTHER", "Other"),
        ],
    )
    details = models.TextField(blank=True, max_length=2000)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_review_reports",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["review", "user"], name="unique_review_reporter"),
            models.CheckConstraint(
                condition=models.Q(status__in=["PENDING", "REVIEWED", "DISMISSED"]),
                name="review_report_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(reason__in=["ABUSIVE", "SPAM", "IRRELEVANT", "OTHER"]),
                name="review_report_valid_reason",
            ),
        ]
        indexes = [models.Index(fields=["status", "created_at"])]
