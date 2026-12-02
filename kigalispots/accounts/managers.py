from django.contrib.auth.models import BaseUserManager
from django.core.exceptions import ValidationError


class UserManager(BaseUserManager):
    """Custom user manager for email-based authentication."""

    def create_user(self, email, password=None, **extra_fields):
        """Create and save a regular user."""
        if not email:
            raise ValidationError("Email is required")

        email = self.normalize_email(email).strip().lower()

        if password and len(password) < 8:
            raise ValidationError("Password must be at least 8 characters long")

        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        """Create and save a superuser."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if not extra_fields.get("is_staff"):
            raise ValidationError("Superuser must have is_staff=True")

        if not extra_fields.get("is_superuser"):
            raise ValidationError("Superuser must have is_superuser=True")

        return self.create_user(email, password, **extra_fields)
