
from django import forms
from django.db.models import Q

from .models import Supplier


class SupplierForm(forms.ModelForm):

    def __init__(self, *args, business=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None:
            raise ValueError("Business is required.")

        self.business = business

    class Meta:
        model = Supplier
        fields = [
            "name",
            "email",
            "phone",
            "address",
            "gst_number",
            "is_active",
        ]

        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter supplier name",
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
                "placeholder": "Enter supplier address",
            }),
            "gst_number": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter GST number",
            }),
            "is_active": forms.CheckboxInput(attrs={
                "class": "form-check-input",
            }),
        }

    def clean_name(self):
        name = self.cleaned_data["name"].strip()

        existing = Supplier.objects.filter(
            business=self.business,
            name__iexact=name,
        )

        if self.instance.pk:
            existing = existing.exclude(pk=self.instance.pk)

        if existing.exists():
            raise forms.ValidationError(
                "A supplier with this name already exists."
            )

        return name

    def clean_gst_number(self):
        gst_number = self.cleaned_data["gst_number"].strip().upper()

        if gst_number:
            existing = Supplier.objects.filter(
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
        supplier = super().save(commit=False)
        supplier.business = self.business

        if commit:
            supplier.save()

        return supplier
