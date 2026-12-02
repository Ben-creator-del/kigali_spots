from django.contrib import admin
from django.db.models import Count
from django.core.exceptions import ValidationError

from .models import (
    Business,
    BusinessMember,
    BusinessPlan,
    BusinessSubscription,
    BusinessUpdate,
    ContactEvent,
    FeaturedPlacement,
)
from .services import activate_featured_placement, activate_subscription


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'status', 'email', 'phone', 'place_total', 'created_at')
    search_fields = ('name', 'description', 'email', 'phone', 'owner__email')
    list_filter = ('status', 'created_at')
    prepopulated_fields = {'slug': ('name',)}
    autocomplete_fields = ('owner',)
    readonly_fields = ('created_at', 'updated_at')

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('owner').annotate(_place_total=Count('places'))

    @admin.display(description='Places', ordering='_place_total')
    def place_total(self, obj):
        return obj._place_total


@admin.register(BusinessUpdate)
class BusinessUpdateAdmin(admin.ModelAdmin):
    list_display = ('business', 'place', 'update_type', 'status', 'start_at', 'expires_at')
    list_filter = ('status', 'update_type', 'start_at', 'expires_at')
    search_fields = ('business__name', 'place__name', 'message', 'created_by__email')
    autocomplete_fields = ('business', 'place', 'created_by')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(BusinessMember)
class BusinessMemberAdmin(admin.ModelAdmin):
    list_display = ("business", "user", "role", "status", "invited_by", "invited_at", "accepted_at")
    list_filter = ("role", "status")
    search_fields = ("business__name", "user__email")
    autocomplete_fields = ("business", "user", "invited_by")
    readonly_fields = ("created_at", "updated_at", "invited_at", "accepted_at")


@admin.register(BusinessPlan)
class BusinessPlanAdmin(admin.ModelAdmin):
    list_display = ("name", "price", "currency", "billing_interval", "is_active")
    list_filter = ("is_active", "billing_interval", "currency")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(BusinessSubscription)
class BusinessSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("business", "plan", "status", "payment_status", "starts_at", "ends_at")
    list_filter = ("status", "payment_status", "plan")
    search_fields = ("business__name", "provider_reference")
    autocomplete_fields = ("business", "plan")
    actions = ("activate_selected",)

    @admin.action(description="Activate selected paid or free subscriptions")
    def activate_selected(self, request, queryset):
        activated = 0
        errors = []
        for subscription in queryset:
            try:
                activate_subscription(subscription.pk, request.user)
                activated += 1
            except ValidationError as error:
                errors.append(f"{subscription}: {error}")
        if activated:
            self.message_user(request, f"{activated} subscription(s) activated.")
        if errors:
            self.message_user(request, "; ".join(errors), level="ERROR")


@admin.register(FeaturedPlacement)
class FeaturedPlacementAdmin(admin.ModelAdmin):
    list_display = ("business", "place", "placement_type", "status", "starts_at", "ends_at")
    list_filter = ("status", "placement_type", "payment_status")
    search_fields = ("business__name", "place__name")
    autocomplete_fields = ("business", "place", "subscription")
    actions = ("activate_selected",)

    @admin.action(description="Activate eligible featured placements")
    def activate_selected(self, request, queryset):
        activated = 0
        errors = []
        for placement in queryset:
            try:
                activate_featured_placement(placement.pk, request.user)
                activated += 1
            except ValidationError as error:
                errors.append(f"{placement}: {error}")
        if activated:
            self.message_user(request, f"{activated} featured placement(s) activated.")
        if errors:
            self.message_user(request, "; ".join(errors), level="ERROR")


@admin.register(ContactEvent)
class ContactEventAdmin(admin.ModelAdmin):
    list_display = ("business", "place", "event_type", "created_at")
    list_filter = ("event_type", "created_at")
    search_fields = ("business__name", "place__name")
    readonly_fields = ("business", "place", "event_type", "created_at", "updated_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
