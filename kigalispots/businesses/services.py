from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Business, BusinessSubscription, FeaturedPlacement


@transaction.atomic
def activate_subscription(subscription_id, actor):
    if not getattr(actor, "is_staff", False):
        raise PermissionDenied("Only staff can activate a business subscription.")
    subscription = BusinessSubscription.objects.select_for_update().select_related(
        "business", "plan"
    ).get(pk=subscription_id)
    if not subscription.plan.is_active:
        raise ValidationError("This business plan is inactive.")
    now = timezone.now()
    if subscription.ends_at is not None and subscription.ends_at <= now:
        raise ValidationError("An expired subscription cannot be activated.")
    if subscription.status != subscription.Status.PENDING:
        raise ValidationError("Only pending subscriptions may be activated.")
    if subscription.starts_at > now:
        raise ValidationError("A subscription cannot be activated before its start date.")
    if subscription.plan.price == 0:
        subscription.payment_status = BusinessSubscription.PaymentStatus.NOT_REQUIRED
    elif subscription.payment_status != BusinessSubscription.PaymentStatus.PAID:
        raise ValidationError("Payment must be verified before activation.")
    if BusinessSubscription.objects.select_for_update().filter(
        business=subscription.business,
        status=BusinessSubscription.Status.ACTIVE,
    ).exclude(pk=subscription.pk).exists():
        raise ValidationError("The business already has an active subscription.")
    subscription.status = BusinessSubscription.Status.ACTIVE
    if subscription.starts_at > now:
        subscription.starts_at = now
    subscription.full_clean()
    subscription.save(
        update_fields=("status", "payment_status", "starts_at", "updated_at")
    )
    return subscription


@transaction.atomic
def cancel_subscription(subscription_id, actor):
    subscription = BusinessSubscription.objects.select_for_update().select_related(
        "business"
    ).get(pk=subscription_id)
    subscription.cancel(actor)
    return subscription


@transaction.atomic
def transfer_business_owner(business_id, new_owner, actor):
    if not getattr(actor, "is_staff", False) and not getattr(actor, "is_superuser", False):
        business = Business.objects.select_for_update().get(pk=business_id)
        if business.owner_id != actor.pk:
            raise PermissionDenied("Only the current owner or an administrator can transfer ownership.")
    else:
        business = Business.objects.select_for_update().get(pk=business_id)
    if not getattr(new_owner, "is_active", False):
        raise ValidationError("The new owner account must be active.")
    if getattr(new_owner, "role", None) != "BUSINESS_OWNER":
        raise ValidationError("The new owner must have a business owner account.")
    old_owner_id = business.owner_id
    business.owner = new_owner
    business.save(update_fields=["owner", "updated_at"])
    if business.members.filter(user_id=old_owner_id).exists():
        business.members.filter(user_id=old_owner_id).update(
            status="REMOVED",
            accepted_at=None,
        )
    return business


@transaction.atomic
def activate_featured_placement(placement_id, actor):
    if not getattr(actor, "is_staff", False):
        raise PermissionDenied("Only staff can activate featured placements.")
    placement = FeaturedPlacement.objects.select_for_update().select_related(
        "business", "place", "subscription", "subscription__plan"
    ).get(pk=placement_id)
    now = timezone.now()
    if placement.subscription is None or not placement.subscription.has_feature(
        "featured_placement", now
    ):
        raise ValidationError("An entitled subscription with featured placement is required.")
    if placement.place_id and (
        placement.place.business_id != placement.business_id
        or not placement.place.verified
        or placement.place.listing_status != "PUBLISHED"
        or placement.place.business.status != Business.Status.APPROVED
    ):
        raise ValidationError("Only a published, verified place belonging to the business may be featured.")
    if placement.payment_status not in {
        BusinessSubscription.PaymentStatus.PAID,
        BusinessSubscription.PaymentStatus.NOT_REQUIRED,
    }:
        raise ValidationError("Featured placement payment is not verified.")
    placement.status = FeaturedPlacement.Status.ACTIVE
    placement.full_clean()
    placement.save(update_fields=("status", "updated_at"))
    return placement
