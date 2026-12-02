from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, TemplateView, UpdateView
from places.forms import OpeningHourFormSet, PlaceForm, PlaceSignalForm
from places.models import OpeningHour, Place, PlaceSignal

from .forms import BusinessForm, BusinessMemberForm, BusinessUpdateForm
from .models import Business, BusinessMember, BusinessUpdate
from .services import transfer_business_owner


class BusinessOwnerRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Only signed-in users with the BUSINESS_OWNER role may use these views."""

    def test_func(self):
        return self.request.user.role == "BUSINESS_OWNER"

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        if self.request.user.is_staff or self.request.user.is_superuser:
            return redirect("admin:index")
        messages.error(self.request, "You need a business account to open that page.")
        return redirect("home")


class BusinessContributorRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    capability = "places"

    def test_func(self):
        user = self.request.user
        if user.is_staff or user.role == "BUSINESS_OWNER":
            return True
        memberships = Business.objects.filter(
            members__user=user,
            members__status="ACTIVE",
        ).distinct()
        return any(business.can_manage(user, self.capability) for business in memberships)

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        messages.error(self.request, "You do not have permission to manage this business.")
        return redirect("dashboard" if self.request.user.role == "BUSINESS_OWNER" else "home")


class BusinessOwnershipTransferView(LoginRequiredMixin, View):
    def post(self, request, slug):
        business = get_object_or_404(Business, slug=slug)
        if business.owner_id != request.user.pk:
            raise PermissionDenied
        email = request.POST.get("email", "").strip().lower()
        if not email:
            messages.error(request, "Enter the email address of the new business owner.")
            return redirect("business_edit", slug=business.slug)
        User = get_user_model()
        new_owner = User.objects.filter(email__iexact=email).first()
        if new_owner is None:
            messages.error(request, "No account was found for that email.")
            return redirect("business_edit", slug=business.slug)
        try:
            transfer_business_owner(business.pk, new_owner, request.user)
        except (PermissionDenied, ValidationError) as error:
            messages.error(request, str(error))
            return redirect("business_edit", slug=business.slug)
        messages.success(request, "Business ownership transferred.")
        return redirect("dashboard")


class BusinessMemberManageView(LoginRequiredMixin, View):
    template_name = "businesses/members.html"

    def dispatch(self, request, *args, **kwargs):
        self.business = get_object_or_404(Business, slug=kwargs["slug"])
        if not self.business.can_manage(request.user, "members"):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, {
            "business": self.business,
            "members": self.business.members.exclude(status=BusinessMember.Status.REMOVED),
            "form": BusinessMemberForm(business=self.business),
        })

    def post(self, request, *args, **kwargs):
        form = BusinessMemberForm(request.POST, business=self.business)
        if form.is_valid():
            member = form.save(commit=False)
            member.business = self.business
            member.invited_by = request.user
            member.status = BusinessMember.Status.INVITED
            member.accepted_at = None
            existing = BusinessMember.objects.filter(
                business=self.business,
                user=member.user,
            ).first()
            if existing:
                existing.role = member.role
                existing.status = BusinessMember.Status.INVITED
                existing.invited_by = request.user
                existing.invited_at = timezone.now()
                existing.accepted_at = None
                existing.save(update_fields=("role", "status", "invited_by", "invited_at", "accepted_at", "updated_at"))
            else:
                member.save()
            messages.success(request, "Invitation created. The selected user can accept it from their account.")
            return redirect("business_members", slug=self.business.slug)
        return render(request, self.template_name, {
            "business": self.business,
            "members": self.business.members.exclude(status=BusinessMember.Status.REMOVED),
            "form": form,
        })


class BusinessMemberRemoveView(LoginRequiredMixin, View):
    def post(self, request, pk):
        member = get_object_or_404(BusinessMember.objects.select_related("business"), pk=pk)
        if not member.business.can_manage(request.user, "members"):
            raise PermissionDenied
        member.status = BusinessMember.Status.REMOVED
        member.accepted_at = None
        member.save(update_fields=("status", "accepted_at", "updated_at"))
        messages.success(request, "Business access removed.")
        return redirect("business_members", slug=member.business.slug)


class MemberInvitationsView(LoginRequiredMixin, TemplateView):
    template_name = "businesses/invitations.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["invitations"] = BusinessMember.objects.filter(
            user=self.request.user,
            status=BusinessMember.Status.INVITED,
        ).select_related("business", "invited_by")
        return context


class MemberInvitationAcceptView(LoginRequiredMixin, View):
    @transaction.atomic
    def post(self, request, pk):
        member = get_object_or_404(
            BusinessMember.objects.select_for_update().select_related("business"),
            pk=pk,
            user=request.user,
            status=BusinessMember.Status.INVITED,
        )
        member.status = BusinessMember.Status.ACTIVE
        member.accepted_at = timezone.now()
        member.full_clean()
        member.save(update_fields=("status", "accepted_at", "updated_at"))
        messages.success(request, "Business invitation accepted.")
        return redirect("dashboard")


class DashboardView(BusinessContributorRequiredMixin, TemplateView):
    template_name = "businesses/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        businesses = Business.objects.filter(
            Q(owner=user) | Q(members__user=user, members__status="ACTIVE")
        ).distinct().annotate(place_total=Count("places"))
        places = list(
            Place.objects.filter(business__in=businesses)
            .with_card_data()
            .order_by("-created_at")
        )
        live_count = sum(1 for place in places if place.verified)

        ctx["businesses"] = businesses
        ctx["business"] = businesses.first()
        ctx["places"] = places
        ctx["place_count"] = len(places)
        ctx["live_count"] = live_count
        ctx["pending_count"] = len(places) - live_count
        ctx["recent_places"] = places[:5]
        ctx["business_updates"] = BusinessUpdate.objects.filter(
            business__in=businesses
        ).select_related("business", "place")[:10]
        ctx["editable_update_business_ids"] = [
            business.pk for business in businesses if business.can_manage(user, "updates")
        ]
        return ctx


class BusinessCreateView(BusinessOwnerRequiredMixin, CreateView):
    model = Business
    form_class = BusinessForm
    template_name = "businesses/business_form.html"
    success_url = reverse_lazy("dashboard")

    def form_valid(self, form):
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, "Business created successfully.")
        return response

    def get_success_url(self):
        # First business and no places yet: guide the owner straight to "add a place".
        if not Place.objects.filter(business__owner=self.request.user).exists():
            return f"{reverse('place_create')}?business={self.object.slug}"
        return super().get_success_url()


class BusinessUpdateView(BusinessOwnerRequiredMixin, UpdateView):
    model = Business
    form_class = BusinessForm
    template_name = "businesses/business_form.html"
    success_url = reverse_lazy("dashboard")

    def get_queryset(self):
        # Owners can only ever load their own businesses (404 otherwise).
        return Business.objects.filter(owner=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "Business updated successfully.")
        return super().form_valid(form)


class PlaceCreateView(BusinessContributorRequiredMixin, CreateView):
    model = Place
    form_class = PlaceForm
    template_name = "businesses/place_form.html"
    success_url = reverse_lazy("dashboard")

    def get(self, request, *args, **kwargs):
        if not Business.objects.filter(
            Q(owner=request.user)
            | Q(members__user=request.user, members__status="ACTIVE")
        ).distinct().exists():
            messages.info(request, "Create your business first, then you can add places to it.")
            return redirect("business_create" if request.user.role == "BUSINESS_OWNER" else "home")
        return super().get(request, *args, **kwargs)

    def get_initial(self):
        initial = super().get_initial()
        businesses = Business.objects.filter(
            Q(owner=self.request.user)
            | Q(members__user=self.request.user, members__status="ACTIVE")
        ).distinct()
        wanted = businesses.filter(slug=self.request.GET.get("business", "")).first()
        if wanted is None and businesses.count() == 1:
            wanted = businesses.first()
        if wanted is not None:
            initial["business"] = wanted.pk
        return initial

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["owner"] = self.request.user
        return kwargs

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(
            self.request,
            "Place submitted. It will appear publicly once KigaliSpots verifies it.",
        )
        return response


class PlaceUpdateView(BusinessContributorRequiredMixin, UpdateView):
    model = Place
    form_class = PlaceForm
    template_name = "businesses/place_form.html"
    success_url = reverse_lazy("dashboard")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["owner"] = self.request.user
        return kwargs

    def get_queryset(self):
        return Place.objects.filter(
            Q(business__owner=self.request.user)
            | Q(business__members__user=self.request.user, business__members__status="ACTIVE")
        ).distinct()

    def form_valid(self, form):
        messages.success(self.request, "Place updated successfully.")
        return super().form_valid(form)


class OpeningHoursManageView(BusinessContributorRequiredMixin, View):
    template_name = "businesses/opening_hours_form.html"

    def get_place(self):
        return get_object_or_404(
            Place.objects.filter(
                Q(business__owner=self.request.user)
                | Q(business__members__user=self.request.user, business__members__status="ACTIVE")
            ).select_related("business").distinct(),
            slug=self.kwargs["slug"],
        )

    def get(self, request, *args, **kwargs):
        place = self.get_place()
        formset = OpeningHourFormSet(instance=place, prefix="hours")
        return render(request, self.template_name, {"place": place, "formset": formset})

    def post(self, request, *args, **kwargs):
        place = self.get_place()
        formset = OpeningHourFormSet(request.POST, instance=place, prefix="hours")
        if formset.is_valid():
            formset.save()
            messages.success(request, "Opening hours updated.")
            return redirect("opening_hours_edit", slug=place.slug)
        return render(request, self.template_name, {"place": place, "formset": formset})


class PlaceSignalCreateView(BusinessContributorRequiredMixin, CreateView):
    model = PlaceSignal
    form_class = PlaceSignalForm
    template_name = "businesses/place_signal_form.html"

    def get_place(self):
        return get_object_or_404(
            Place.objects.filter(
                Q(business__owner=self.request.user)
                | Q(business__members__user=self.request.user, business__members__status="ACTIVE")
            ).distinct(),
            slug=self.kwargs["slug"],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["place"] = self.get_place()
        return context

    def form_valid(self, form):
        signal_type = form.cleaned_data["signal_type"]
        observed_at = timezone.now()
        form.instance.place = self.get_place()
        form.instance.source_type = PlaceSignal.SourceType.OWNER
        form.instance.source_user = self.request.user
        form.instance.observed_at = observed_at
        form.instance.expires_at = observed_at + signal_type.default_expiry_duration
        form.instance.moderation_status = PlaceSignal.ModerationStatus.PENDING
        messages.success(self.request, "Your place update was submitted for review.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("dashboard")


class BusinessUpdateCreateView(BusinessContributorRequiredMixin, CreateView):
    model = BusinessUpdate
    form_class = BusinessUpdateForm
    template_name = "businesses/business_update_form.html"
    success_url = reverse_lazy("dashboard")
    capability = "updates"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["owner"] = self.request.user
        return kwargs

    def get_queryset(self):
        return BusinessUpdate.objects.filter(
            Q(business__owner=self.request.user)
            | Q(business__members__user=self.request.user, business__members__role="MANAGER", business__members__status="ACTIVE")
        ).distinct()

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        form.instance.status = BusinessUpdate.Status.ACTIVE
        messages.success(self.request, "Business update published.")
        return super().form_valid(form)


class BusinessUpdateUpdateView(BusinessContributorRequiredMixin, UpdateView):
    model = BusinessUpdate
    form_class = BusinessUpdateForm
    template_name = "businesses/business_update_form.html"
    success_url = reverse_lazy("dashboard")
    capability = "updates"

    def get_queryset(self):
        return BusinessUpdate.objects.filter(
            Q(business__owner=self.request.user)
            | Q(business__members__user=self.request.user, business__members__role="MANAGER", business__members__status="ACTIVE")
        ).distinct()

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["owner"] = self.request.user
        return kwargs


class BusinessUpdateCancelView(BusinessContributorRequiredMixin, View):
    capability = "updates"

    def post(self, request, *args, **kwargs):
        update = get_object_or_404(
            BusinessUpdate.objects.filter(
                Q(business__owner=request.user)
                | Q(business__members__user=request.user, business__members__role="MANAGER", business__members__status="ACTIVE")
            ).distinct(),
            pk=kwargs["pk"],
        )
        update.status = BusinessUpdate.Status.CANCELLED
        update.save(update_fields=["status", "updated_at"])
        messages.success(request, "Business update cancelled.")
        return redirect("dashboard")
