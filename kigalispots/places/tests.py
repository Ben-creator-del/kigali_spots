from datetime import timedelta
from unittest.mock import patch
from urllib.parse import urlencode

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from businesses.models import Business
from intents.models import Intent, PlaceIntent

from .admin import PlaceSignalAdmin, UserCorrectionAdmin
from .models import (
    Amenity,
    Category,
    OpeningHour,
    Place,
    PlaceAmenity,
    PlaceCategory,
    PlaceSignal,
    SignalType,
    UserCorrection,
    Zone,
)
from reviews.models import Review
from businesses.models import BusinessMember

User = get_user_model()


def create_public_place(owner_email="owner@example.com", name="Test Spot"):
    owner = User.objects.create_user(
        email=owner_email, password="Testpass123!", role="BUSINESS_OWNER"
    )
    business = Business.objects.create(
        owner=owner,
        name=f"{name} Business",
        status=Business.Status.APPROVED,
    )
    place = Place.objects.create(
        business=business,
        zone=Zone.objects.create(name=f"{name} Zone"),
        name=name,
        address="KG 1 Ave",
        latitude="-1.956300",
        longitude="30.112900",
        verified=True,
        listing_status=Place.ListingStatus.PUBLISHED,
        verification_status=Place.VerificationStatus.VERIFIED,
    )
    return owner, place


class PlaceSearchFilterTests(TestCase):
    def setUp(self):
        _, self.place = create_public_place("filter@example.com", "Filtered Spot")
        _, self.other_place = create_public_place(
            "other-filter@example.com", "Other Spot"
        )
        wifi = Amenity.objects.create(name="Filter WiFi")
        parking = Amenity.objects.create(name="Filter Parking")
        PlaceAmenity.objects.create(place=self.place, amenity=wifi)
        PlaceAmenity.objects.create(place=self.place, amenity=parking)
        PlaceAmenity.objects.create(place=self.other_place, amenity=wifi)
        work = Intent.objects.create(name="Filter Work")
        PlaceIntent.objects.create(place=self.place, intent=work)
        category = Category.objects.create(
            name="Filter Category",
            slug="filter-category",
        )
        PlaceCategory.objects.create(place=self.place, category=category)

    def test_selected_amenities_require_all_relationships_and_preserve_other_filters(self):
        query = urlencode(
            {
                "zone": self.place.zone.slug,
                "intent": "filter-work",
                "category": "filter-category",
                "amenity": ["filter-wifi", "filter-parking"],
            },
            doseq=True,
        )
        response = self.client.get(f"{reverse('place_search')}?{query}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["result_count"], 1)
        self.assertEqual(response.context["places"][0], self.place)
        self.assertEqual(
            response.context["selected_amenities"],
            ["filter-wifi", "filter-parking"],
        )
        self.assertEqual(response.context["selected_zone"], self.place.zone.slug)
        self.assertEqual(response.context["selected_intent"], "filter-work")
        self.assertEqual(response.context["selected_category"], "filter-category")

    def test_unknown_amenity_returns_no_results(self):
        response = self.client.get(
            reverse("place_search"),
            {"amenity": "no-such-amenity"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["result_count"], 0)


class OwnerPlaceFeatureTests(TestCase):
    def setUp(self):
        self.owner, self.place = create_public_place()
        self.other_owner, self.other_place = create_public_place(
            "other@example.com", "Other Spot"
        )

    def test_owner_can_manage_hours_but_another_owner_gets_404(self):
        self.client.force_login(self.owner)
        url = reverse("opening_hours_edit", kwargs={"slug": self.place.slug})
        self.assertEqual(self.client.get(url).status_code, 200)

        other_url = reverse("opening_hours_edit", kwargs={"slug": self.other_place.slug})
        self.assertEqual(self.client.get(other_url).status_code, 404)

    def test_owner_signal_is_pending_and_uses_type_expiry(self):
        signal_type = SignalType.objects.create(
            key="wifi-owner-test",
            name="Wi-Fi",
            label="Wi-Fi status",
            allowed_values=["available", "unavailable"],
            default_expiry_duration=timedelta(minutes=30),
        )
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("place_signal_create", kwargs={"slug": self.place.slug}),
            {"signal_type": signal_type.pk, "value": "available", "note": "Test"},
        )
        self.assertRedirects(response, reverse("dashboard"))
        signal = PlaceSignal.objects.get(place=self.place)
        self.assertEqual(signal.source_type, PlaceSignal.SourceType.OWNER)
        self.assertEqual(signal.source_user, self.owner)
        self.assertEqual(signal.moderation_status, PlaceSignal.ModerationStatus.PENDING)
        self.assertEqual(signal.expires_at - signal.observed_at, timedelta(minutes=30))

    def test_signal_current_query_filters_expired_and_moderation_and_returns_latest(self):
        signal_type = SignalType.objects.create(key="wifi-query-test", name="Wi-Fi", label="Wi-Fi")
        now = timezone.now()
        old = PlaceSignal.objects.create(
            place=self.place,
            signal_type=signal_type,
            value="slow",
            source_type=PlaceSignal.SourceType.ADMIN,
            observed_at=now - timedelta(minutes=10),
            expires_at=now + timedelta(hours=1),
            moderation_status=PlaceSignal.ModerationStatus.APPROVED,
        )
        current = PlaceSignal.objects.create(
            place=self.place,
            signal_type=signal_type,
            value="fast",
            source_type=PlaceSignal.SourceType.ADMIN,
            observed_at=now - timedelta(minutes=1),
            expires_at=now + timedelta(hours=1),
            moderation_status=PlaceSignal.ModerationStatus.APPROVED,
        )
        PlaceSignal.objects.create(
            place=self.place,
            signal_type=signal_type,
            value="pending",
            source_type=PlaceSignal.SourceType.OWNER,
            observed_at=now,
            expires_at=now + timedelta(hours=1),
            moderation_status=PlaceSignal.ModerationStatus.PENDING,
        )
        expired_type = SignalType.objects.create(key="power-query-test", name="Power", label="Power")
        PlaceSignal.objects.create(
            place=self.place,
            signal_type=expired_type,
            value="on",
            source_type=PlaceSignal.SourceType.ADMIN,
            observed_at=now - timedelta(hours=2),
            expires_at=now - timedelta(hours=1),
            moderation_status=PlaceSignal.ModerationStatus.APPROVED,
        )

        self.assertEqual(list(self.place.current_signals()), [current])
        self.assertNotIn(old, self.place.current_signals())

    def test_public_correction_is_pending_and_private_place_is_not_exposed(self):
        response = self.client.post(
            reverse("correction_create", kwargs={"slug": self.place.slug}),
            {
                "field_name": "address",
                "suggested_value": "KG 2 Ave",
                "explanation": "The entrance is on the next road.",
                "evidence_url": "",
            },
        )
        self.assertRedirects(response, reverse("place_detail", kwargs={"slug": self.place.slug}))
        correction = UserCorrection.objects.get(place=self.place)
        self.assertEqual(correction.status, UserCorrection.Status.PENDING)
        self.assertIsNone(correction.submitted_by)

        private_place = Place.objects.create(
            business=Business.objects.create(owner=self.owner, name="Private Business"),
            zone=Zone.objects.create(name="Private Zone"),
            name="Private Place",
            address="KG 2 Ave",
            latitude="-1.956300",
            longitude="30.112900",
        )
        response = self.client.get(
            reverse("correction_create", kwargs={"slug": private_place.slug})
        )
        self.assertEqual(response.status_code, 404)


class UserCorrectionFormTests(TestCase):
    def test_field_outside_allowlist_is_rejected(self):
        owner, place = create_public_place()
        response = self.client.post(
            reverse("correction_create", kwargs={"slug": place.slug}),
            {
                "field_name": "verified",
                "suggested_value": "true",
                "explanation": "",
                "evidence_url": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(UserCorrection.objects.exists())


class AdminModerationTests(TestCase):
    def test_feature_models_are_registered_for_staff(self):
        from businesses.models import BusinessUpdate

        for model in (
            Category,
            PlaceCategory,
            OpeningHour,
            SignalType,
            PlaceSignal,
            UserCorrection,
            BusinessUpdate,
        ):
            self.assertIn(model, admin.site._registry)

    def test_admin_actions_record_correction_review_and_moderate_signals(self):
        owner, place = create_public_place()
        reviewer = User.objects.create_user(
            email="reviewer@example.com",
            password="Testpass123!",
            is_staff=True,
            is_superuser=True,
        )
        correction = UserCorrection.objects.create(
            place=place,
            field_name="address",
            suggested_value="KG 2 Ave",
        )
        correction_admin = UserCorrectionAdmin(UserCorrection, admin.site)
        request = RequestFactory().post("/admin/")
        request.user = reviewer
        with patch.object(correction_admin, "message_user"):
            correction_admin.accept_corrections(
                request, UserCorrection.objects.filter(pk=correction.pk)
            )
        correction.refresh_from_db()
        self.assertEqual(correction.status, UserCorrection.Status.ACCEPTED)
        self.assertEqual(correction.reviewed_by, reviewer)
        self.assertIsNotNone(correction.reviewed_at)

        signal_type = SignalType.objects.create(
            key="admin-action-test", name="Test", label="Test"
        )
        signal = PlaceSignal.objects.create(
            place=place,
            signal_type=signal_type,
            value="open",
            source_type=PlaceSignal.SourceType.OWNER,
            observed_at=timezone.now(),
            expires_at=timezone.now() + timedelta(hours=1),
            moderation_status=PlaceSignal.ModerationStatus.PENDING,
        )
        signal_admin = PlaceSignalAdmin(PlaceSignal, admin.site)
        with patch.object(signal_admin, "message_user"):
            signal_admin.approve_signals(
                request, PlaceSignal.objects.filter(pk=signal.pk)
            )
        signal.refresh_from_db()
        self.assertEqual(signal.moderation_status, PlaceSignal.ModerationStatus.APPROVED)


class DatabasePriorityTests(TestCase):
    def setUp(self):
        self.owner, self.place = create_public_place("database-owner@example.com", "Database Spot")

    def test_pricing_price_filter_and_rating_filter(self):
        self.place.price_level = 2
        self.place.average_price = "12000"
        self.place.save(update_fields=["price_level", "average_price", "price_updated_at"])
        reviewer = User.objects.create_user(
            email="database-reviewer@example.com",
            password="Testpass123!",
        )
        Review.objects.create(
            place=self.place,
            user=reviewer,
            rating=5,
            body="Excellent place",
            moderation_status=Review.ModerationStatus.APPROVED,
        )

        response = self.client.get(
            reverse("place_search"),
            {"price_level": "2", "rating_min": "4.5"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["result_count"], 1)
        self.assertEqual(response.context["places"][0].rating_average, 5)

    def test_saved_place_and_review_are_user_private_or_moderated(self):
        customer = User.objects.create_user(
            email="database-customer@example.com",
            password="Testpass123!",
        )
        self.client.force_login(customer)

        save_response = self.client.post(
            reverse("saved_place_toggle", kwargs={"slug": self.place.slug})
        )
        self.assertRedirects(save_response, reverse("place_detail", kwargs={"slug": self.place.slug}))
        self.assertTrue(customer.saved_places.filter(place=self.place).exists())

        review_response = self.client.post(
            reverse("review_create", kwargs={"slug": self.place.slug}),
            {"rating": 4, "title": "Good", "body": "A useful place", "visited_on": ""},
        )
        self.assertRedirects(review_response, reverse("place_detail", kwargs={"slug": self.place.slug}))
        review = Review.objects.get(place=self.place, user=customer)
        self.assertEqual(review.moderation_status, Review.ModerationStatus.PENDING)

    def test_business_member_permission_is_role_based(self):
        editor = User.objects.create_user(
            email="database-editor@example.com",
            password="Testpass123!",
        )
        member = BusinessMember.objects.create(
            business=self.place.business,
            user=editor,
            role=BusinessMember.Role.EDITOR,
            status=BusinessMember.Status.ACTIVE,
            accepted_at=timezone.now(),
        )
        self.assertTrue(self.place.business.can_manage(editor, "places"))
        self.assertFalse(self.place.business.can_manage(editor, "updates"))
        self.assertFalse(self.place.business.can_manage(editor, "settings"))
        member.role = BusinessMember.Role.MANAGER
        member.save(update_fields=["role"])
        self.assertTrue(self.place.business.can_manage(editor, "updates"))

    def test_review_edit_delete_and_duplicate_enforcement(self):
        visitor = User.objects.create_user(
            email="review-owner@example.com",
            password="Testpass123!",
        )
        other = User.objects.create_user(
            email="review-other@example.com",
            password="Testpass123!",
        )
        review = Review.objects.create(
            place=self.place,
            user=visitor,
            rating=4,
            title="Initial",
            body="Initial text",
        )
        duplicate = Review(place=self.place, user=visitor, rating=5, body="Duplicate")
        with self.assertRaises(IntegrityError), transaction.atomic():
            duplicate.save()

        self.client.force_login(other)
        edit_url = reverse("review_edit", kwargs={"pk": review.pk})
        self.assertEqual(self.client.get(edit_url).status_code, 404)
        delete_response = self.client.post(
            reverse("review_delete", kwargs={"pk": review.pk})
        )
        self.assertEqual(delete_response.status_code, 404)
        self.assertTrue(Review.objects.filter(pk=review.pk).exists())

        self.client.force_login(visitor)
        edit_response = self.client.post(
            edit_url,
            {"rating": 5, "title": "Edited", "body": "Edited text", "visited_on": ""},
        )
        self.assertRedirects(
            edit_response,
            reverse("place_detail", kwargs={"slug": self.place.slug}),
        )
        review.refresh_from_db()
        self.assertEqual(review.rating, 5)
        self.assertEqual(review.moderation_status, Review.ModerationStatus.PENDING)
