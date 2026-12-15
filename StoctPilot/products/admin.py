
from django import forms
from django.contrib import admin
from .models import Category, Product,ProductVariant


class CategoryAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "business",
        "is_active",
        "created_at",
    )
    search_fields = ("name", "business__name")
    list_filter = ("business", "is_active")
    readonly_fields = ("created_at",)
    list_per_page = 25

    def get_queryset(self, request):
        return super().get_queryset(request).filter(
            parent__isnull=True
        )


class SubcategoryAdminForm(forms.ModelForm):

    class Meta:
        model = Category
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Only main categories can be selected as parents.
        self.fields["parent"].queryset = Category.objects.filter(
            parent__isnull=True
        ).select_related("business")

    def clean(self):
        cleaned_data = super().clean()

        parent = cleaned_data.get("parent")
        business = cleaned_data.get("business")

        if not parent:
            self.add_error(
                "parent",
                "Please select a main category."
            )
            return cleaned_data

        if parent.parent_id is not None:
            self.add_error(
                "parent",
                "A subcategory cannot be a parent."
            )

        if business and parent.business_id != business.id:
            self.add_error(
                "parent",
                "The main category must belong to the same business."
            )

        # Prevent assigning a new subcategory to an inactive category.
        # Existing subcategories can still be edited without changing
        # their inactive parent.
        parent_changed = (
            not self.instance.pk
            or parent.pk != self.instance.parent_id
        )

        if not parent.is_active and parent_changed:
            self.add_error(
                "parent",
                "You cannot assign a subcategory to an inactive category."
            )

        return cleaned_data


class SubcategoryAdmin(admin.ModelAdmin):
    form = SubcategoryAdminForm

    list_display = (
        "id",
        "name",
        "get_main_category",
        "business",
        "is_active",
        "created_at",
    )

    search_fields = (
        "name",
        "parent__name",
        "business__name",
    )

    list_filter = ("business", "is_active", "parent")
    readonly_fields = ("created_at",)
    list_per_page = 25

    def get_queryset(self, request):
        return super().get_queryset(request).filter(
            parent__isnull=False
        )

    @admin.display(description="Main Category")
    def get_main_category(self, obj):
        return obj.parent.name if obj.parent_id else "-"


class CategoryProxy(Category):
    class Meta:
        proxy = True
        verbose_name = "Subcategory"
        verbose_name_plural = "Subcategories"


admin.site.register(Category, CategoryAdmin)
admin.site.register(CategoryProxy, SubcategoryAdmin)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "sku",
        "category",
        "subcategory",
        "business",
        "purchase_price",
        "selling_price",
        "minimum_stock",
        "is_active",
    )

    search_fields = (
        "name",
        "sku",
        "barcode",
        "business__name",
    )

    list_filter = ("business", "category", "is_active")
    readonly_fields = ("created_at", "updated_at")
    list_per_page = 20

@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "name",
        "product",
        "sku",
        "barcode",
        "purchase_price",
        "selling_price",
        "business",
        "is_active",
        "created_at",
    )

    search_fields = (
        "name",
        "sku",
        "barcode",
        "product__name",
        "business__name",
    )

    list_filter = (
        "business",
        "is_active",
        "created_at",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    list_per_page = 25

    autocomplete_fields = ("product", "business")
