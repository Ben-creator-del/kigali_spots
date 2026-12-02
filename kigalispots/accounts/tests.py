from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class AuthenticationFlowTests(TestCase):
    def setUp(self):
        self.User = get_user_model()

    def create_user(self, email, role="CUSTOMER", password="Testpass123!"):
        user = self.User.objects.create_user(email=email, password=password)
        user.role = role
        user.is_staff = role == "ADMIN"
        user.is_superuser = role == "ADMIN"
        user.save(update_fields=["role", "is_staff", "is_superuser"])
        return user

    def test_customer_login_redirects_to_home(self):
        user = self.create_user("customer@example.com", role="CUSTOMER")

        response = self.client.post(
            reverse("login"),
            {"username": user.email, "password": "Testpass123!"},
            follow=True,
        )

        self.assertRedirects(response, reverse("home"))

    def test_business_owner_login_redirects_to_dashboard(self):
        user = self.create_user("owner@example.com", role="BUSINESS_OWNER")

        response = self.client.post(
            reverse("login"),
            {"username": user.email, "password": "Testpass123!"},
            follow=True,
        )

        self.assertRedirects(response, reverse("dashboard"))

    def test_admin_login_redirects_to_admin(self):
        user = self.create_user("admin@example.com", role="ADMIN")

        response = self.client.post(
            reverse("login"),
            {"username": user.email, "password": "Testpass123!"},
            follow=True,
        )

        self.assertRedirects(response, reverse("admin:index"))

    def test_logout_redirects_to_home_with_message(self):
        user = self.create_user("logout@example.com", role="CUSTOMER")
        self.client.force_login(user)

        response = self.client.get(reverse("logout"), follow=True)

        self.assertRedirects(response, reverse("home"))
        self.assertContains(response, "You have been logged out.")

    def test_business_dashboard_shows_owner_actions(self):
        user = self.create_user("dashboard@example.com", role="BUSINESS_OWNER")
        self.client.force_login(user)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Business Dashboard")
        self.assertContains(response, "My Businesses")
        self.assertContains(response, "Create Business")
        self.assertContains(response, "Create Place")
