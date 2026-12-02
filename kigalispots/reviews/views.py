from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import FormView, UpdateView
from django.views import View

from places.models import Place

from .forms import ReviewForm, ReviewReportForm
from .models import Review, ReviewReport


class ReviewCreateView(LoginRequiredMixin, FormView):
    form_class = ReviewForm
    template_name = "reviews/review_form.html"

    def get_place(self):
        return get_object_or_404(Place.objects.public(), slug=self.kwargs["slug"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["place"] = self.get_place()
        return context

    def form_valid(self, form):
        place = self.get_place()
        if place.business.can_manage(self.request.user, "places"):
            raise PermissionDenied("Business managers cannot submit visitor reviews for their own place.")
        try:
            with transaction.atomic():
                Review.objects.create(
                    place=place,
                    user=self.request.user,
                    rating=form.cleaned_data["rating"],
                    title=form.cleaned_data["title"],
                    body=form.cleaned_data["body"],
                    visited_on=form.cleaned_data["visited_on"],
                )
        except IntegrityError:
            form.add_error(None, "You have already reviewed this place.")
            return self.form_invalid(form)
        messages.success(self.request, "Thanks. Your review was submitted for moderation.")
        return redirect("place_detail", slug=place.slug)


class ReviewUpdateView(LoginRequiredMixin, UpdateView):
    model = Review
    form_class = ReviewForm
    template_name = "reviews/review_form.html"

    def get_queryset(self):
        return Review.objects.filter(user=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["place"] = self.object.place
        return context

    def form_valid(self, form):
        review = form.save(commit=False)
        review.moderation_status = Review.ModerationStatus.PENDING
        review.reviewed_by = None
        review.reviewed_at = None
        review.save()
        messages.success(self.request, "Your review was updated and submitted again for moderation.")
        return redirect("place_detail", slug=review.place.slug)


class ReviewDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        review = get_object_or_404(Review.objects.select_related("place"), pk=pk, user=request.user)
        place = review.place
        review.delete()
        messages.success(request, "Your review was deleted.")
        return redirect("place_detail", slug=place.slug)


class ReviewReportCreateView(LoginRequiredMixin, FormView):
    form_class = ReviewReportForm
    template_name = "reviews/report_form.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["review"] = self.get_review()
        return context

    def get_review(self):
        return get_object_or_404(
            Review.objects.select_related("place").filter(
                moderation_status=Review.ModerationStatus.APPROVED,
                place__in=Place.objects.public(),
            ),
            pk=self.kwargs["pk"],
        )

    def form_valid(self, form):
        review = self.get_review()
        if review.user_id == self.request.user.pk:
            raise PermissionDenied("You cannot report your own review.")
        report = form.save(commit=False)
        report.review = review
        report.user = self.request.user
        try:
            report.full_clean()
            report.save()
        except (IntegrityError, ValidationError):
            form.add_error(None, "You have already reported this review.")
            return self.form_invalid(form)
        messages.success(self.request, "Thanks. Your report was sent to the moderation team.")
        return redirect("place_detail", slug=review.place.slug)
