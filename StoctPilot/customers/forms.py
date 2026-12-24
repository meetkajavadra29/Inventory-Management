
from django import forms

from .models import Customer


class CustomerForm(forms.ModelForm):

    def __init__(self, *args, business=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None:
            raise ValueError("Business is required.")

        self.business = business

    class Meta:
        model = Customer
        fields = [
            "name",
            "email",
            "phone",
            "address",
            "gst_number",
        ]

        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter customer name",
            }),
            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "Enter email address",
            }),
            "phone": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter phone number",
            }),
            "address": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Enter customer address",
            }),
            "gst_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter GST number",
            }),
        }

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()

        existing = Customer.objects.filter(
            business=self.business,
            phone=phone,
        )

        if self.instance.pk:
            existing = existing.exclude(pk=self.instance.pk)

        if existing.exists():
            raise forms.ValidationError(
                "A customer with this phone number already exists."
            )

        return phone

    def clean_gst_number(self):
        gst_number = self.cleaned_data["gst_number"].strip().upper()

        if gst_number:
            existing = Customer.objects.filter(
                business=self.business,
                gst_number__iexact=gst_number,
            )

            if self.instance.pk:
                existing = existing.exclude(pk=self.instance.pk)

            if existing.exists():
                raise forms.ValidationError(
                    "This GST number is already registered."
                )

        return gst_number

    def save(self, commit=True):
        customer = super().save(commit=False)
        customer.business = self.business

        if commit:
            customer.save()

        return customer
