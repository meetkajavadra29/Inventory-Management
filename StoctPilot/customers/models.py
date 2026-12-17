
from django.db import models


class Customer(models.Model):
    business = models.ForeignKey(
        "businesses.Business",
        on_delete=models.CASCADE,
        related_name="customers",
    )

    name = models.CharField(max_length=150)

    email = models.EmailField(blank=True)

    phone = models.CharField(max_length=20)

    address = models.TextField(blank=True)

    gst_number = models.CharField(max_length=15, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

        constraints = [
            models.UniqueConstraint(
                fields=["business", "phone"],
                name="unique_customer_phone_per_business",
            ),
        ]

    def save(self, *args, **kwargs):
        self.phone = self.phone.strip()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name