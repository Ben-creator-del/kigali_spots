from django.utils.cache import patch_vary_headers


class HtmxPartialMixin:
    """Serve a small HTML fragment for in-page HTMX requests, the full page otherwise.

    Three cases must receive the FULL page, otherwise HTMX replaces the whole
    document with a fragment and the layout disappears:

    * normal browser navigation (no ``HX-Request`` header)
    * ``hx-boost`` navigation (``HX-Boosted``)
    * history restore after a cache miss (``HX-History-Restore-Request``)

    ``Vary`` is also set so the browser never serves a cached fragment when the
    user presses Back or opens the URL directly.
    """

    partial_template_name = None

    def is_htmx_partial_request(self):
        headers = self.request.headers
        return (
            headers.get("HX-Request") == "true"
            and headers.get("HX-Boosted") != "true"
            and headers.get("HX-History-Restore-Request") != "true"
        )

    def get_template_names(self):
        if self.partial_template_name and self.is_htmx_partial_request():
            return [self.partial_template_name]
        return super().get_template_names()

    def render_to_response(self, context, **response_kwargs):
        response = super().render_to_response(context, **response_kwargs)
        patch_vary_headers(
            response, ("HX-Request", "HX-Boosted", "HX-History-Restore-Request")
        )
        return response


class ClampedPaginationMixin:
    """Never 404 on a bad ``?page=``: invalid becomes page 1, too high becomes the last page."""

    def paginate_queryset(self, queryset, page_size):
        paginator = self.get_paginator(
            queryset,
            page_size,
            orphans=self.get_paginate_orphans(),
            allow_empty_first_page=self.get_allow_empty(),
        )
        try:
            number = int(self.request.GET.get("page", 1))
        except (TypeError, ValueError):
            number = 1
        number = min(max(number, 1), paginator.num_pages)
        page = paginator.page(number)
        return (paginator, page, page.object_list, page.has_other_pages())
