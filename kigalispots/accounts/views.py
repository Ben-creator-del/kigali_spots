from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.views import LoginView, LogoutView
from django.http import HttpResponseRedirect
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import FormView

from .forms import LoginForm, RegistrationForm


def home_for(user):
    """Where each kind of user lands after signing in."""
    if user.is_superuser or user.role == "ADMIN":
        return reverse("admin:index")
    if user.role == "BUSINESS_OWNER":
        return reverse("dashboard")
    return reverse("home")


class BusinessOwnerRegisterView(FormView):
    """Sign-up for customers and business owners (name kept for urls.py)."""

    template_name = "accounts/register.html"
    form_class = RegistrationForm

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(home_for(request.user))
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        initial = super().get_initial()
        # /register/?type=business pre-selects "List my business".
        if self.request.GET.get("type") == "business":
            initial["account_type"] = "BUSINESS_OWNER"
        return initial

    def form_valid(self, form):
        user = form.save()
        login(self.request, user)
        if user.role == "BUSINESS_OWNER":
            messages.success(self.request, "Welcome to KigaliSpots! Create your business to get started.")
            return redirect("business_create")
        messages.success(self.request, "Welcome to KigaliSpots! Start discovering places.")
        return redirect("home")


class BusinessOwnerLoginView(LoginView):
    """Email login. Honours ?next=, otherwise sends each role to its home."""

    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        return home_for(self.request.user)


class BusinessOwnerLogoutView(LogoutView):
    next_page = reverse_lazy("home")

    def dispatch(self, request, *args, **kwargs):
        logout(request)
        messages.success(request, "You have been logged out.")
        return HttpResponseRedirect(self.get_success_url())
