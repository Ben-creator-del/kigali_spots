from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from businesses.models import Business
from core.utils import unique_slugify
from intents.models import Intent, PlaceIntent
from places.models import (
    Amenity,
    Category,
    Place,
    PlaceAmenity,
    PlaceCategory,
    Zone,
)

User = get_user_model()


def make_place(name="Test Cafe", verified=True, owner=None, zone=None, intents=("Eat",), amenities=()):
    owner = owner or User.objects.create_user(
        email=f"owner{User.objects.count()}@example.com", password="Testpass123!", role="BUSINESS_OWNER"
    )
    zone = zone or Zone.objects.get_or_create(name="Remera")[0]
    business = Business.objects.create(
        owner=owner,
        name=f"{name} Business",
        status=Business.Status.APPROVED if verified else Business.Status.PENDING,
    )
    place = Place.objects.create(
        business=business, zone=zone, name=name, address="KG 1 Ave",
        latitude="-1.956300", longitude="30.112900", verified=verified,
        listing_status=Place.ListingStatus.PUBLISHED if verified else Place.ListingStatus.PENDING_REVIEW,
        verification_status=Place.VerificationStatus.VERIFIED if verified else Place.VerificationStatus.UNVERIFIED,
    )
    for intent_name in intents:
        PlaceIntent.objects.create(place=place, intent=Intent.objects.get_or_create(name=intent_name)[0])
    for amenity_name in amenities:
        amenity = Amenity.objects.filter(name__iexact=amenity_name).first()
        if amenity is None:
            amenity = Amenity.objects.create(name=amenity_name)
        PlaceAmenity.objects.create(place=place, amenity=amenity)
    return place


class PublicPagesTests(TestCase):
    def test_home_categories_search_render(self):
        make_place("Shokola")
        for name in ("home", "categories", "place_search"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200, name)
            self.assertContains(response, 'id="main-content"')

    def test_home_shows_only_verified(self):
        make_place("Visible Spot", verified=True)
        make_place("Hidden Spot", verified=False)
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Visible Spot")
        self.assertNotContains(response, "Hidden Spot")

    def test_intent_page_uses_site_layout_and_lists_places(self):
        make_place("Pasta Place", intents=("Eat",))
        make_place("Laptop Lounge", intents=("Work",))
        response = self.client.get(reverse("intent_detail", kwargs={"slug": "eat"}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "KIGALI")  # navbar present: no longer a standalone page
        self.assertContains(response, "Pasta Place")
        self.assertNotContains(response, "Laptop Lounge")

    def test_unknown_intent_is_404(self):
        self.assertEqual(self.client.get("/intent/nope/").status_code, 404)

    def test_custom_404_page(self):
        response = self.client.get("/definitely-not-a-page/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "couldn't find that page", status_code=404)


class VisibilityTests(TestCase):
    def test_unverified_place_hidden_from_public_but_visible_to_owner(self):
        place = make_place("Secret Spot", verified=False)
        url = reverse("place_detail", kwargs={"slug": place.slug})

        self.assertEqual(self.client.get(url).status_code, 404)

        self.client.force_login(place.business.owner)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pending review")

    def test_other_owner_cannot_preview_pending_place(self):
        place = make_place("Secret Spot", verified=False)
        other = User.objects.create_user(email="other@example.com", password="Testpass123!", role="BUSINESS_OWNER")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("place_detail", kwargs={"slug": place.slug})).status_code, 404)

    def test_search_excludes_unverified(self):
        make_place("Public Cafe", verified=True)
        make_place("Private Cafe", verified=False)
        response = self.client.get(reverse("place_search"), {"q": "cafe"})
        self.assertContains(response, "Public Cafe")
        self.assertNotContains(response, "Private Cafe")


class SearchTests(TestCase):
    def setUp(self):
        self.kiyovu = Zone.objects.create(name="Kiyovu")
        make_place("Quiet Coffee", intents=("Work",), amenities=("Wifi", "Quiet"))
        make_place("Date Dinner", intents=("Date", "Eat"), amenities=("Romantic",), zone=self.kiyovu)

    def names(self, **params):
        response = self.client.get(reverse("place_search"), params)
        return {p.name for p in response.context["places"]}

    def test_text_search(self):
        self.assertEqual(self.names(q="quiet"), {"Quiet Coffee"})

    def test_multi_word_search_matches_across_fields(self):
        self.assertEqual(self.names(q="quiet wifi"), {"Quiet Coffee"})
        self.assertEqual(self.names(q="quiet romantic"), set())

    def test_search_matches_intent_name(self):
        self.assertEqual(self.names(q="date"), {"Date Dinner"})

    def test_filters(self):
        self.assertEqual(self.names(zone="kiyovu"), {"Date Dinner"})
        self.assertEqual(self.names(intent="work"), {"Quiet Coffee"})
        self.assertEqual(self.names(amenity="romantic"), {"Date Dinner"})
        self.assertEqual(self.names(amenity=["wifi", "romantic"]), set())

    def test_category_filter_and_category_text_search(self):
        category = Category.objects.create(name="Coffee Shops", slug="coffee")
        coffee = Place.objects.get(name="Quiet Coffee")
        PlaceCategory.objects.create(place=coffee, category=category, is_primary=True)
        self.assertEqual(self.names(category="coffee"), {"Quiet Coffee"})
        self.assertEqual(self.names(q="coffee"), {"Quiet Coffee"})

    def test_invalid_sort_falls_back(self):
        self.assertEqual(self.client.get(reverse("place_search"), {"sort": "bogus"}).status_code, 200)


class PaginationTests(TestCase):
    def test_out_of_range_and_garbage_pages_do_not_404(self):
        for i in range(14):
            make_place(f"Spot {i}")
        url = reverse("place_search")
        self.assertEqual(self.client.get(url, {"page": 99}).context["page_obj"].number, 2)
        self.assertEqual(self.client.get(url, {"page": "abc"}).context["page_obj"].number, 1)
        self.assertEqual(self.client.get(url, {"page": 0}).context["page_obj"].number, 1)
        self.assertEqual(len(self.client.get(url, {"page": 2}).context["page_obj"].object_list), 2)
        intent_url = reverse("intent_detail", kwargs={"slug": "eat"})
        self.assertEqual(self.client.get(intent_url, {"page": 99}).status_code, 200)


class HtmxTests(TestCase):
    def setUp(self):
        make_place("Htmx Cafe")
        self.url = reverse("place_search")

    def test_htmx_request_gets_fragment_only(self):
        response = self.client.get(self.url, HTTP_HX_REQUEST="true")
        self.assertContains(response, "Htmx Cafe")
        self.assertNotContains(response, "<html")
        self.assertNotContains(response, "<form")  # the search form must never be swapped away
        self.assertIn("HX-Request", response.headers["Vary"])

    def test_normal_request_gets_full_page(self):
        response = self.client.get(self.url)
        self.assertContains(response, "<html")
        self.assertContains(response, 'id="discover-form"')

    def test_history_restore_and_boosted_get_full_page(self):
        for header in ("HTTP_HX_HISTORY_RESTORE_REQUEST", "HTTP_HX_BOOSTED"):
            response = self.client.get(self.url, HTTP_HX_REQUEST="true", **{header: "true"})
            self.assertContains(response, "<html")

    def test_intent_htmx_fragment(self):
        response = self.client.get(reverse("intent_detail", kwargs={"slug": "eat"}), HTTP_HX_REQUEST="true")
        self.assertNotContains(response, "<html")
        self.assertContains(response, "Htmx Cafe")


class SlugTests(TestCase):
    def test_long_names_fit_slug_field(self):
        zone = Zone.objects.create(name="Remera")
        owner = User.objects.create_user(email="o@example.com", password="Testpass123!", role="BUSINESS_OWNER")
        business = Business.objects.create(owner=owner, name="B" * 120)
        self.assertLessEqual(len(business.slug), 50)
        place = Place.objects.create(
            business=business, zone=zone, name="Very long place name " * 6, address="x",
            latitude="-1.95", longitude="30.06",
        )
        self.assertLessEqual(len(place.slug), 50)

    def test_duplicates_get_numbered_and_create_is_reserved(self):
        first = make_place("Same Name")
        second = make_place("Same Name")
        self.assertNotEqual(first.slug, second.slug)
        self.assertEqual(make_place("Create").slug, "create-2")

    def test_unique_slugify_unicode_only_name(self):
        zone = Zone(name="日本")
        self.assertEqual(unique_slugify(zone, zone.name), "item")


class SeedCommandTests(TestCase):
    def test_seed_is_idempotent_and_repairs_old_rows(self):
        from django.core.management import call_command
        from core.management.commands.seed_reference_data import PLACES

        call_command("seed_reference_data", verbosity=0)
        counts = (Place.objects.count(), PlaceIntent.objects.count(), Business.objects.count())
        self.assertEqual(counts[0], len(PLACES))
        self.assertGreater(counts[1], 0)

        # Simulate a row from the old seed: positive latitude, wrong zone.
        shokola = Place.objects.get(name="Shokola Cafe")
        Place.objects.filter(pk=shokola.pk).update(latitude="1.953611", zone=Zone.objects.get(name="Kiyovu"))

        call_command("seed_reference_data", verbosity=0)
        self.assertEqual((Place.objects.count(), PlaceIntent.objects.count(), Business.objects.count()), counts)
        shokola.refresh_from_db()
        self.assertLess(shokola.latitude, 0)
        self.assertEqual(shokola.zone.name, "Remera")
