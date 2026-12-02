from django.contrib import admin
from django.db import transaction
from django.utils import timezone

from intents.models import PlaceIntent

from .models import (
    Amenity,
    Category,
    OpeningHour,
    Place,
    PlaceAmenity,
    PlaceCategory,
    PlacePhoto,
    PlaceSignal,
    SignalReport,
    SignalType,
    UserCorrection,
    Zone,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'parent', 'sort_order', 'is_active')
    list_filter = ('is_active', 'parent')
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(SignalType)
class SignalTypeAdmin(admin.ModelAdmin):
    list_display = ('label', 'key', 'is_active', 'default_expiry_duration')
    list_filter = ('is_active',)
    search_fields = ('key', 'name', 'label')


@admin.register(PlaceCategory)
class PlaceCategoryAdmin(admin.ModelAdmin):
    list_display = ('place', 'category', 'is_primary')
    list_filter = ('is_primary', 'category')
    search_fields = ('place__name', 'category__name')
    autocomplete_fields = ('place', 'category')


@admin.register(OpeningHour)
class OpeningHourAdmin(admin.ModelAdmin):
    list_display = ('place', 'weekday', 'opens_at', 'closes_at', 'is_closed', 'sort_order')
    list_filter = ('weekday', 'is_closed')
    search_fields = ('place__name',)
    autocomplete_fields = ('place',)


class PlaceCategoryInline(admin.TabularInline):
    model = PlaceCategory
    extra = 1
    autocomplete_fields = ('category',)


class OpeningHourInline(admin.TabularInline):
    model = OpeningHour
    extra = 0


@admin.register(Zone)
class ZoneAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug')
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Amenity)
class AmenityAdmin(admin.ModelAdmin):
    list_display = ('name', 'icon')
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(PlacePhoto)
class PlacePhotoAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'place', 'image')
    list_select_related = ('place',)


class PlaceIntentInline(admin.TabularInline):
    model = PlaceIntent
    extra = 1


class PlaceAmenityInline(admin.TabularInline):
    model = PlaceAmenity
    extra = 1


class PlacePhotoInline(admin.TabularInline):
    model = PlacePhoto
    extra = 0


@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    list_display = ('name', 'business', 'zone', 'address', 'listing_status', 'verification_status', 'verified', 'created_at')
    list_editable = ('verified',)
    list_filter = ('listing_status', 'verification_status', 'verified', 'zone', 'business')
    list_select_related = ('business', 'zone')
    search_fields = ('name', 'slug', 'address', 'business__name')
    ordering = ('name',)
    readonly_fields = ('created_at', 'updated_at')
    prepopulated_fields = {'slug': ('name',)}
    autocomplete_fields = ('business',)
    inlines = [PlaceCategoryInline, OpeningHourInline, PlaceIntentInline, PlaceAmenityInline, PlacePhotoInline]
    actions = ['mark_verified', 'mark_unverified']

    fieldsets = (
        ('Listing', {'fields': ('business', 'name', 'slug', 'description', 'cover_image')}),
        ('Location', {'fields': ('zone', 'address', 'latitude', 'longitude')}),
        ('Status', {'fields': ('listing_status', 'verification_status', 'verified', 'verified_by', 'verified_at', 'verification_notes')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )

    @admin.action(description='Mark selected places as verified (visible to the public)')
    def mark_verified(self, request, queryset):
        updated = queryset.update(
            verified=True,
            listing_status=Place.ListingStatus.PUBLISHED,
            verification_status=Place.VerificationStatus.VERIFIED,
            verified_by=request.user,
            verified_at=timezone.now(),
        )
        self.message_user(request, f'{updated} place(s) verified.')

    @admin.action(description='Mark selected places as unverified (hide from the public)')
    def mark_unverified(self, request, queryset):
        updated = queryset.update(
            verified=False,
            verification_status=Place.VerificationStatus.UNVERIFIED,
            verified_by=None,
            verified_at=None,
        )
        self.message_user(request, f'{updated} place(s) hidden.')


@admin.register(PlaceSignal)
class PlaceSignalAdmin(admin.ModelAdmin):
    list_display = ('place', 'signal_type', 'value', 'source_type', 'moderation_status', 'observed_at', 'expires_at')
    list_filter = ('moderation_status', 'source_type', 'signal_type')
    search_fields = ('place__name', 'signal_type__label', 'value', 'note')
    autocomplete_fields = ('place', 'signal_type', 'source_user')
    actions = ('approve_signals', 'reject_signals')

    @admin.action(description='Approve selected place signals')
    def approve_signals(self, request, queryset):
        updated = queryset.update(moderation_status=PlaceSignal.ModerationStatus.APPROVED)
        self.message_user(request, f'{updated} signal(s) approved.')

    @admin.action(description='Reject selected place signals')
    def reject_signals(self, request, queryset):
        updated = queryset.update(moderation_status=PlaceSignal.ModerationStatus.REJECTED)
        self.message_user(request, f'{updated} signal(s) rejected.')


@admin.register(SignalReport)
class SignalReportAdmin(admin.ModelAdmin):
    list_display = ("signal", "user", "reason", "status", "created_at")
    list_filter = ("status", "reason")
    search_fields = ("signal__place__name", "user__email", "details")
    autocomplete_fields = ("signal", "user", "reviewed_by")
    readonly_fields = ("created_at", "updated_at")


@admin.register(UserCorrection)
class UserCorrectionAdmin(admin.ModelAdmin):
    list_display = ('place', 'field_name', 'status', 'submitted_by', 'created_at', 'reviewed_at')
    list_filter = ('status', 'field_name', 'created_at')
    search_fields = ('place__name', 'field_name', 'suggested_value', 'explanation', 'submitted_by__email')
    readonly_fields = ('created_at', 'updated_at', 'reviewed_by', 'reviewed_at')
    actions = ('accept_corrections', 'reject_corrections')

    def _review(self, request, queryset, status):
        reviewed_at = timezone.now()
        updated = 0
        for correction in queryset:
            if correction.status != UserCorrection.Status.PENDING:
                continue
            with transaction.atomic():
                if status == UserCorrection.Status.ACCEPTED:
                    field_name = correction.field_name.strip().lower()
                    suggested = correction.suggested_value.strip()
                    place = Place.objects.select_for_update().select_related('business').get(pk=correction.place_id)
                    business_fields = {'phone', 'email', 'website'}
                    place_fields = {'name', 'address', 'description'}
                    if field_name in place_fields:
                        setattr(place, field_name, suggested)
                        place.save(update_fields=(field_name, 'updated_at'))
                    elif field_name in business_fields:
                        setattr(place.business, field_name, suggested)
                        place.business.save(update_fields=(field_name, 'updated_at'))
                    else:
                        continue
                correction.status = status
                correction.reviewed_by = request.user
                correction.reviewed_at = reviewed_at
                correction.save(update_fields=('status', 'reviewed_by', 'reviewed_at', 'updated_at'))
                updated += 1
        self.message_user(request, f'{updated} correction(s) reviewed.')

    @admin.action(description='Accept selected corrections')
    def accept_corrections(self, request, queryset):
        self._review(request, queryset, UserCorrection.Status.ACCEPTED)

    @admin.action(description='Reject selected corrections')
    def reject_corrections(self, request, queryset):
        self._review(request, queryset, UserCorrection.Status.REJECTED)
