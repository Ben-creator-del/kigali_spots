from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from places.models import OpeningHour, Place, Zone

from django.utils import timezone
from datetime import timedelta

from .models import (
    Business,
    BusinessPlan,
    BusinessSubscription,
    BusinessUpdate,
    FeaturedPlacement,
)
from .services import activate_featured_placement, activate_subscription, transfer_business_owner

User = get_user_model()


class OwnerDashboardFeatureTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@example.com", password="Testpass123!", role="BUSINESS_OWNER"
        )
        self.other_owner = User.objects.create_user(
            email="other@example.com", password="Testpass123!", role="BUSINESS_OWNER"
        )
        self.business = Business.objects.create(owner=self.owner, name="Owner Business")
        self.other_business = Business.objects.create(owner=self.other_owner, name="Other Business")
        self.place = Place.objects.create(
            business=self.business,
            zone=Zone.objects.create(name="Remera"),
            name="Owner Cafe",
            address="KG 1 Ave",
            latitude="-1.956300",
            longitude="30.112900",
        )
        self.other_place = Place.objects.create(
            business=self.other_business,
            zone=Zone.objects.create(name="Kiyovu"),
            name="Other Cafe",
            address="KG 2 Ave",
            latitude="-1.956300",
            longitude="30.112900",
        )

    def test_owner_can_save_opening_hours_and_other_owner_cannot_manage_place(self):
        hour = OpeningHour.objects.create(
            place=self.place,
            weekday=OpeningHour.MONDAY,
            opens_at="09:00",
            closes_at="17:00",
        )
        self.client.force_login(self.owner)
        url = reverse("opening_hours_edit", kwargs={"slug": self.place.slug})
        response = self.client.post(
            url,
            {
                "hours-TOTAL_FORMS": "8",
                "hours-INITIAL_FORMS": "1",
                "hours-MIN_NUM_FORMS": "0",
                "hours-MAX_NUM_FORMS": "49",
                "hours-0-id": str(hour.pk),
                "hours-0-weekday": "0",
                "hours-0-opens_at": "10:00",
                "hours-0-closes_at": "18:00",
                "hours-0-sort_order": "0",
            },
        )
        self.assertRedirects(response, url)
        hour.refresh_from_db()
        self.assertEqual(hour.opens_at.strftime("%H:%M"), "10:00")

        self.client.force_login(self.other_owner)
        self.assertEqual(
            self.client.get(
                reverse("opening_hours_edit", kwargs={"slug": self.place.slug})
            ).status_code,
            404,
        )

    def test_owner_can_publish_business_update_and_other_owner_cannot_edit_it(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("business_update_create"),
            {
                "business": self.business.pk,
                "place": self.place.pk,
                "update_type": BusinessUpdate.UpdateType.SPECIAL_EVENT,
                "message": "Live music tonight",
                "start_at": "2030-05-01T18:00",
                "expires_at": "2030-05-01T23:00",
            },
        )
        self.assertRedirects(response, reverse("dashboard"))
        update = BusinessUpdate.objects.get()
        self.assertEqual(update.created_by, self.owner)
        self.assertEqual(update.status, BusinessUpdate.Status.ACTIVE)

        self.client.force_login(self.other_owner)
        self.assertEqual(
            self.client.get(
                reverse("business_update_edit", kwargs={"pk": update.pk})
            ).status_code,
            404,
        )

    def test_business_update_cannot_attach_another_businesses_place(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("business_update_create"),
            {
                "business": self.business.pk,
                "place": self.other_place.pk,
                "update_type": BusinessUpdate.UpdateType.OTHER,
                "message": "Invalid cross-business reference",
                "start_at": "2030-05-01T18:00",
                "expires_at": "2030-05-01T23:00",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(BusinessUpdate.objects.exists())


class MerchantIntegrityTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="merchant@example.com",
            password="Testpass123!",
            role="BUSINESS_OWNER",
        )
        self.staff = User.objects.create_user(
            email="merchant-staff@example.com",
            password="Testpass123!",
            role="ADMIN",
            is_staff=True,
            is_superuser=True,
        )
        self.business = Business.objects.create(
            owner=self.owner,
            name="Merchant Business",
            status=Business.Status.APPROVED,
        )
        self.plan = BusinessPlan.objects.create(
            name="Featured",
            slug="featured",
            price="10000",
            currency="RWF",
            billing_interval=BusinessPlan.BillingInterval.MONTHLY,
            features={"featured_placement": True},
        )
        self.subscription = BusinessSubscription.objects.create(
            business=self.business,
            plan=self.plan,
            status=BusinessSubscription.Status.PENDING,
            payment_status=BusinessSubscription.PaymentStatus.PAID,
            starts_at=timezone.now() - timedelta(minutes=1),
            ends_at=timezone.now() + timedelta(days=30),
        )

    def test_owner_transfer_is_explicit_and_role_restricted(self):
        new_owner = User.objects.create_user(
            email="new-owner@example.com",
            password="Testpass123!",
            role="BUSINESS_OWNER",
        )
        customer = User.objects.create_user(
            email="not-owner@example.com",
            password="Testpass123!",
            role="CUSTOMER",
        )
        transferred = transfer_business_owner(
            self.business.pk,
            new_owner,
            self.owner,
        )
        self.assertEqual(transferred.owner, new_owner)
        with self.assertRaises(ValidationError):
            transfer_business_owner(
                self.business.pk,
                customer,
                new_owner,
            )

    def test_pending_subscription_does_not_entitle_feature(self):
        self.assertFalse(self.subscription.is_entitled())

    def test_activation_requires_payment_and_sets_feature_entitlement(self):
        activated = activate_subscription(self.subscription.pk, self.staff)
        self.assertEqual(activated.status, BusinessSubscription.Status.ACTIVE)
        self.assertTrue(activated.is_entitled())

    def test_expired_subscription_does_not_retain_feature_entitlement(self):
        self.subscription.status = BusinessSubscription.Status.ACTIVE
        self.subscription.starts_at = timezone.now() - timedelta(days=30)
        self.subscription.ends_at = timezone.now() - timedelta(minutes=1)
        self.subscription.save(update_fields=["status", "starts_at", "ends_at", "updated_at"])
        self.subscription.expire_if_needed()
        self.subscription.refresh_from_db()
        self.assertEqual(self.subscription.status, BusinessSubscription.Status.EXPIRED)
        self.assertFalse(self.subscription.is_entitled())

    def test_feature_requires_approved_place_subscription_and_payment(self):
        from places.models import Place, Zone

        place = Place.objects.create(
            business=self.business,
            zone=Zone.objects.create(name="Merchant Zone"),
            name="Merchant Place",
            address="KG 1 Ave",
            verified=True,
            listing_status=Place.ListingStatus.PUBLISHED,
            verification_status=Place.VerificationStatus.VERIFIED,
        )
        placement = FeaturedPlacement.objects.create(
            business=self.business,
            place=place,
            subscription=self.subscription,
            placement_type=FeaturedPlacement.PlacementType.SEARCH,
            status=FeaturedPlacement.Status.PENDING,
            starts_at=timezone.now() - timedelta(minutes=1),
            ends_at=timezone.now() + timedelta(days=7),
            payment_status=BusinessSubscription.PaymentStatus.PAID,
        )
        with self.assertRaises(PermissionDenied):
            activate_featured_placement(placement.pk, self.owner)
