
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models


class User(AbstractUser):

    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        MANAGER = "MANAGER", "Manager"
        STAFF = "STAFF", "User"

    business = models.ForeignKey(
        "businesses.Business",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users"
    )

    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_users",
        limit_choices_to={"role": "MANAGER"},
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.STAFF
    )

    phone = models.CharField(max_length=20, blank=True)

    email_verified = models.BooleanField(default=False)

    def clean(self):
        super().clean()

        if self.manager_id:
            if self.manager_id == self.pk:
                raise ValidationError({
                    "manager": "A user cannot manage themselves."
                })

            if self.role != self.Role.STAFF:
                raise ValidationError({
                    "manager": "Only users can be assigned to a manager."
                })

            if self.manager.role != self.Role.MANAGER:
                raise ValidationError({
                    "manager": "Selected account must be a manager."
                })

            if self.manager.business_id != self.business_id:
                raise ValidationError({
                    "manager": "Manager and user must belong to the same business."
                })

    def __str__(self):
        return self.username
