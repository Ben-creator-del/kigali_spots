from django.contrib import admin

from .models import Intent, PlaceIntent


@admin.register(Intent)
class IntentAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'icon')
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}


@admin.register(PlaceIntent)
class PlaceIntentAdmin(admin.ModelAdmin):
    list_display = ('place', 'intent')
    list_select_related = ('place', 'intent')
    search_fields = ('place__name', 'intent__name')
    list_filter = ('intent',)
