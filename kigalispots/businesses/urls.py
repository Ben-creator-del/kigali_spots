from django.urls import path

from .views import (
    BusinessCreateView,
    BusinessUpdateCancelView,
    BusinessUpdateCreateView,
    BusinessUpdateUpdateView,
    BusinessUpdateView,
    DashboardView,
    BusinessMemberManageView,
    BusinessMemberRemoveView,
    BusinessOwnershipTransferView,
    MemberInvitationAcceptView,
    MemberInvitationsView,
    OpeningHoursManageView,
    PlaceCreateView,
    PlaceSignalCreateView,
    PlaceUpdateView,
)

urlpatterns = [
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("business/invitations/", MemberInvitationsView.as_view(), name="business_invitations"),
    path("business/invitations/<uuid:pk>/accept/", MemberInvitationAcceptView.as_view(), name="business_invitation_accept"),
    path("business/<slug:slug>/members/", BusinessMemberManageView.as_view(), name="business_members"),
    path("business/members/<uuid:pk>/remove/", BusinessMemberRemoveView.as_view(), name="business_member_remove"),
    path("business/create/", BusinessCreateView.as_view(), name="business_create"),
    path("business/<slug:slug>/edit/", BusinessUpdateView.as_view(), name="business_edit"),
    path("business/<slug:slug>/transfer/", BusinessOwnershipTransferView.as_view(), name="business_owner_transfer"),
    path("places/create/", PlaceCreateView.as_view(), name="place_create"),
    path("places/<slug:slug>/edit/", PlaceUpdateView.as_view(), name="place_edit"),
    path("places/<slug:slug>/hours/", OpeningHoursManageView.as_view(), name="opening_hours_edit"),
    path("places/<slug:slug>/signals/submit/", PlaceSignalCreateView.as_view(), name="place_signal_create"),
    path("business-updates/create/", BusinessUpdateCreateView.as_view(), name="business_update_create"),
    path("business-updates/<uuid:pk>/edit/", BusinessUpdateUpdateView.as_view(), name="business_update_edit"),
    path("business-updates/<uuid:pk>/cancel/", BusinessUpdateCancelView.as_view(), name="business_update_cancel"),
]
