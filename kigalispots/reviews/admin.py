from django.contrib import admin
from .models import Review, ReviewReport
from .services import moderate_review, moderate_review_report


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("place", "user", "rating", "moderation_status", "created_at", "reviewed_at")
    list_filter = ("moderation_status", "rating", "created_at")
    search_fields = ("place__name", "user__email", "title", "body")
    autocomplete_fields = ("place", "user", "reviewed_by")
    readonly_fields = ("created_at", "updated_at")
    actions = ("approve_reviews", "reject_reviews")

    def _moderate(self, request, queryset, status):
        for review in queryset.iterator():
            moderate_review(review.pk, status, request.user)

    @admin.action(description="Approve selected reviews")
    def approve_reviews(self, request, queryset):
        self._moderate(request, queryset, Review.ModerationStatus.APPROVED)

    @admin.action(description="Reject selected reviews")
    def reject_reviews(self, request, queryset):
        self._moderate(request, queryset, Review.ModerationStatus.REJECTED)


@admin.register(ReviewReport)
class ReviewReportAdmin(admin.ModelAdmin):
    list_display = ("review", "user", "reason", "status", "created_at")
    list_filter = ("status", "reason")
    search_fields = ("review__place__name", "user__email", "details")
    autocomplete_fields = ("review", "user", "reviewed_by")
    actions = ("mark_reviewed", "dismiss_reports")

    def _moderate_reports(self, request, queryset, status):
        for report in queryset.iterator():
            moderate_review_report(report.pk, status, request.user)

    @admin.action(description="Mark selected reports reviewed")
    def mark_reviewed(self, request, queryset):
        self._moderate_reports(request, queryset, ReviewReport.Status.REVIEWED)

    @admin.action(description="Dismiss selected reports")
    def dismiss_reports(self, request, queryset):
        self._moderate_reports(request, queryset, ReviewReport.Status.DISMISSED)
