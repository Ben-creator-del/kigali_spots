from django.db import transaction
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from .models import Review, ReviewReport


@transaction.atomic
def moderate_review(review_id, status, reviewer):
    if not getattr(reviewer, "is_staff", False) and not getattr(reviewer, "is_superuser", False):
        raise PermissionDenied("Only moderators can change review moderation status.")
    if status not in {Review.ModerationStatus.APPROVED, Review.ModerationStatus.REJECTED, Review.ModerationStatus.FLAGGED}:
        raise ValueError("Unsupported review moderation status.")
    review = Review.objects.select_for_update().get(pk=review_id)
    if review.user_id == reviewer.pk:
        raise PermissionDenied("Moderators cannot moderate their own review.")
    review.moderation_status = status
    review.reviewed_by = reviewer
    review.reviewed_at = timezone.now()
    review.save(update_fields=["moderation_status", "reviewed_by", "reviewed_at", "updated_at"])
    return review


@transaction.atomic
def moderate_review_report(report_id, status, reviewer):
    if not getattr(reviewer, "is_staff", False) and not getattr(reviewer, "is_superuser", False):
        raise PermissionDenied("Only moderators can process review reports.")
    if status not in {ReviewReport.Status.REVIEWED, ReviewReport.Status.DISMISSED}:
        raise ValueError("Unsupported review report status.")
    report = ReviewReport.objects.select_for_update().get(pk=report_id)
    report.status = status
    report.reviewed_by = reviewer
    report.reviewed_at = timezone.now()
    report.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])
    return report
