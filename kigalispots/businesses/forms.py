import re

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q

from core.utils import validate_image_size
from places.models import Place

from .models import Business, BusinessMember, BusinessUpdate

INPUT = "field-input"
PHONE_RE = re.compile(r"^\+?[\d\s\-().]{7,20}$")


class BusinessForm(forms.ModelForm):
    class Meta:
        model = Business
        fields = ["name", "description", "phone", "email", "logo"]
        widgets = {
            "name": forms.TextInput(attrs={"class": INPUT, "placeholder": "e.g. Shokola Cafe"}),
            "description": forms.Textarea(
                attrs={"class": "field-textarea", "rows": 4, "placeholder": "Tell customers what makes your business special."}
            ),
            "phone": forms.TextInput(attrs={"class": INPUT, "placeholder": "+250 788 000 000"}),
            "email": forms.EmailInput(attrs={"class": INPUT, "placeholder": "hello@yourbusiness.rw"}),
            "logo": forms.FileInput(attrs={"class": "field-file", "accept": "image/*"}),
        }
        help_texts = {
            "logo": "Square image works best. Max 5 MB.",
        }

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if len(name) < 2:
            raise ValidationError("Business name must be at least 2 characters.")
        return name

    def clean_phone(self):
        phone = self.cleaned_data.get("phone", "").strip()
        if phone and not PHONE_RE.match(phone):
            raise ValidationError("Enter a valid phone number, e.g. +250 788 000 000.")
        return phone

    def clean_logo(self):
        return validate_image_size(self.cleaned_data.get("logo"))


class BusinessUpdateForm(forms.ModelForm):
    class Meta:
        model = BusinessUpdate
        fields = ["business", "place", "update_type", "message", "start_at", "expires_at"]
        widgets = {
            "business": forms.Select(attrs={"class": "field-select"}),
            "place": forms.Select(attrs={"class": "field-select"}),
            "update_type": forms.Select(attrs={"class": "field-select"}),
            "message": forms.Textarea(attrs={"class": "field-textarea", "rows": 4}),
            "start_at": forms.DateTimeInput(attrs={"class": "field-input", "type": "datetime-local"}),
            "expires_at": forms.DateTimeInput(attrs={"class": "field-input", "type": "datetime-local"}),
        }

    def __init__(self, *args, owner=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner
        owned_businesses = (
            Business.objects.filter(
                Q(owner=owner)
                | Q(members__user=owner, members__role="MANAGER", members__status="ACTIVE")
            ).distinct()
            if owner else Business.objects.none()
        )
        self.fields["business"].queryset = owned_businesses
        self.fields["place"].queryset = Place.objects.filter(business__in=owned_businesses)
        self.fields["place"].required = False

    def clean(self):
        cleaned = super().clean()
        business = cleaned.get("business")
        place = cleaned.get("place")
        if business and self.owner and not business.can_manage(self.owner, "updates"):
            self.add_error("business", "Only business owners and managers can publish updates.")
        if place and business and place.business_id != business.pk:
            self.add_error("place", "Choose a place that belongs to the selected business.")
        start = cleaned.get("start_at")
        expires = cleaned.get("expires_at")
        if start and expires and expires <= start:
            self.add_error("expires_at", "The update must expire after it starts.")
        return cleaned


class BusinessMemberForm(forms.ModelForm):
    class Meta:
        model = BusinessMember
        fields = ["user", "role"]
        widgets = {
            "user": forms.Select(attrs={"class": "field-select"}),
            "role": forms.Select(attrs={"class": "field-select"}),
        }

    def __init__(self, *args, business, **kwargs):
        super().__init__(*args, **kwargs)
        self.business = business
        self.fields["user"].queryset = self.fields["user"].queryset.exclude(pk=business.owner_id)

    def clean_user(self):
        user = self.cleaned_data["user"]
        if BusinessMember.objects.filter(business=self.business, user=user).exclude(
            status=BusinessMember.Status.REMOVED
        ).exists():
            raise ValidationError("This user already has an invitation or membership.")
        return user
