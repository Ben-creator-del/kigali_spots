from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError

from .models import User

INPUT = "field-input"


class RegistrationForm(forms.ModelForm):
    """Sign-up for customers and business owners (admins are never self-registered)."""

    ACCOUNT_TYPES = [
        ("CUSTOMER", "Explore Kigali"),
        ("BUSINESS_OWNER", "List my business"),
    ]

    account_type = forms.ChoiceField(
        label="I want to",
        choices=ACCOUNT_TYPES,
        initial="CUSTOMER",
        widget=forms.RadioSelect(attrs={"class": "peer sr-only"}),
    )
    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={"class": INPUT, "autocomplete": "new-password"}),
        help_text="At least 8 characters. Avoid common passwords.",
    )
    password2 = forms.CharField(
        label="Confirm password",
        strip=False,
        widget=forms.PasswordInput(attrs={"class": INPUT, "autocomplete": "new-password"}),
    )

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "phone"]
        widgets = {
            "first_name": forms.TextInput(attrs={"class": INPUT, "autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"class": INPUT, "autocomplete": "family-name"}),
            "email": forms.EmailInput(attrs={"class": INPUT, "autocomplete": "email", "placeholder": "you@example.com"}),
            "phone": forms.TextInput(attrs={"class": INPUT, "autocomplete": "tel", "placeholder": "+250 7XX XXX XXX"}),
        }

    def clean_email(self):
        # Stored lower-case so login works regardless of how it is typed.
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("A user with that email already exists.")
        return email

    def clean_password2(self):
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            raise ValidationError("The two password fields didn’t match.")
        return password2

    def _post_clean(self):
        super()._post_clean()
        # Run the validators configured in AUTH_PASSWORD_VALIDATORS.
        password = self.cleaned_data.get("password2")
        if password:
            try:
                password_validation.validate_password(password, self.instance)
            except ValidationError as error:
                self.add_error("password2", error)

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = self.cleaned_data["account_type"]
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


# Backwards-compatible name used by older imports.
BusinessOwnerRegistrationForm = RegistrationForm


class LoginForm(AuthenticationForm):
    """Email + password login (field is still called ``username`` for Django)."""

    username = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(
            attrs={"class": INPUT, "autofocus": True, "autocomplete": "email", "placeholder": "you@example.com"}
        ),
    )
    password = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={"class": INPUT, "autocomplete": "current-password"}),
    )

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Please enter a correct email and password.",
    }

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()
