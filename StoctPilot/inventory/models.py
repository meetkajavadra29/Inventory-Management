
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class Warehouse(models.Model):
    business = models.ForeignKey(
        "businesses.Business",
        on_delete=models.CASCADE,
        related_name="warehouses"
    )
    name = models.CharField(max_length=150)
    location = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "name"],
                name="unique_warehouse_name_per_business"
            )
        ]

    def __str__(self):
        return self.name


class Stock(models.Model):
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.CASCADE,
        related_name="stock_records"
    )

    product = models.ForeignKey(
        "products.Product",
        on_delete=models.PROTECT,
        related_name="stock_records"
    )

    variant = models.ForeignKey(
        "products.ProductVariant",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_records"
    )

    quantity = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["warehouse", "product"],
                condition=Q(variant__isnull=True),
                name="unique_product_stock_per_warehouse"
            ),
            models.UniqueConstraint(
                fields=["warehouse", "variant"],
                condition=Q(variant__isnull=False),
                name="unique_variant_stock_per_warehouse"
            ),
            models.CheckConstraint(
                check=Q(quantity__gte=0),
                name="stock_quantity_nonnegative"
            ),
        ]

    def clean(self):
        super().clean()

        if self.variant_id:
            if self.variant.product_id != self.product_id:
                raise ValidationError({
                    "variant": "Selected variant does not belong to this product."
                })

            if self.variant.business_id != self.warehouse.business_id:
                raise ValidationError({
                    "variant": "Variant and warehouse must belong to the same business."
                })

        if self.product_id and self.product.business_id != self.warehouse.business_id:
            raise ValidationError({
                "product": "Product and warehouse must belong to the same business."
            })

    def __str__(self):
        item_name = (
            f"{self.product.name} - {self.variant.name}"
            if self.variant_id
            else self.product.name
        )
        return f"{item_name} - {self.warehouse.name}: {self.quantity}"


class StockMovement(models.Model):

    class MovementType(models.TextChoices):
        IN = "IN", "Stock In"
        OUT = "OUT", "Stock Out"
        ADJUSTMENT_IN = "ADJUSTMENT_IN", "Adjustment In"
        ADJUSTMENT_OUT = "ADJUSTMENT_OUT", "Adjustment Out"

    class ReferenceType(models.TextChoices):
        PURCHASE = "PURCHASE", "Purchase"
        SALE = "SALE", "Sale"
        SALE_RETURN = "SALE_RETURN", "Sales Return"
        ADJUSTMENT = "ADJUSTMENT", "Manual Adjustment"
        TRANSFER = "TRANSFER", "Warehouse Transfer"
       

    business = models.ForeignKey(
        "businesses.Business",
        on_delete=models.CASCADE,
        related_name="stock_movements"
    )

    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="movements"
    )

    product = models.ForeignKey(
        "products.Product",
        on_delete=models.PROTECT,
        related_name="stock_movements"
    )

    variant = models.ForeignKey(
        "products.ProductVariant",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_movements"
    )

    movement_type = models.CharField(
        max_length=20,
        choices=MovementType.choices
    )

    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )

    stock_before = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    stock_after = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    reference_type = models.CharField(
        max_length=20,
        choices=ReferenceType.choices,
        blank=True
    )

    reference_id = models.PositiveBigIntegerField(
        null=True,
        blank=True
    )

    notes = models.TextField(blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        super().clean()

        if self.variant_id:
            if self.variant.product_id != self.product_id:
                raise ValidationError({
                    "variant": "Selected variant does not belong to this product."
                })

            if self.variant.business_id != self.business_id:
                raise ValidationError({
                    "variant": "Variant and movement must belong to the same business."
                })

        if self.product_id and self.product.business_id != self.business_id:
            raise ValidationError({
                "product": "Product and movement must belong to the same business."
            })

        if self.warehouse_id and self.warehouse.business_id != self.business_id:
            raise ValidationError({
                "warehouse": "Warehouse and movement must belong to the same business."
            })

    def __str__(self):
        item_name = (
            f"{self.product.name} - {self.variant.name}"
            if self.variant_id
            else self.product.name
        )
        return f"{self.movement_type} - {item_name} ({self.quantity})"
