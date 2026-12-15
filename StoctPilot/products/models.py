
from django.db import models
from django.db.models import Q
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator


class Category(models.Model):
    business = models.ForeignKey(
        "businesses.Business",
        on_delete=models.CASCADE,
        related_name="categories"
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="subcategories"
    )
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "name"],
                condition=Q(parent__isnull=True),
                name="unique_main_category_per_business"
            ),
            models.UniqueConstraint(
                fields=["business", "parent", "name"],
                condition=Q(parent__isnull=False),
                name="unique_subcategory_per_parent"
            ),
        ]

    def __str__(self):
        if self.parent:
            return f"{self.parent.name} → {self.name}"
        return self.name


class Product(models.Model):
    business = models.ForeignKey(
        "businesses.Business",
        on_delete=models.CASCADE,
        related_name="products"
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products"
    )
    subcategory = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subcategory_products"
    )
    name = models.CharField(max_length=150)
    sku = models.CharField(max_length=50)
    barcode = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    purchase_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    selling_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    minimum_stock = models.PositiveIntegerField(default=0)
    image = models.ImageField(upload_to="products/", blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "sku"],
                name="unique_product_sku_per_business"
            ),
            models.CheckConstraint(
                check=Q(purchase_price__gte=0),
                name="product_purchase_price_nonnegative"
            ),
            models.CheckConstraint(
                check=Q(selling_price__gte=0),
                name="product_selling_price_nonnegative"
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.sku})"
    
class ProductVariant(models.Model):
    business = models.ForeignKey(
        "businesses.Business",
        on_delete=models.CASCADE,
        related_name="product_variants"
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="variants"
    )

    name = models.CharField(max_length=150)

    sku = models.CharField(max_length=50)

    barcode = models.CharField(
        max_length=100,
        blank=True
    )

    purchase_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)]
    )

    selling_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)]
    )

    attributes = models.JSONField(
        default=dict,
        blank=True
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

        constraints = [
            models.UniqueConstraint(
                fields=["business", "sku"],
                name="unique_variant_sku_per_business"
            ),

            models.CheckConstraint(
                check=Q(purchase_price__gte=0) | Q(purchase_price__isnull=True),
                name="variant_purchase_price_nonnegative"
            ),

            models.CheckConstraint(
                check=Q(selling_price__gte=0) | Q(selling_price__isnull=True),
                name="variant_selling_price_nonnegative"
            ),
        ]

    def clean(self):
        super().clean()

        if not self.product_id:
            return

        # Variant must belong to the same business as its product.
        if self.business_id and self.product.business_id != self.business_id:
            raise ValidationError({
                "business": "Variant and product must belong to the same business."
            })

        # Do not allow a variant SKU to duplicate a normal product SKU.
        if self.sku and self.business_id:
            existing_product = Product.objects.filter(
                business_id=self.business_id,
                sku__iexact=self.sku
            )

            if existing_product.exists():
                raise ValidationError({
                    "sku": "This SKU is already used by a product in this business."
                })

        if not isinstance(self.attributes, dict):
            raise ValidationError({
                "attributes": "Attributes must be stored as a JSON object."
            })

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def effective_purchase_price(self):
        return (
            self.purchase_price
            if self.purchase_price is not None
            else self.product.purchase_price
        )

    @property
    def effective_selling_price(self):
        return (
            self.selling_price
            if self.selling_price is not None
            else self.product.selling_price
        )

    def __str__(self):
        return f"{self.product.name} - {self.name} ({self.sku})"
