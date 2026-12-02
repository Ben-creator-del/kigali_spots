from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import IntegrityError, connection, transaction
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.utils import timezone
from django.views.generic import DetailView, FormView, ListView
import re
from urllib.parse import urlsplit

from core.mixins import ClampedPaginationMixin, HtmxPartialMixin
from core.utils import ordered_intents
from intents.models import Intent, PlaceIntent

from businesses.models import BusinessUpdate, ContactEvent
from reviews.models import Review
from .forms import UserCorrectionForm
from .models import Amenity, Category, Place, PlaceAmenity, PlaceCategory, PlacePhoto, PlaceSignal, SavedPlace, SignalReport, Zone

SORT_OPTIONS = {
    # key: (label, ordering)
    "recommended": ("Recommended", ("-updated_at", "name")),  # freshness first
    "newest": ("Newest", ("-created_at", "name")),
    "name": ("Name A–Z", ("name",)),
    "highest-rated": ("Highest rated", ("-rating_average", "-review_count", "name")),
    "most-reviewed": ("Most reviewed", ("-review_count", "-rating_average", "name")),
    "price-low": ("Price: low to high", ("price_level", "name")),
    "price-high": ("Price: high to low", ("-price_level", "name")),
    "nearest": ("Nearest", ("distance_meters", "name")),
}
DEFAULT_SORT = "recommended"
MAX_SEARCH_TERMS = 6


def querystring_without_page(request):
    params = request.GET.copy()
    params.pop("page", None)
    return params.urlencode()


class PlaceSearchView(HtmxPartialMixin, ClampedPaginationMixin, ListView):
    """Discover page. Searches name, description, address, business, zone,
    intent, category and amenity, and filters by zone / intent / category / amenities.

    Normal requests render the full page. In-page HTMX requests render only
    the results fragment (``places/_list.html``).
    """

    model = Place
    template_name = 'places/search.html'
    partial_template_name = 'places/_list.html'
    context_object_name = 'places'
    paginate_by = 12

    def get_sort(self):
        sort = self.request.GET.get('sort', DEFAULT_SORT)
        return sort if sort in SORT_OPTIONS else DEFAULT_SORT

    def get_queryset(self):
        params = self.request.GET
        qs = Place.objects.public().with_card_data()

        # Every word must match at least one field, so "quiet cafe wifi" works.
        for term in params.get('q', '').split()[:MAX_SEARCH_TERMS]:
            qs = qs.filter(
                Q(name__icontains=term)
                | Q(description__icontains=term)
                | Q(address__icontains=term)
                | Q(business__name__icontains=term)
                | Q(zone__name__icontains=term)
                | Q(id__in=PlaceCategory.objects.filter(
                    category__is_active=True, category__name__icontains=term
                ).values('place_id'))
                | Q(id__in=PlaceIntent.objects.filter(
                    intent__is_active=True, intent__name__icontains=term
                ).values('place_id'))
                | Q(id__in=PlaceAmenity.objects.filter(
                    amenity__is_active=True, amenity__name__icontains=term
                ).values('place_id'))
            )

        zone = params.get('zone', '').strip()
        if zone:
            qs = qs.filter(zone__slug=zone, zone__is_active=True)

        intent = params.get('intent', '').strip()
        if intent:
            qs = qs.filter(
                id__in=PlaceIntent.objects.filter(
                    intent__slug=intent, intent__is_active=True
                ).values('place_id')
            )

        category = params.get('category', '').strip()
        if category:
            qs = qs.filter(
                id__in=PlaceCategory.objects.filter(
                    category__slug=category, category__is_active=True
                ).values('place_id')
            )

        # Several amenities = the place must have ALL of them.
        for amenity in params.getlist('amenity'):
            if amenity.strip():
                qs = qs.filter(
                    id__in=PlaceAmenity.objects.filter(
                        amenity__slug=amenity.strip(), amenity__is_active=True
                    ).values('place_id')
                )

        price_level = params.get("price_level", "").strip()
        if price_level in {"1", "2", "3", "4"}:
            qs = qs.filter(price_level__lte=price_level)

        rating_minimum = params.get("rating_min", "").strip()
        if rating_minimum in {"4.0", "4.5", "4.8"}:
            qs = qs.filter(rating_average__gte=rating_minimum)

        sort_key = self.get_sort()
        nearest = False
        if sort_key == "nearest":
            latitude = params.get("near_lat", "").strip()
            longitude = params.get("near_lng", "").strip()
            radius = params.get("radius_m", "5000").strip()
            if latitude and longitude:
                try:
                    qs = qs.nearby(latitude, longitude, radius)
                    nearest = True
                except (TypeError, ValueError):
                    qs = qs.none()
                    sort_key = DEFAULT_SORT
            else:
                sort_key = DEFAULT_SORT

        if nearest:
            distance_field = "distance_meters" if connection.vendor == "postgresql" else "distance_squared"
            return qs.order_by(distance_field, "name")
        return qs.order_by(*SORT_OPTIONS[sort_key][1])

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        params = self.request.GET
        selected_zone = params.get('zone', '').strip()
        selected_intent = params.get('intent', '').strip()
        selected_category = params.get('category', '').strip()
        selected_price_level = params.get("price_level", "").strip()
        selected_rating_min = params.get("rating_min", "").strip()
        selected_amenities = [a.strip() for a in params.getlist('amenity') if a.strip()]
        q = params.get('q', '').strip()

        ctx.update(
            q=q,
            selected_zone=selected_zone,
            selected_intent=selected_intent,
            selected_category=selected_category,
            selected_price_level=selected_price_level,
            selected_rating_min=selected_rating_min,
            selected_amenities=selected_amenities,
            price_levels=[(1, "$"), (2, "$$"), (3, "$$$"), (4, "$$$$")],
            rating_thresholds=["4.0", "4.5", "4.8"],
            sort=self.get_sort(),
            sort_options=[(key, label) for key, (label, _) in SORT_OPTIONS.items()],
            intents=ordered_intents(),
            categories=Category.objects.filter(is_active=True),
            zones=Zone.objects.filter(is_active=True),
            amenities=Amenity.objects.filter(is_active=True),
            result_count=ctx['paginator'].count if ctx.get('paginator') else len(ctx['places']),
            querystring=querystring_without_page(self.request),
            has_filters=bool(q or selected_zone or selected_intent or selected_category or selected_amenities or selected_price_level or selected_rating_min),
        )
        return ctx


class PlaceDetailView(DetailView):
    """Place page. Visitors only see verified places; owners and staff can
    also preview their own pending places."""

    model = Place
    template_name = 'places/detail.html'
    context_object_name = 'place'

    def get_queryset(self):
        qs = Place.objects.with_card_data().prefetch_related(
            Prefetch(
                'photos',
                queryset=PlacePhoto.objects.filter(moderation_status='APPROVED').order_by('sort_order', 'created_at'),
                to_attr='approved_photos',
            )
        )
        user = self.request.user
        if user.is_authenticated:
            if user.is_staff or user.is_superuser:
                return qs
            return qs.filter(
                Q(verified=True)
                | Q(business__owner=user)
                | Q(business__members__user=user, business__members__status="ACTIVE")
            ).distinct()
        return qs.public()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        place = self.object
        intent_ids = [pi.intent_id for pi in place.place_intents.all()]

        related = (
            Place.objects.public()
            .with_card_data()
            .exclude(pk=place.pk)
            .filter(
                Q(zone=place.zone)
                | Q(id__in=PlaceIntent.objects.filter(intent_id__in=intent_ids).values('place_id'))
            )
            .order_by('-updated_at')[:4]
        )

        user = self.request.user
        ctx['related_places'] = related
        ctx['is_owner'] = place.business.can_manage(user, "places")
        ctx['is_pending'] = not place.verified
        now = timezone.now()
        ctx['opening_hours'] = place.opening_hours.all()
        ctx['current_signals'] = place.current_signals()
        ctx['business_updates'] = BusinessUpdate.objects.filter(
            business=place.business,
        ).filter(
            Q(place=place) | Q(place__isnull=True),
            status=BusinessUpdate.Status.ACTIVE,
            start_at__lte=now,
            expires_at__gt=now,
        )
        ctx["reviews"] = Review.objects.filter(
            place=place,
            moderation_status=Review.ModerationStatus.APPROVED,
        ).select_related("user")[:10]
        ctx["rating_distribution"] = list(
            Review.objects.filter(
                place=place,
                moderation_status=Review.ModerationStatus.APPROVED,
            ).values("rating").annotate(total=Count("id")).order_by("rating")
        )
        ctx["can_review"] = (
            user.is_authenticated
            and not place.business.can_manage(user, "places")
            and not Review.objects.filter(place=place, user=user).exists()
        )
        return ctx


class UserCorrectionCreateView(FormView):
    form_class = UserCorrectionForm
    template_name = 'places/correction_form.html'

    def get_place(self):
        return get_object_or_404(Place.objects.public(), slug=self.kwargs['slug'])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['place'] = self.get_place()
        return context

    def form_valid(self, form):
        correction = form.save(commit=False)
        correction.place = self.get_place()
        if self.request.user.is_authenticated:
            correction.submitted_by = self.request.user
        correction.save()
        messages.success(self.request, "Thanks. Your correction was submitted for review.")
        return redirect('place_detail', slug=correction.place.slug)


class SavedPlaceToggleView(LoginRequiredMixin, View):
    def post(self, request, slug):
        place = get_object_or_404(Place.objects.public(), slug=slug)
        saved, created = SavedPlace.objects.get_or_create(user=request.user, place=place)
        if not created:
            saved.delete()
            messages.success(request, "Place removed from your saved list.")
        else:
            messages.success(request, "Place saved to your list.")
        return redirect("place_detail", slug=place.slug)


class SavedPlacesView(LoginRequiredMixin, ListView):
    template_name = "places/saved_places.html"
    context_object_name = "places"

    def get_queryset(self):
        return Place.objects.public().with_card_data().filter(
            saved_by__user=self.request.user
        ).order_by("-saved_by__created_at")


class SignalReportCreateView(LoginRequiredMixin, View):
    def post(self, request, pk):
        from django.core.exceptions import ValidationError

        signal = get_object_or_404(
            PlaceSignal.objects.select_related("place").filter(
                pk=pk,
                place__in=Place.objects.public(),
            )
        )
        report = SignalReport(
            signal=signal,
            user=request.user,
            reason=request.POST.get("reason", "OTHER"),
            details=request.POST.get("details", "")[:2000],
        )
        try:
            with transaction.atomic():
                report.full_clean()
                report.save()
        except (IntegrityError, ValidationError):
            messages.error(request, "Your report could not be submitted. Check that you have not already reported this signal.")
        else:
            messages.success(request, "Thanks. The signal was sent to the moderation team.")
        return redirect("place_detail", slug=signal.place.slug)


class ContactEventCreateView(View):
    def post(self, request, slug):
        place = get_object_or_404(Place.objects.public().select_related("business"), slug=slug)
        event_type = request.POST.get("event_type", "")
        if event_type not in ContactEvent.EventType.values:
            messages.error(request, "Unknown contact action.")
            return redirect("place_detail", slug=place.slug)
        if event_type == ContactEvent.EventType.DIRECTIONS:
            target = place.directions_url
        elif event_type in {ContactEvent.EventType.PHONE, ContactEvent.EventType.WHATSAPP}:
            phone = re.sub(r"[^+\d]", "", place.business.phone)
            if not phone or sum(character.isdigit() for character in phone) < 7:
                messages.error(request, "This business does not have a valid public phone number.")
                return redirect("place_detail", slug=place.slug)
            target = (
                f"tel:{phone}"
                if event_type == ContactEvent.EventType.PHONE
                else f"https://wa.me/{phone.lstrip('+')}"
            )
        else:
            target = place.business.website
            parsed = urlsplit(target)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                messages.error(request, "This business does not have a valid public website.")
                return redirect("place_detail", slug=place.slug)
        ContactEvent.objects.create(
            business=place.business,
            place=place,
            event_type=event_type,
        )
        return ContactRedirectResponse(target)


class ContactRedirectResponse(HttpResponseRedirect):
    allowed_schemes = ["http", "https", "ftp", "tel"]
