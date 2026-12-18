
from django import forms
from django.forms import formset_factory

from customers.models import Customer
from inventory.models import Warehouse
from products.models import Product, ProductVariant


class SaleForm(forms.Form):

    customer_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Enter customer name",
        }),
    )

    customer_phone = forms.CharField(
        max_length=20,
        required=True,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Enter customer phone number",
        }),
    )

    customer_email = forms.EmailField(
        required=False,
        widget=forms.EmailInput(attrs={
            "class": "form-control",
            "placeholder": "Email address (optional)",
        }),
    )

    customer_address = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "rows": 2,
            "placeholder": "Address (optional)",
        }),
    )

    warehouse = forms.ModelChoiceField(
        queryset=Warehouse.objects.none(),
        widget=forms.Select(attrs={
            "class": "form-select",
        }),
    )

    sale_date = forms.DateTimeField(
        widget=forms.DateTimeInput(attrs={
            "class": "form-control",
            "type": "datetime-local",
        }),
        input_formats=["%Y-%m-%dT%H:%M"],
    )

    discount = forms.DecimalField(
        required=False,
        initial=0,
        min_value=0,
        max_digits=12,
        decimal_places=2,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "step": "0.01",
            "placeholder": "Enter discount",
        }),
    )

    def __init__(self, *args, business=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None:
            raise ValueError("Business is required.")

        self.business = business

        self.fields["warehouse"].queryset = (
            Warehouse.objects.filter(
                business=business,
                is_active=True,
            ).order_by("name")
        )

    def clean_customer_phone(self):
        phone = self.cleaned_data["customer_phone"].strip()

        if not phone:
            raise forms.ValidationError(
                "Customer phone number is required."
            )

        return phone


class SaleItemForm(forms.Form):

    product = forms.ModelChoiceField(
        queryset=Product.objects.none(),
        widget=forms.Select(attrs={
            "class": "form-select js-product-search",
            "data-ajax-url": "/products/ajax/product-search/",
            "data-placeholder": "Search product by name, SKU or barcode",
        }),
    )

    variant = forms.ModelChoiceField(
        queryset=ProductVariant.objects.none(),
        required=False,
        empty_label="Select variant",
        widget=forms.Select(attrs={
            "class": "form-select js-variant-select",
            "data-placeholder": "Select product variant",
        }),
    )

    quantity = forms.IntegerField(
        min_value=1,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "min": "1",
            "placeholder": "Quantity",
        }),
    )

    unit_price = forms.DecimalField(
        min_value=0,
        max_digits=12,
        decimal_places=2,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "step": "0.01",
            "placeholder": "Selling price",
        }),
    )

    tax_rate = forms.DecimalField(
        required=False,
        initial=0,
        min_value=0,
        max_value=100,
        max_digits=5,
        decimal_places=2,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "step": "0.01",
            "placeholder": "Tax %",
        }),
    )

    def __init__(self, *args, business=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None:
            raise ValueError("Business is required.")

        self.business = business

        self.fields["product"].queryset = Product.objects.filter(
            business=business,
            is_active=True,
        ).order_by("name")

        self.fields["variant"].queryset = ProductVariant.objects.filter(
            business=business,
            is_active=True,
        ).select_related("product").order_by("name")

    def clean(self):
        cleaned_data = super().clean()

        product = cleaned_data.get("product")
        variant = cleaned_data.get("variant")

        if product:
            active_variants = ProductVariant.objects.filter(
                business=self.business,
                product=product,
                is_active=True,
            )

            if active_variants.exists() and not variant:
                self.add_error(
                    "variant",
                    "Please select a variant for this product.",
                )

            if variant and variant.product_id != product.id:
                self.add_error(
                    "variant",
                    "Selected variant does not belong to this product.",
                )

        return cleaned_data


SaleItemFormSet = formset_factory(
    SaleItemForm,
    extra=1,
    min_num=1,
    validate_min=True,
    max_num=50,
    validate_max=True,
)
