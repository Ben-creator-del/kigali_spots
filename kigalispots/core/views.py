from django.db.models import Count, Q
from django.views.generic import TemplateView

from core.utils import ordered_intents
from places.models import Amenity, Category, Place, Zone


def zones_with_counts():
    """Zones annotated with public-place totals only."""
    return Zone.objects.annotate(
        place_total=Count(
            "places",
            filter=Q(
                places__verified=True,
                places__listing_status="PUBLISHED",
                places__verification_status="VERIFIED",
                places__zone__is_active=True,
            ) & ~Q(
                places__business__status__in=["SUSPENDED", "REJECTED"],
            ),
        )
    ).filter(is_active=True).order_by("name")


class HomeView(TemplateView):
    template_name = 'core/home.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        fresh_places = list(Place.objects.public().with_card_data().order_by('-created_at')[:8])
        ctx['featured_place'] = fresh_places[0] if fresh_places else None
        ctx['fresh_places'] = fresh_places
        ctx['intents'] = ordered_intents(with_counts=True)
        ctx['categories'] = Category.objects.filter(is_active=True).annotate(
            place_total=Count(
                "category_places",
                filter=Q(
                    category_places__place__verified=True,
                    category_places__place__listing_status="PUBLISHED",
                    category_places__place__verification_status="VERIFIED",
                    category_places__place__zone__is_active=True,
                ) & ~Q(
                    category_places__place__business__status__in=["SUSPENDED", "REJECTED"],
                ),
            )
        )
        ctx['zones'] = zones_with_counts()
        ctx['verified_total'] = Place.objects.public().count()
        return ctx


class CategoriesView(TemplateView):
    """'Explore places by category': browse by intent, zone and feature."""

    template_name = 'core/categories.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['intents'] = ordered_intents(with_counts=True)
        ctx['categories'] = Category.objects.filter(is_active=True).annotate(
            place_total=Count(
                "category_places",
                filter=Q(
                    category_places__place__verified=True,
                    category_places__place__listing_status="PUBLISHED",
                    category_places__place__verification_status="VERIFIED",
                    category_places__place__zone__is_active=True,
                ) & ~Q(
                    category_places__place__business__status__in=["SUSPENDED", "REJECTED"],
                ),
            )
        )
        ctx['zones'] = zones_with_counts()
        ctx['amenities'] = Amenity.objects.filter(is_active=True).annotate(
            place_total=Count(
                "amenity_places",
                filter=Q(
                    amenity_places__place__verified=True,
                    amenity_places__place__listing_status="PUBLISHED",
                    amenity_places__place__verification_status="VERIFIED",
                    amenity_places__place__zone__is_active=True,
                ) & ~Q(
                    amenity_places__place__business__status__in=["SUSPENDED", "REJECTED"],
                ),
            )
        ).order_by("name")
        return ctx
