
from django import forms
from django.forms import formset_factory
from core.permissions import get_user_warehouses
from suppliers.models import Supplier
from inventory.models import Warehouse
from products.models import Product, ProductVariant


class PurchaseForm(forms.Form):

    supplier = forms.ModelChoiceField(
        queryset=Supplier.objects.none(),
        widget=forms.Select(attrs={
            "class": "form-select",
        })
    )

    warehouse = forms.ModelChoiceField(
        queryset=Warehouse.objects.none(),
        widget=forms.Select(attrs={
            "class": "form-select",
        })
    )

    purchase_date = forms.DateTimeField(
        widget=forms.DateTimeInput(attrs={
            "class": "form-control",
            "type": "datetime-local",
        }),
        input_formats=["%Y-%m-%dT%H:%M"],
    )

    discount = forms.DecimalField(
        required=False,
        min_value=0,
        initial=0,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "step": "0.01",
            "placeholder": "Enter discount",
        })
    )

    def __init__(self, *args, business=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None or user is None:
            raise ValueError("Business and user are required.")

        self.business = business

        self.fields["supplier"].queryset = Supplier.objects.filter(
            business=business,
            is_active=True,
        )

        self.fields["warehouse"].queryset = (
            get_user_warehouses(user)
            .filter(business=business)
            .order_by("name")
        )

class PurchaseItemForm(forms.Form):

    product = forms.ModelChoiceField(
        queryset=Product.objects.none(),
        widget=forms.Select(attrs={
            "class": "form-select js-product-search",
            "data-ajax-url": "/products/ajax/product-search/",
            "data-placeholder": "Search by product name, SKU or barcode",
        })
    )

    variant = forms.ModelChoiceField(
        queryset=ProductVariant.objects.none(),
        required=False,
        widget=forms.Select(attrs={
            "class": "form-select js-variant-select",
            "data-placeholder": "Select variant",
        })
    )

    quantity = forms.IntegerField(
        min_value=1,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "min": "1",
        })
    )

    unit_price = forms.DecimalField(
        min_value=0,
        max_digits=12,
        decimal_places=2,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "step": "0.01",
            "min": "0",
        })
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
            "min": "0",
            "max": "100",
        })
    )

    def __init__(self, *args, business=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None:
            raise ValueError("Business is required.")

        self.business = business

        self.fields["product"].queryset = Product.objects.filter(
            business=business,
            is_active=True,
        )

        self.fields["variant"].queryset = ProductVariant.objects.filter(
            business=business,
            is_active=True,
        ).select_related("product")

    def clean(self):
        cleaned_data = super().clean()

        product = cleaned_data.get("product")
        variant = cleaned_data.get("variant")

        if product and variant:
            if variant.product_id != product.id:
                self.add_error(
                    "variant",
                    "This variant does not belong to the selected product."
                )

        elif product:
            has_variants = ProductVariant.objects.filter(
                product=product,
                business=self.business,
                is_active=True,
            ).exists()

            if has_variants:
                self.add_error(
                    "variant",
                    "Please select a variant for this product."
                )

        return cleaned_data


PurchaseItemFormSet = formset_factory(
    PurchaseItemForm,
    extra=1,
    min_num=1,
    validate_min=True,
    max_num=50,
    validate_max=True,
)


class PurchaseReceiveItemForm(forms.Form):

    quantity_to_receive = forms.IntegerField(
        min_value=0,
        initial=0,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "min": "0",
        })
    )

    def clean_quantity_to_receive(self):
        quantity = self.cleaned_data["quantity_to_receive"]
        remaining = self.initial.get("remaining_quantity", 0)

        if quantity > remaining:
            raise forms.ValidationError(
                f"Only {remaining} units are remaining to receive."
            )

        return quantity


PurchaseReceiveItemFormSet = formset_factory(
    PurchaseReceiveItemForm,
    extra=0,
    min_num=1,
    validate_min=True,
)
