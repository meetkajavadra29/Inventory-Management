
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q


class Purchase(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ORDERED = "ORDERED", "Ordered"
        PARTIALLY_RECEIVED = "PARTIALLY_RECEIVED", "Partially Received"
        RECEIVED = "RECEIVED", "Received"
        CANCELLED = "CANCELLED", "Cancelled"

    business = models.ForeignKey(
        "businesses.Business",
        on_delete=models.CASCADE,
        related_name="purchases"
    )
    supplier = models.ForeignKey(
        "suppliers.Supplier",
        on_delete=models.PROTECT,
        related_name="purchases"
    )
    warehouse = models.ForeignKey(
        "inventory.Warehouse",
        on_delete=models.PROTECT,
        related_name="purchases"
    )
    purchase_number = models.CharField(max_length=50)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.DRAFT
    )
    purchase_date = models.DateTimeField()
    received_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_purchases"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-purchase_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "purchase_number"],
                name="unique_purchase_number_per_business"
            ),
            models.CheckConstraint(
                check=(
                    Q(subtotal__gte=0)
                    & Q(tax_amount__gte=0)
                    & Q(discount__gte=0)
                    & Q(total_amount__gte=0)
                ),
                name="purchase_amounts_nonnegative"
            ),
        ]

    def __str__(self):
        return self.purchase_number


class PurchaseItem(models.Model):
    purchase = models.ForeignKey(
        Purchase,
        on_delete=models.CASCADE,
        related_name="items"
    )

    product = models.ForeignKey(
        "products.Product",
        on_delete=models.PROTECT,
        related_name="purchase_items"
    )

    variant = models.ForeignKey(
        "products.ProductVariant",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="purchase_items"
    )

    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )
    received_quantity = models.PositiveIntegerField(default=0)

    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )
    tax_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )
    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(received_quantity__lte=F("quantity")),
                name="purchase_received_not_over_ordered"
            ),
            models.CheckConstraint(
                check=(
                    Q(unit_price__gte=0)
                    & Q(tax_amount__gte=0)
                    & Q(subtotal__gte=0)
                ),
                name="purchase_item_amounts_nonnegative"
            ),
        ]

    def clean(self):
        super().clean()

        if not self.purchase_id or not self.product_id:
            return

        if self.product.business_id != self.purchase.business_id:
            raise ValidationError({
                "product": "Product must belong to the purchase business."
            })

        if self.variant_id:
            if self.variant.product_id != self.product_id:
                raise ValidationError({
                    "variant": "Selected variant does not belong to this product."
                })

            if self.variant.business_id != self.purchase.business_id:
                raise ValidationError({
                    "variant": "Variant must belong to the purchase business."
                })

    def __str__(self):
        item_name = (
            f"{self.product.name} - {self.variant.name}"
            if self.variant_id
            else self.product.name
        )
        return f"{item_name} - {self.purchase.purchase_number}"
