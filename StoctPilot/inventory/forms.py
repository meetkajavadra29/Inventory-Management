
from django import forms
from core.permissions import get_user_warehouses
from .models import Warehouse, StockMovement
from products.models import Product,ProductVariant



class WarehouseForm(forms.ModelForm):

    class Meta:
        model = Warehouse
        fields = [
            "name",
            "location",
            "is_active",
        ]

        widgets = {
            "name": forms.TextInput(attrs={
                "placeholder": "Enter warehouse name",
                "class": "form-control",
            }),
            "location": forms.Textarea(attrs={
                "rows": 3,
                "placeholder": "Enter warehouse address",
                "class": "form-control",
            }),
            "is_active": forms.CheckboxInput(attrs={
                "class": "form-check-input",
            }),
        }

    def __init__(self, *args, business=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None:
            raise ValueError("Business is required.")

        self.business = business

    def clean_name(self):
        name = self.cleaned_data["name"].strip()

        existing = Warehouse.objects.filter(
            business=self.business,
            name__iexact=name,
        )

        if self.instance.pk:
            existing = existing.exclude(pk=self.instance.pk)

        if existing.exists():
            raise forms.ValidationError(
                "A warehouse with this name already exists in your business."
            )

        return name

    def save(self, commit=True):
        warehouse = super().save(commit=False)
        warehouse.business = self.business

        if commit:
            warehouse.save()

        return warehouse



class StockAdjustmentForm(forms.Form):

    product = forms.ModelChoiceField(
        queryset=Product.objects.none(),
        widget=forms.Select(attrs={
            "class": "form-select js-product-search",
            "data-ajax-url": "/products/ajax/product-search/",
            "data-placeholder": "Search by product name, SKU or barcode",
        }),
    )

    variant = forms.ModelChoiceField(
        queryset=ProductVariant.objects.none(),
        required=False,
        label="Product Variant",
        widget=forms.Select(attrs={
            "class": "form-select",
        }),
    )

    warehouse = forms.ModelChoiceField(
        queryset=Warehouse.objects.none(),
        widget=forms.Select(attrs={
            "class": "form-select",
        }),
    )

    actual_quantity = forms.IntegerField(
        min_value=0,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "min": "0",
            "placeholder": "Enter actual physical quantity",
        }),
    )

    reason = forms.CharField(
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "rows": 3,
            "placeholder": "Explain why stock needs adjustment",
        }),
    )

    def __init__(self, *args, business=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None or user is None:
            raise ValueError("Business and user are required.")

        self.business = business
        self.user = user

        if self.is_bound:
            selected_product_id = self.data.get(
                self.add_prefix("product")
            )

            self.fields["product"].queryset = Product.objects.filter(
                business=business,
                is_active=True,
                pk=selected_product_id,
            )

            self.fields["variant"].queryset = ProductVariant.objects.filter(
                business=business,
                product_id=selected_product_id,
                is_active=True,
            ).order_by("name")

        self.fields["warehouse"].queryset = get_user_warehouses(
            user
        ).order_by("name")

    def clean(self):
        cleaned_data = super().clean()

        product = cleaned_data.get("product")
        variant = cleaned_data.get("variant")
        warehouse = cleaned_data.get("warehouse")
        reason = cleaned_data.get("reason")

        if product and product.business_id != self.business.id:
            raise forms.ValidationError("Invalid product.")

        if warehouse and warehouse.business_id != self.business.id:
            raise forms.ValidationError("Invalid warehouse.")

        if product:
            has_variants = ProductVariant.objects.filter(
                business=self.business,
                product=product,
                is_active=True,
            ).exists()

            if has_variants and not variant:
                self.add_error(
                    "variant",
                    "Please select a product variant."
                )

        if variant and product and variant.product_id != product.id:
            self.add_error(
                "variant",
                "Selected variant does not belong to this product."
            )

        if reason and not reason.strip():
            self.add_error("reason", "Please enter an adjustment reason.")

        return cleaned_data


class WarehouseTransferForm(forms.Form):

    product = forms.ModelChoiceField(
        queryset=Product.objects.none(),
        widget=forms.Select(attrs={
            "class": "form-select js-product-search",
            "data-ajax-url": "/products/ajax/product-search/",
            "data-placeholder": "Search by product name, SKU or barcode",
        }),
    )

    variant = forms.ModelChoiceField(
        queryset=ProductVariant.objects.none(),
        required=False,
        label="Product Variant",
        widget=forms.Select(attrs={
            "class": "form-select",
        }),
    )

    source_warehouse = forms.ModelChoiceField(
        queryset=Warehouse.objects.none(),
        label="From Warehouse",
        widget=forms.Select(attrs={
            "class": "form-select",
        }),
    )

    destination_warehouse = forms.ModelChoiceField(
        queryset=Warehouse.objects.none(),
        label="To Warehouse",
        widget=forms.Select(attrs={
            "class": "form-select",
        }),
    )

    quantity = forms.IntegerField(
        min_value=1,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "min": "1",
            "placeholder": "Enter transfer quantity",
        }),
    )

    notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "rows": 3,
            "placeholder": "Enter transfer notes (optional)",
        }),
    )

    def __init__(self, *args, business=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None or user is None:
            raise ValueError("Business and user are required.")

        self.business = business
        self.user = user

        if self.is_bound:
            selected_product_id = self.data.get(
                self.add_prefix("product")
            )

            self.fields["product"].queryset = Product.objects.filter(
                business=business,
                is_active=True,
                pk=selected_product_id,
            )

            self.fields["variant"].queryset = ProductVariant.objects.filter(
                business=business,
                product_id=selected_product_id,
                is_active=True,
            ).order_by("name")

        active_warehouses = get_user_warehouses(user).order_by("name")

        self.fields["source_warehouse"].queryset = active_warehouses
        self.fields["destination_warehouse"].queryset = active_warehouses

    def clean(self):
        cleaned_data = super().clean()

        product = cleaned_data.get("product")
        variant = cleaned_data.get("variant")
        source = cleaned_data.get("source_warehouse")
        destination = cleaned_data.get("destination_warehouse")

        if source and destination and source.pk == destination.pk:
            self.add_error(
                "destination_warehouse",
                "Source and destination warehouses must be different."
            )

        if product and product.business_id != self.business.id:
            raise forms.ValidationError("Invalid product.")

        if product:
            has_variants = ProductVariant.objects.filter(
                business=self.business,
                product=product,
                is_active=True,
            ).exists()

            if has_variants and not variant:
                self.add_error(
                    "variant",
                    "Please select a product variant."
                )

        if variant and product and variant.product_id != product.id:
            self.add_error(
                "variant",
                "Selected variant does not belong to this product."
            )

        return cleaned_data

