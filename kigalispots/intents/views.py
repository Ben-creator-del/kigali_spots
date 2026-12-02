from django.shortcuts import get_object_or_404
from django.views.generic import ListView

from core.mixins import ClampedPaginationMixin, HtmxPartialMixin
from core.utils import INTENT_BLURBS, ordered_intents
from places.models import Place, Zone
from places.views import SORT_OPTIONS, DEFAULT_SORT, querystring_without_page

from .models import Intent, PlaceIntent


class IntentDetailView(HtmxPartialMixin, ClampedPaginationMixin, ListView):
    """All verified places for one intent, optionally narrowed by zone.

    Extends the normal site layout. In-page HTMX requests (zone chips, sorting,
    pagination) only receive the results fragment.
    """

    template_name = 'intents/detail.html'
    partial_template_name = 'intents/_places_list.html'
    context_object_name = 'places'
    paginate_by = 12

    def dispatch(self, request, *args, **kwargs):
        # Resolve the intent first so an unknown slug is a clean 404.
        self.intent = get_object_or_404(Intent, slug=kwargs['slug'], is_active=True)
        self.intent.blurb = INTENT_BLURBS.get(self.intent.slug, f"Places in Kigali for {self.intent.name.lower()}")
        return super().dispatch(request, *args, **kwargs)

    def get_sort(self):
        sort = self.request.GET.get('sort', DEFAULT_SORT)
        return sort if sort in SORT_OPTIONS else DEFAULT_SORT

    def get_queryset(self):
        qs = Place.objects.public().with_card_data().filter(
            id__in=PlaceIntent.objects.filter(intent=self.intent).values('place_id')
        )
        zone = self.request.GET.get('zone', '').strip()
        if zone:
            qs = qs.filter(zone__slug=zone)
        return qs.order_by(*SORT_OPTIONS[self.get_sort()][1])

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(
            intent=self.intent,
            intents=ordered_intents(with_counts=True),
            zones=Zone.objects.filter(is_active=True),
            selected_zone=self.request.GET.get('zone', '').strip(),
            sort=self.get_sort(),
            sort_options=[(key, label) for key, (label, _) in SORT_OPTIONS.items()],
            result_count=ctx['paginator'].count if ctx.get('paginator') else len(ctx['places']),
            querystring=querystring_without_page(self.request),
        )
        return ctx
