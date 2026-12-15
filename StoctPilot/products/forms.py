
from django import forms
from .models import Product, Category,ProductVariant


class CategoryForm(forms.ModelForm):

    class Meta:
        model = Category
        fields = ["name"]

    def __init__(self, *args, business=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None:
            raise ValueError("Business is required.")

        self.business = business

    def clean_name(self):
        name = self.cleaned_data["name"].strip()

        existing = Category.objects.filter(
            business=self.business,
            parent__isnull=True,
            name__iexact=name
        )

        if self.instance.pk:
            existing = existing.exclude(pk=self.instance.pk)

        if existing.exists():
            raise forms.ValidationError(
                "This category already exists."
            )

        return name


class SubcategoryForm(forms.ModelForm):

    class Meta:
        model = Category
        fields = ["parent", "name"]

    def __init__(self, *args, business=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None:
            raise ValueError("Business is required.")

        self.business = business

        self.fields["parent"].queryset = Category.objects.filter(
            business=business,
            parent__isnull=True,
            is_active=True
        )

        self.fields["parent"].label = "Main Category"

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        parent = self.cleaned_data.get("parent")

        if parent:
            existing = Category.objects.filter(
                business=self.business,
                parent=parent,
                name__iexact=name
            )

            if self.instance.pk:
                existing = existing.exclude(pk=self.instance.pk)

            if existing.exists():
                raise forms.ValidationError(
                    "This subcategory already exists under this category."
                )

        return name

    def clean(self):
        cleaned_data = super().clean()

        parent = cleaned_data.get("parent")

        if not parent:
            self.add_error(
                "parent",
                "Please select a main category."
            )
        elif not parent.is_active:
            self.add_error(
                "parent",
                "You cannot create a subcategory under an inactive category."
            )

        return cleaned_data


class ProductForm(forms.ModelForm):

    class Meta:
        model = Product
        fields = [
            "category",
            "subcategory",
            "name",
            "sku",
            "barcode",
            "description",
            "purchase_price",
            "selling_price",
            "minimum_stock",
            "image",
            "is_active",
        ]

        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "purchase_price": forms.NumberInput(
                attrs={"min": "0", "step": "0.01"}
            ),
            "selling_price": forms.NumberInput(
                attrs={"min": "0", "step": "0.01"}
            ),
            "minimum_stock": forms.NumberInput(
                attrs={"min": "0"}
            ),
        }

    def __init__(self, *args, business=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None:
            raise ValueError("Business is required.")

        self.business = business

        # Only active main categories.
        self.fields["category"].queryset = Category.objects.filter(
            business=business,
            parent__isnull=True,
            is_active=True
        ).order_by("name")

        self.fields["subcategory"].required = False

        selected_category_id = None

        if self.is_bound:
            selected_category_id = self.data.get("category")
        elif self.instance.pk:
            selected_category_id = self.instance.category_id

        # Only active subcategories of the selected active category.
        if selected_category_id:
            self.fields["subcategory"].queryset = Category.objects.filter(
                business=business,
                parent_id=selected_category_id,
                is_active=True,
                parent__is_active=True
            ).order_by("name")
        else:
            self.fields["subcategory"].queryset = Category.objects.none()

    def clean(self):
        cleaned_data = super().clean()

        category = cleaned_data.get("category")
        subcategory = cleaned_data.get("subcategory")

        # Category validation.
        if category:
            if category.business_id != self.business.id:
                self.add_error("category", "Invalid category.")

            elif category.parent_id is not None:
                self.add_error(
                    "category",
                    "Please select a main category."
                )

            elif not category.is_active:
                self.add_error(
                    "category",
                    "This category is inactive."
                )

        # Subcategory validation.
        if subcategory:
            if subcategory.business_id != self.business.id:
                self.add_error("subcategory", "Invalid subcategory.")

            elif not category or subcategory.parent_id != category.id:
                self.add_error(
                    "subcategory",
                    "Select a subcategory belonging to the selected category."
                )

            elif not subcategory.is_active:
                self.add_error(
                    "subcategory",
                    "This subcategory is inactive."
                )

            elif not subcategory.parent.is_active:
                self.add_error(
                    "subcategory",
                    "The main category is inactive."
                )

        return cleaned_data

    def clean_sku(self):
        sku = self.cleaned_data["sku"].strip()

        existing = Product.objects.filter(
            business=self.business,
            sku__iexact=sku
        )

        if self.instance.pk:
            existing = existing.exclude(pk=self.instance.pk)

        if existing.exists():
            raise forms.ValidationError(
                "This SKU already exists in your business."
            )

        return sku


    def clean_image(self):
        image = self.cleaned_data.get("image")

        # No new image selected, or existing image retained.
        if not image or getattr(image, "_committed", False):
            return image

        # Maximum file size: 5 MB.
        max_size = 5 * 1024 * 1024

        if image.size > max_size:
            raise forms.ValidationError(
                "Image size cannot exceed 5 MB."
            )

        # Validate the actual image format, not just its filename.
        allowed_formats = ["JPEG", "PNG", "WEBP"]

        actual_format = getattr(
            getattr(image, "image", None),
            "format",
            None
        )

        if actual_format not in allowed_formats:
            raise forms.ValidationError(
                "Only JPG, JPEG, PNG and WebP images are allowed."
            )

        return image
    
class ProductVariantForm(forms.ModelForm):

    attributes = forms.JSONField(
        required=False,
        initial=dict,
        widget=forms.Textarea(attrs={
            "rows": 4,
            "placeholder": '{\n  "size": "Medium",\n  "color": "Black"\n}'
        })
    )

    class Meta:
        model = ProductVariant

        fields = [
            "product",
            "name",
            "sku",
            "barcode",
            "purchase_price",
            "selling_price",
            "attributes",
            "is_active",
        ]

        widgets = {
            "purchase_price": forms.NumberInput(
                attrs={"min": "0", "step": "0.01"}
            ),
            "selling_price": forms.NumberInput(
                attrs={"min": "0", "step": "0.01"}
            ),
        }

    
    
    def __init__(self, *args, business=None, **kwargs):
        super().__init__(*args, **kwargs)

        if business is None:
            raise ValueError("Business is required.")

        self.business = business

        if self.instance.pk:
            # Editing: retain the original product.
            self.fields["product"].queryset = Product.objects.filter(
                business=business,
                pk=self.instance.product_id
            )

            self.fields["product"].disabled = True

        elif self.is_bound:
            # Creating: validate the selected product.
            selected_product_id = self.data.get(
                self.add_prefix("product")
            )

            self.fields["product"].queryset = Product.objects.filter(
                business=business,
                pk=selected_product_id,
                is_active=True
            )

        else:
            # New form: load no products until AJAX search.
            self.fields["product"].queryset = Product.objects.none()

        self.fields["product"].widget.attrs.update({
            "class": "form-select js-product-search",
            "data-ajax-url": "/products/ajax/product-search/",
            "data-placeholder": "Search by product name, SKU or barcode"
        })


    def clean_sku(self):
        sku = self.cleaned_data["sku"].strip()

        # Check existing variant SKUs in this business.
        existing_variants = ProductVariant.objects.filter(
            business=self.business,
            sku__iexact=sku
        )

        if self.instance.pk:
            existing_variants = existing_variants.exclude(
                pk=self.instance.pk
            )

        if existing_variants.exists():
            raise forms.ValidationError(
                "This SKU is already used by another variant."
            )

        # Check existing normal product SKUs too.
        existing_products = Product.objects.filter(
            business=self.business,
            sku__iexact=sku
        )

        if existing_products.exists():
            raise forms.ValidationError(
                "This SKU is already used by a product."
            )

        return sku

    def clean_attributes(self):
        attributes = self.cleaned_data.get("attributes")

        if attributes is None:
            return {}

        if not isinstance(attributes, dict):
            raise forms.ValidationError(
                "Attributes must be a JSON object."
            )

        return attributes

    def clean(self):
        cleaned_data = super().clean()

        product = cleaned_data.get("product")

        if product:
            if product.business_id != self.business.id:
                self.add_error(
                    "product",
                    "You cannot select a product from another business."
                )

        return cleaned_data

    def save(self, commit=True):
        variant = super().save(commit=False)

        variant.business = self.business

        if commit:
            variant.save()

        return variant
