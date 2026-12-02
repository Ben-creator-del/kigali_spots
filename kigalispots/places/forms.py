from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction
from django.forms import inlineformset_factory
from django.db.models import Q

from businesses.models import Business
from core.utils import validate_image_size
from intents.models import Intent, PlaceIntent

from .models import (
    Amenity,
    OpeningHour,
    Place,
    PlaceAmenity,
    PlacePhoto,
    PlaceSignal,
    SignalType,
    UserCorrection,
    Zone,
)

INPUT = "field-input"

# KigaliSpots only lists places in Kigali. These bounds catch typos such as a
# missing minus sign on the latitude. Widen them when you expand to new cities.
KIGALI_LAT_RANGE = (Decimal("-2.10"), Decimal("-1.75"))
KIGALI_LNG_RANGE = (Decimal("29.90"), Decimal("30.35"))


class ZoneForm(forms.ModelForm):
    class Meta:
        model = Zone
        fields = ["name", "slug", "description"]


class AmenityForm(forms.ModelForm):
    class Meta:
        model = Amenity
        fields = ["name", "slug", "icon", "description"]


class PlacePhotoForm(forms.ModelForm):
    class Meta:
        model = PlacePhoto
        fields = ["image", "caption"]


def _coordinate_field(label, placeholder, help_text=""):
    # Accepts up to 10 decimals (Google Maps gives 7); rounded to 6 in clean_*.
    return forms.DecimalField(
        label=label,
        max_digits=14,
        decimal_places=10,
        help_text=help_text,
        widget=forms.NumberInput(
            attrs={"class": INPUT, "step": "any", "placeholder": placeholder, "inputmode": "decimal"}
        ),
    )


class PlaceForm(forms.ModelForm):
    latitude = _coordinate_field(
        "Latitude", "-1.9441", "Tip: in Google Maps, right-click your spot and click the numbers to copy."
    )
    longitude = _coordinate_field("Longitude", "30.0619")
    latitude.required = False
    longitude.required = False

    amenities = forms.ModelMultipleChoiceField(
        queryset=Amenity.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple(attrs={"class": "peer sr-only"}),
        label="Features",
    )
    intents = forms.ModelMultipleChoiceField(
        queryset=Intent.objects.none(),
        required=True,
        widget=forms.CheckboxSelectMultiple(attrs={"class": "peer sr-only"}),
        label="What is this place good for?",
        error_messages={"required": "Choose at least one intent so people can discover this place."},
    )

    class Meta:
        model = Place
        fields = [
            "business",
            "zone",
            "name",
            "description",
            "address",
            "latitude",
            "longitude",
            "price_level",
            "price_currency",
            "average_price",
            "price_basis",
            "price_description",
            "cover_image",
        ]
        widgets = {
            "business": forms.Select(attrs={"class": "field-select"}),
            "zone": forms.Select(attrs={"class": "field-select"}),
            "name": forms.TextInput(attrs={"class": INPUT, "placeholder": "e.g. Shokola Cafe Remera"}),
            "description": forms.Textarea(
                attrs={"class": "field-textarea", "rows": 4, "placeholder": "What makes this place special? What should people expect?"}
            ),
            "address": forms.TextInput(attrs={"class": INPUT, "placeholder": "e.g. KG 7 Ave, near Remera roundabout"}),
            "cover_image": forms.FileInput(attrs={"class": "field-file", "accept": "image/*"}),
            "average_price": forms.NumberInput(attrs={"class": INPUT, "step": "0.01", "min": "0"}),
            "price_currency": forms.TextInput(attrs={"class": INPUT, "maxlength": "3"}),
            "price_description": forms.TextInput(attrs={"class": INPUT, "maxlength": "255"}),
        }
        help_texts = {
            "cover_image": "A bright landscape photo works best. Max 5 MB.",
        }

    def __init__(self, *args, owner=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner

        # Owners can only attach places to their own businesses.
        self.fields["business"].queryset = (
            Business.objects.filter(Q(owner=owner) | Q(members__user=owner, members__status="ACTIVE")).distinct()
            if owner is not None else Business.objects.none()
        )
        self.fields["business"].empty_label = "Select a business"
        self.fields["zone"].empty_label = "Select a zone"
        self.fields["amenities"].queryset = Amenity.objects.all()
        self.fields["intents"].queryset = Intent.objects.all()

        if self.instance and self.instance.pk:
            self.initial["amenities"] = list(
                PlaceAmenity.objects.filter(place=self.instance).values_list("amenity_id", flat=True)
            )
            self.initial["intents"] = list(
                PlaceIntent.objects.filter(place=self.instance).values_list("intent_id", flat=True)
            )

    # -- field cleaning -----------------------------------------------------
    @staticmethod
    def _to_six_places(value):
        return value.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)

    def clean_latitude(self):
        value = self.cleaned_data.get("latitude")
        if value is None:
            return None
        value = self._to_six_places(value)
        low, high = KIGALI_LAT_RANGE
        if not (low <= value <= high):
            raise ValidationError(
                "This latitude is outside Kigali. Kigali latitudes are negative, around -1.95."
            )
        return value

    def clean_longitude(self):
        value = self.cleaned_data.get("longitude")
        if value is None:
            return None
        value = self._to_six_places(value)
        low, high = KIGALI_LNG_RANGE
        if not (low <= value <= high):
            raise ValidationError("This longitude is outside Kigali. Kigali is around 30.06.")
        return value

    def clean_business(self):
        business = self.cleaned_data.get("business")
        if business and self.owner and not business.can_manage(self.owner, "places"):
            raise ValidationError("You may only add a place for a business that belongs to you.")
        return business

    def clean_cover_image(self):
        return validate_image_size(self.cleaned_data.get("cover_image"))

    def save(self, commit=True):
        place = super().save(commit=False)
        price_fields = {
            "price_level", "price_currency", "average_price", "price_basis", "price_description"
        }
        if self.owner and price_fields.intersection(self.changed_data):
            place.price_updated_by = self.owner
        if commit:
            place.save()
            self.save_m2m()
        return place

    def clean(self):
        cleaned = super().clean()
        latitude = cleaned.get("latitude")
        longitude = cleaned.get("longitude")
        if (latitude is None) != (longitude is None):
            self.add_error("latitude", "Enter both coordinates, or leave both blank.")
        return cleaned

    # -- saving intents and amenities ---------------------------------------
    def _save_m2m(self):
        """Runs after the place row exists, for save() and save(commit=False)+save_m2m()."""
        super()._save_m2m()
        self._sync_relations()

    def _sync_relations(self):
        place = self.instance
        with transaction.atomic():
            self._sync(
                PlaceIntent, "intent_id", {i.pk for i in self.cleaned_data.get("intents", [])}, place
            )
            self._sync(
                PlaceAmenity, "amenity_id", {a.pk for a in self.cleaned_data.get("amenities", [])}, place
            )

    @staticmethod
    def _sync(model, fk_attr, wanted_ids, place):
        """Make the bridge table match ``wanted_ids`` without wiping unchanged rows."""
        current_ids = set(model.objects.filter(place=place).values_list(fk_attr, flat=True))
        stale = current_ids - wanted_ids
        if stale:
            model.objects.filter(place=place, **{f"{fk_attr}__in": stale}).delete()
        missing = wanted_ids - current_ids
        if missing:
            model.objects.bulk_create([model(place=place, **{fk_attr: pk}) for pk in missing])


class OpeningHourForm(forms.ModelForm):
    class Meta:
        model = OpeningHour
        fields = ["weekday", "opens_at", "closes_at", "is_closed", "sort_order", "valid_from", "valid_until"]
        widgets = {
            "weekday": forms.Select(attrs={"class": "field-select"}),
            "opens_at": forms.TimeInput(attrs={"class": INPUT, "type": "time"}),
            "closes_at": forms.TimeInput(attrs={"class": INPUT, "type": "time"}),
            "is_closed": forms.CheckboxInput(attrs={"class": "h-4 w-4"}),
            "sort_order": forms.NumberInput(attrs={"class": INPUT, "min": "0"}),
            "valid_from": forms.DateInput(attrs={"class": INPUT, "type": "date"}),
            "valid_until": forms.DateInput(attrs={"class": INPUT, "type": "date"}),
        }

    def has_changed(self):
        if self.is_bound and self.prefix:
            weekday = self.data.get(self.add_prefix("weekday"))
            opens_at = self.data.get(self.add_prefix("opens_at"))
            closes_at = self.data.get(self.add_prefix("closes_at"))
            is_closed = self.data.get(self.add_prefix("is_closed"))
            valid_from = self.data.get(self.add_prefix("valid_from"))
            valid_until = self.data.get(self.add_prefix("valid_until"))
            if not any((weekday, opens_at, closes_at, is_closed, valid_from, valid_until)):
                return False
        return super().has_changed()

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("is_closed") and (cleaned.get("opens_at") or cleaned.get("closes_at")):
            raise ValidationError("Closed intervals cannot have opening or closing times.")
        if cleaned.get("valid_from") and cleaned.get("valid_until") and cleaned["valid_until"] < cleaned["valid_from"]:
            self.add_error("valid_until", "End date cannot be before start date.")
        return cleaned


class OpeningHourFormSetBase(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        schedules = []
        for form in self.forms:
            data = getattr(form, "cleaned_data", None)
            if not data or data.get("DELETE"):
                continue
            weekday = data.get("weekday")
            valid_from = data.get("valid_from") or date.min
            valid_until = data.get("valid_until") or date.max
            if weekday is None or valid_from > valid_until:
                continue
            if data.get("is_closed"):
                schedules.append((weekday, None, None, valid_from, valid_until, True, form))
                continue
            opening = data.get("opens_at")
            closing = data.get("closes_at")
            if opening and closing:
                start = weekday * 1440 + opening.hour * 60 + opening.minute
                end = weekday * 1440 + closing.hour * 60 + closing.minute
                if end <= start:
                    end += 1440
                schedules.append((weekday, start, end, valid_from, valid_until, False, form))

        for index, current in enumerate(schedules):
            weekday, start, end, valid_from, valid_until, is_closed, form = current
            for other in schedules[index + 1:]:
                other_weekday, other_start, other_end, other_from, other_until, other_closed, other_form = other
                dates_overlap = valid_from <= other_until and other_from <= valid_until
                if not dates_overlap:
                    continue
                if weekday == other_weekday and (is_closed or other_closed):
                    self.add_error(None, "A closed day cannot overlap an open interval for the same date range.")
                    break
                if is_closed or other_closed:
                    continue
                # Extend both weekly intervals across the week boundary to catch overnight overlap.
                other_ranges = ((other_start, other_end), (other_start + 10080, other_end + 10080))
                current_ranges = ((start, end), (start + 10080, end + 10080))
                if any(left_start < right_end and right_start < left_end
                       for left_start, left_end in current_ranges
                       for right_start, right_end in other_ranges):
                    other_form.add_error("opens_at", "Opening intervals cannot overlap during the same date range.")
                    break


OpeningHourFormSet = inlineformset_factory(
    Place,
    OpeningHour,
    form=OpeningHourForm,
    formset=OpeningHourFormSetBase,
    extra=7,
    can_delete=True,
    max_num=49,
)


class PlaceSignalForm(forms.ModelForm):
    class Meta:
        model = PlaceSignal
        fields = ["signal_type", "value", "note"]
        widgets = {
            "signal_type": forms.Select(attrs={"class": "field-select"}),
            "value": forms.TextInput(attrs={"class": INPUT}),
            "note": forms.Textarea(attrs={"class": "field-textarea", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["signal_type"].queryset = SignalType.objects.filter(is_active=True)
        selected_id = (
            self.data.get(self.add_prefix("signal_type"))
            if self.is_bound
            else self.initial.get("signal_type", getattr(self.instance, "signal_type_id", None))
        )
        signal_type = SignalType.objects.filter(pk=selected_id, is_active=True).first()
        if signal_type and signal_type.allowed_values:
            self.fields["value"] = forms.ChoiceField(
                choices=[("", "Choose a value")] + [(value, value) for value in signal_type.allowed_values],
                widget=forms.Select(attrs={"class": "field-select"}),
            )

    def clean(self):
        cleaned = super().clean()
        signal_type = cleaned.get("signal_type")
        value = cleaned.get("value")
        if signal_type and signal_type.allowed_values and value not in signal_type.allowed_values:
            self.add_error("value", "Choose a valid value for this update.")
        if signal_type and signal_type.default_expiry_duration.total_seconds() <= 0:
            self.add_error("signal_type", "This signal type needs a positive expiry duration.")
        return cleaned


class UserCorrectionForm(forms.ModelForm):
    CORRECTABLE_FIELDS = (
        ("name", "Place name"),
        ("description", "Description"),
        ("address", "Address"),
        ("zone", "Zone"),
        ("business.phone", "Business phone"),
        ("business.email", "Business email"),
        ("business.website", "Business website"),
    )

    field_name = forms.ChoiceField(
        choices=CORRECTABLE_FIELDS,
        widget=forms.Select(attrs={"class": "field-select"}),
    )

    class Meta:
        model = UserCorrection
        fields = ["field_name", "suggested_value", "explanation", "evidence_url", "evidence_upload"]
        widgets = {
            "suggested_value": forms.Textarea(attrs={"class": "field-textarea", "rows": 3}),
            "explanation": forms.Textarea(attrs={"class": "field-textarea", "rows": 3}),
            "evidence_url": forms.URLInput(attrs={"class": INPUT}),
            "evidence_upload": forms.FileInput(attrs={"class": "field-file", "accept": "image/*"}),
        }

    def clean_evidence_upload(self):
        return validate_image_size(self.cleaned_data.get("evidence_upload"))
