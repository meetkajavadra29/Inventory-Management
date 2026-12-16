
from django import forms

from .models import Warehouse, StockMovement
from products.models import Product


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


class StockMovementForm(forms.ModelForm):

    class Meta:
        model = StockMovement

        fields = [
            "product",
            "warehouse",
            "movement_type",
            "quantity",
            "notes",
        ]

        widgets = {
            "product": forms.Select(attrs={
                "class": "form-select js-product-search",
                "data-ajax-url": "/products/ajax/product-search/",
                "data-placeholder": "Search by product name, SKU or barcode",
            }),

            "warehouse": forms.Select(attrs={
                "class": "form-select",
            }),

            "movement_type": forms.Select(attrs={
                "class": "form-select",
            }),

            "quantity": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "1",
                "placeholder": "Enter quantity",
            }),

            "notes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Enter notes (optional)",
            }),
        }

    def __init__(self, *args, business=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None:
            raise ValueError("Business is required.")

        self.business = business

        # Load only the selected product during form submission.
        # Product search results are loaded through AJAX.
        if self.is_bound:
            selected_product_id = self.data.get(
                self.add_prefix("product")
            )

            self.fields["product"].queryset = Product.objects.filter(
                business=business,
                is_active=True,
                pk=selected_product_id,
            ).order_by("name")

        else:
            self.fields["product"].queryset = Product.objects.none()

        # Only active warehouses from this business.
        self.fields["warehouse"].queryset = Warehouse.objects.filter(
            business=business,
            is_active=True,
        ).order_by("name")

        # Only allow Stock In and Stock Out.
        self.fields["movement_type"].choices = [
            ("IN", "Stock In"),
            ("OUT", "Stock Out"),
        ]

    def clean(self):
        cleaned_data = super().clean()

        product = cleaned_data.get("product")
        warehouse = cleaned_data.get("warehouse")

        if product and product.business_id != self.business.id:
            raise forms.ValidationError("Invalid product.")

        if warehouse and warehouse.business_id != self.business.id:
            raise forms.ValidationError("Invalid warehouse.")

        return cleaned_data

class StockAdjustmentForm(forms.Form):

    product = forms.ModelChoiceField(
        queryset=Product.objects.none(),
        widget=forms.Select(attrs={
            "class": "form-select js-product-search",
            "data-ajax-url": "/products/ajax/product-search/",
            "data-placeholder": "Search by product name, SKU or barcode",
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

    def __init__(self, *args, business=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None:
            raise ValueError("Business is required.")

        self.business = business

        if self.is_bound:
            selected_product_id = self.data.get(
                self.add_prefix("product")
            )

            self.fields["product"].queryset = Product.objects.filter(
                business=business,
                is_active=True,
                pk=selected_product_id,
            )

        self.fields["warehouse"].queryset = Warehouse.objects.filter(
            business=business,
            is_active=True,
        ).order_by("name")

    def clean(self):
        cleaned_data = super().clean()

        product = cleaned_data.get("product")
        warehouse = cleaned_data.get("warehouse")
        reason = cleaned_data.get("reason")

        if product and product.business_id != self.business.id:
            raise forms.ValidationError("Invalid product.")

        if warehouse and warehouse.business_id != self.business.id:
            raise forms.ValidationError("Invalid warehouse.")

        if reason and not reason.strip():
            self.add_error("reason", "Please enter an adjustment reason.")

        return cleaned_data
