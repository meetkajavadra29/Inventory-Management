
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class Sale(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        CONFIRMED = "CONFIRMED", "Confirmed"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    business = models.ForeignKey(
        "businesses.Business",
        on_delete=models.CASCADE,
        related_name="sales"
    )
    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sales"
    )
    warehouse = models.ForeignKey(
        "inventory.Warehouse",
        on_delete=models.PROTECT,
        related_name="sales"
    )
    invoice_number = models.CharField(max_length=50)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT
    )
    sale_date = models.DateTimeField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_sales"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-sale_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "invoice_number"],
                name="unique_invoice_number_per_business"
            ),
            models.CheckConstraint(
                check=(
                    Q(subtotal__gte=0)
                    & Q(tax_amount__gte=0)
                    & Q(discount__gte=0)
                    & Q(total_amount__gte=0)
                ),
                name="sale_amounts_nonnegative"
            ),
        ]

    def __str__(self):
        return self.invoice_number


class SaleItem(models.Model):
    sale = models.ForeignKey(
        Sale,
        on_delete=models.CASCADE,
        related_name="items"
    )

    product = models.ForeignKey(
        "products.Product",
        on_delete=models.PROTECT,
        related_name="sale_items"
    )

    variant = models.ForeignKey(
        "products.ProductVariant",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="sale_items"
    )

    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )

    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    discount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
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
                check=(
                    Q(unit_price__gte=0)
                    & Q(discount__gte=0)
                    & Q(tax_amount__gte=0)
                    & Q(subtotal__gte=0)
                ),
                name="sale_item_amounts_nonnegative"
            )
        ]

    def clean(self):
        super().clean()

        if not self.sale_id or not self.product_id:
            return

        if self.product.business_id != self.sale.business_id:
            raise ValidationError({
                "product": "Product must belong to the sale business."
            })

        if self.variant_id:
            if self.variant.product_id != self.product_id:
                raise ValidationError({
                    "variant": "Selected variant does not belong to this product."
                })

            if self.variant.business_id != self.sale.business_id:
                raise ValidationError({
                    "variant": "Variant must belong to the sale business."
                })

    def __str__(self):
        item_name = (
            f"{self.product.name} - {self.variant.name}"
            if self.variant_id
            else self.product.name
        )
        return f"{item_name} - {self.sale.invoice_number}"


class SalesReturn(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        RECEIVED = "RECEIVED", "Received"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    business = models.ForeignKey(
        "businesses.Business",
        on_delete=models.CASCADE,
        related_name="sales_returns"
    )

    sale = models.ForeignKey(
        Sale,
        on_delete=models.PROTECT,
        related_name="returns"
    )

    return_number = models.CharField(max_length=50)

    reason = models.TextField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )

    refund_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_sales_returns"
    )

    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_sales_returns"
    )

    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_sales_returns"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    received_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "return_number"],
                name="unique_return_number_per_business"
            ),
            models.CheckConstraint(
                check=Q(refund_amount__gte=0),
                name="sales_return_refund_nonnegative"
            ),
        ]

    def clean(self):
        super().clean()

        if self.sale_id and self.business_id:
            if self.sale.business_id != self.business_id:
                raise ValidationError({
                    "sale": "Sale must belong to the same business."
                })

            if self.sale.status not in [
                Sale.Status.CONFIRMED,
                Sale.Status.COMPLETED,
            ]:
                raise ValidationError({
                    "sale": "Only confirmed or completed sales can be returned."
                })

    def __str__(self):
        return self.return_number


class SalesReturnItem(models.Model):

    class ItemCondition(models.TextChoices):
        GOOD = "GOOD", "Good"
        DAMAGED = "DAMAGED", "Damaged"
        DEFECTIVE = "DEFECTIVE", "Defective"
        OTHER = "OTHER", "Other"

    sales_return = models.ForeignKey(
        SalesReturn,
        on_delete=models.CASCADE,
        related_name="items"
    )

    sale_item = models.ForeignKey(
        SaleItem,
        on_delete=models.PROTECT,
        related_name="return_items"
    )

    requested_quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )

    approved_quantity = models.PositiveIntegerField(
        default=0
    )

    condition = models.CharField(
        max_length=20,
        choices=ItemCondition.choices,
        default=ItemCondition.GOOD
    )

    notes = models.TextField(blank=True)

    unit_refund_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    refund_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(requested_quantity__gte=1),
                name="return_requested_quantity_positive"
            ),
            models.CheckConstraint(
                check=Q(approved_quantity__gte=0),
                name="return_approved_quantity_nonnegative"
            ),
            models.CheckConstraint(
                check=Q(refund_amount__gte=0),
                name="return_item_refund_nonnegative"
            ),
            models.CheckConstraint(
                check=Q(unit_refund_amount__gte=0),
                name="return_unit_refund_nonnegative"
            ),
        ]

    def clean(self):
        super().clean()

        if self.approved_quantity > self.requested_quantity:
            raise ValidationError({
                "approved_quantity":
                    "Approved quantity cannot exceed requested quantity."
            })

        if self.sales_return_id and self.sale_item_id:
            if self.sale_item.sale_id != self.sales_return.sale_id:
                raise ValidationError({
                    "sale_item":
                        "Sale item must belong to the original sale."
                })

    def __str__(self):
        return (
            f"{self.sales_return.return_number} - "
            f"{self.sale_item.product.name}"
        )

