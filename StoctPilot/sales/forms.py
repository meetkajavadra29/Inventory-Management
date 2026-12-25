
from django import forms
from django.forms import formset_factory
from sales.models import Sale, SaleItem
from customers.models import Customer
from inventory.models import Warehouse
from products.models import Product, ProductVariant
from sales.models import Sale, SaleItem, SalesReturnItem
from core.permissions import get_user_warehouses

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

    def __init__(self, *args, business=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None or user is None:
            raise ValueError("Business and user are required.")

        self.business = business

        self.fields["warehouse"].queryset = (
            get_user_warehouses(user)
            .filter(
                business=business,
                is_active=True,
            )
            .order_by("name")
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



class SalesReturnForm(forms.Form):

    sale = forms.ModelChoiceField(
        queryset=Sale.objects.none(),
        widget=forms.Select(attrs={
            "class": "form-select select2-invoice",
        }),
        empty_label="Select original invoice",
    )

    reason = forms.CharField(
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "rows": 3,
            "placeholder": "Reason for returning items",
        }),
    )

    def __init__(self, *args, business=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None or user is None:
            raise ValueError("Business and user are required.")

        self.business = business

        accessible_warehouses = get_user_warehouses(
            user,
            active_only=False,
        )

        self.fields["sale"].queryset = Sale.objects.filter(
            business=business,
            warehouse__in=accessible_warehouses,
            status__in=[
                Sale.Status.CONFIRMED,
                Sale.Status.COMPLETED,
            ],
        ).order_by("-sale_date")



class SalesReturnItemForm(forms.Form):

    sale_item = forms.ModelChoiceField(
        queryset=SaleItem.objects.none(),
        widget=forms.HiddenInput(),
    )

    requested_quantity = forms.IntegerField(
        min_value=1,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "min": "1",
            "placeholder": "Return quantity",
        }),
    )

    def __init__(self, *args, sale=None, **kwargs):
        super().__init__(*args, **kwargs)

        if sale is None:
            raise ValueError("Original sale is required.")

        self.sale = sale

        self.fields["sale_item"].queryset = (
            SaleItem.objects.filter(
                sale=sale,
            ).select_related(
                "product",
                "variant",
            )
        )

        self.fields["requested_quantity"].widget.attrs["max"] = 999999

SaleItemFormSet = formset_factory(
    SaleItemForm,
    extra=1,
    min_num=1,
    validate_min=True,
    max_num=50,
    validate_max=True,
)


SalesReturnItemFormSet = formset_factory(
    SalesReturnItemForm,
    extra=0,
    min_num=1,
    validate_min=True,
    max_num=50,
    validate_max=True,
)


class SalesReturnApprovalItemForm(forms.Form):

    return_item = forms.ModelChoiceField(
        queryset=SalesReturnItem.objects.none(),
        widget=forms.HiddenInput(),
    )

    approved_quantity = forms.IntegerField(
        min_value=0,
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "min": "0",
            "placeholder": "Approved quantity",
        }),
    )

    def __init__(self, *args, sales_return=None, **kwargs):
        super().__init__(*args, **kwargs)

        if sales_return is None:
            raise ValueError("Sales return is required.")

        self.sales_return = sales_return

        self.fields["return_item"].queryset = (
            SalesReturnItem.objects.filter(
                sales_return=sales_return,
            ).select_related(
                "sale_item",
                "sale_item__product",
                "sale_item__variant",
            )
        )

    def clean(self):
        cleaned_data = super().clean()

        return_item = cleaned_data.get("return_item")
        approved_quantity = cleaned_data.get("approved_quantity")

        if return_item and approved_quantity is not None:
            if approved_quantity > return_item.requested_quantity:
                self.add_error(
                    "approved_quantity",
                    "Approved quantity cannot exceed requested quantity.",
                )

        return cleaned_data


SalesReturnApprovalItemFormSet = formset_factory(
    SalesReturnApprovalItemForm,
    extra=0,
    min_num=1,
    validate_min=True,
    max_num=50,
    validate_max=True,
)
