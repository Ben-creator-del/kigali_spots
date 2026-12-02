from django import forms

from .models import Review, ReviewReport


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["rating", "title", "body", "visited_on"]
        widgets = {
            "rating": forms.Select(
                choices=[("", "Choose a rating")] + [(value, f"{value} star{'s' if value != 1 else ''}") for value in range(1, 6)],
                attrs={"class": "field-select"},
            ),
            "title": forms.TextInput(attrs={"class": "field-input", "maxlength": "120"}),
            "body": forms.Textarea(attrs={"class": "field-textarea", "rows": 4, "maxlength": "4000"}),
            "visited_on": forms.DateInput(attrs={"class": "field-input", "type": "date"}),
        }


class ReviewReportForm(forms.ModelForm):
    class Meta:
        model = ReviewReport
        fields = ["reason", "details"]
        widgets = {
            "reason": forms.Select(attrs={"class": "field-select"}),
            "details": forms.Textarea(attrs={"class": "field-textarea", "rows": 3, "maxlength": "2000"}),
        }
