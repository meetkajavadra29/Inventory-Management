
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.contrib.auth.forms import AuthenticationForm
from businesses.models import Business
from inventory.models import Warehouse, WarehouseAssignment
from core.permissions import get_user_warehouses




User = get_user_model()


class RegistrationForm(forms.Form):

    # Business information
    business_name = forms.CharField(
        max_length=150,
        label="Business Name"
    )

    business_email = forms.EmailField(
        label="Business Email"
    )

    business_phone = forms.CharField(
        max_length=15,
        label="Business Phone"
    )

    address = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3}),
        label="Business Address"
    )

    gst_number = forms.CharField(
        max_length=20,
        required=False,
        label="GST Number"
    )

    # User information
    first_name = forms.CharField(
        max_length=150,
        label="First Name"
    )

    last_name = forms.CharField(
        max_length=150,
        label="Last Name"
    )

    username = forms.CharField(
        max_length=150,
        label="Username"
    )

    email = forms.EmailField(
        label="Email Address"
    )

    phone = forms.CharField(
        max_length=15,
        label="Phone Number"
    )

    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput
    )

    password2 = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput
    )

    accepted_terms = forms.BooleanField(
        required=True,
        label="I accept the Terms and Conditions",
        error_messages={
            'required': 'You must accept the Terms and Conditions.'
        }
    )

    # Form styling
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():

            label = str(field.label or name.replace('_', ' '))

            if name == 'address':
                field.widget.attrs.update({
                    'class': 'form-control',
                    'placeholder': 'Enter business address'
                })

            elif name == 'password1':
                field.widget.attrs.update({
                    'class': 'form-control password-input',
                    'placeholder': 'Enter password',
                    'autocomplete': 'new-password'
                })

            elif name == 'password2':
                field.widget.attrs.update({
                    'class': 'form-control password-input',
                    'placeholder': 'Confirm password',
                    'autocomplete': 'new-password'
                })

            elif name == 'accepted_terms':
                field.widget.attrs.update({
                    'class': 'form-check-input'
                })

            else:
                field.widget.attrs.update({
                    'class': 'form-control',
                    'placeholder': f'Enter {label.lower()}'
                })

        self.fields['phone'].widget.attrs['type'] = 'tel'
        self.fields['business_phone'].widget.attrs['type'] = 'tel'

    # Username validation
    def clean_username(self):
        username = (self.cleaned_data.get('username') or '').strip()

        if not username:
            raise ValidationError("Username is required.")

        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("This username is already taken.")

        return username

    # User email validation
    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()

        if not email:
            raise ValidationError("Email address is required.")

        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("This email is already registered.")

        return email

    # Business email validation
    def clean_business_email(self):
        email = (
            self.cleaned_data.get('business_email') or ''
        ).strip().lower()

        if not email:
            raise ValidationError("Business email is required.")

        return email

    # Password validation
    def clean(self):
        cleaned_data = super().clean()

        password1 = cleaned_data.get('password1')
        password2 = cleaned_data.get('password2')

        if password1 and password2:

            if password1 != password2:
                self.add_error(
                    'password2',
                    "Passwords do not match."
                )

            else:
                user = User(
                    username=cleaned_data.get('username', ''),
                    email=cleaned_data.get('email', ''),
                    first_name=cleaned_data.get('first_name', ''),
                    last_name=cleaned_data.get('last_name', '')
                )

                try:
                    validate_password(password1, user=user)

                except ValidationError as error:
                    self.add_error('password1', error)

        return cleaned_data



class VerifiedEmailAuthenticationForm(AuthenticationForm):

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)

        if not user.email_verified:
            raise ValidationError(
                "Please verify your email address before logging in."
            )


class PersonalProfileForm(forms.ModelForm):

    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "phone",
        ]

        labels = {
            "first_name": "First Name",
            "last_name": "Last Name",
            "phone": "Phone Number",
        }

        widgets = {
            "first_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter first name",
            }),
            "last_name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter last name",
            }),
            "phone": forms.TextInput(attrs={
                "class": "form-control",
                "type": "tel",
                "placeholder": "Enter phone number",
            }),
        }


class BusinessProfileForm(forms.ModelForm):

    class Meta:
        model = Business
        fields = [
            "name",
            "email",
            "phone",
            "address",
            "gst_number",
        ]

        labels = {
            "name": "Business Name",
            "email": "Business Email",
            "phone": "Business Phone",
            "address": "Business Address",
            "gst_number": "GST Number",
        }

        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
            }),
            "email": forms.EmailInput(attrs={
                "class": "form-control",
            }),
            "phone": forms.TextInput(attrs={
                "class": "form-control",
                "type": "tel",
            }),
            "address": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
            }),
            "gst_number": forms.TextInput(attrs={
                "class": "form-control",
            }),
        }



class TeamUserForm(forms.ModelForm):
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "autocomplete": "new-password",
        }),
    )
    password2 = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "autocomplete": "new-password",
        }),
    )

    warehouses = forms.ModelMultipleChoiceField(
        queryset=Warehouse.objects.none(),
        required=True,
        widget=forms.CheckboxSelectMultiple,
        label="Assigned Warehouses",
    )

    class Meta:
        model = User
        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "phone",
            "role",
            "manager",
        ]

    def __init__(self, *args, actor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor = actor

        self.fields["warehouses"].queryset = Warehouse.objects.none()
        self.fields["manager"].queryset = User.objects.none()
        self.fields["manager"].required = False

        if actor and actor.business_id:
            if actor.role == User.Role.ADMIN:
                self.fields["role"].choices = [
                    (User.Role.MANAGER, "Manager"),
                    (User.Role.STAFF, "User"),
                ]

                self.fields["manager"].queryset = User.objects.filter(
                    business=actor.business,
                    role=User.Role.MANAGER,
                    is_active=True,
                )

                self.fields["warehouses"].queryset = Warehouse.objects.filter(
                    business=actor.business,
                    is_active=True,
                )

            elif actor.role == User.Role.MANAGER:
                self.fields["role"].choices = [
                    (User.Role.STAFF, "User"),
                ]
                self.fields["manager"].queryset = User.objects.filter(
                    pk=actor.pk,
                    business=actor.business,
                    role=User.Role.MANAGER,
                    is_active=True,
                )

                self.fields["role"].initial = User.Role.STAFF
                self.fields["role"].disabled = True

                self.fields["manager"].initial = actor
                self.fields["manager"].disabled = True

                self.fields["warehouses"].queryset = get_user_warehouses(actor)

    def clean(self):
        cleaned_data = super().clean()

        if not self.actor:
            raise ValidationError("User permission context is missing.")

        self.instance.business = self.actor.business

        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if password1 and password2:
            if password1 != password2:
                self.add_error("password2", "Passwords do not match.")
            else:
                candidate = User(
                    username=cleaned_data.get("username", ""),
                    email=cleaned_data.get("email", ""),
                )
                try:
                    validate_password(password1, user=candidate)
                except ValidationError as error:
                    self.add_error("password1", error)

        role = cleaned_data.get("role")
        manager = cleaned_data.get("manager")
        warehouses = cleaned_data.get("warehouses")

        if self.actor.role == User.Role.MANAGER:
            manager = self.actor
            cleaned_data["manager"] = manager

        if role == User.Role.STAFF and not manager:
            self.add_error("manager", "Please select a manager for this user.")

        if manager and manager.business_id != self.actor.business_id:
            self.add_error("manager", "Manager must belong to your business.")

        if manager and manager.role != User.Role.MANAGER:
            self.add_error("manager", "Selected account must be a manager.")

        if manager and warehouses:
            manager_warehouse_ids = set(
                get_user_warehouses(manager).values_list("id", flat=True)
            )

            for warehouse in warehouses:
                if warehouse.id not in manager_warehouse_ids:
                    self.add_error(
                        "warehouses",
                        "Users can only be assigned to their manager's warehouses.",
                    )
                    break

        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)

        user.business = self.actor.business

        if user.role == User.Role.STAFF:
            user.manager = self.cleaned_data.get("manager")
        else:
            user.manager = None

        user.set_password(self.cleaned_data["password1"])
        user.email_verified = True
        user.is_active = True
        user.full_clean()
        if commit:
            user.save()

            for warehouse in self.cleaned_data["warehouses"]:
                WarehouseAssignment.objects.create(
                    user=user,
                    warehouse=warehouse,
                    assigned_by=self.actor,
                )

        return user


class TeamUserEditForm(forms.ModelForm):

    password1 = forms.CharField(
        label="New Password (optional)",
        required=False,
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "autocomplete": "new-password",
            "placeholder": "Leave blank to keep current password",
        }),
    )

    password2 = forms.CharField(
        label="Confirm New Password",
        required=False,
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "autocomplete": "new-password",
        }),
    )

    warehouses = forms.ModelMultipleChoiceField(
        queryset=Warehouse.objects.none(),
        required=True,
        widget=forms.CheckboxSelectMultiple,
        label="Assigned Warehouses",
    )

    class Meta:
        model = User
        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "phone",
            "role",
            "manager",
        ]

    def __init__(self, *args, actor=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.actor = actor

        self.fields["manager"].required = False
        self.fields["manager"].queryset = User.objects.none()

        if actor and actor.business_id:

            if actor.role == User.Role.ADMIN:

                self.fields["role"].choices = [
                    (User.Role.MANAGER, "Manager"),
                    (User.Role.STAFF, "User"),
                ]

                self.fields["manager"].queryset = User.objects.filter(
                    business=actor.business,
                    role=User.Role.MANAGER,
                    is_active=True,
                ).exclude(pk=self.instance.pk)

                self.fields["warehouses"].queryset = Warehouse.objects.filter(
                    business=actor.business,
                    is_active=True,
                )

            elif actor.role == User.Role.MANAGER:

                self.fields["role"].choices = [
                    (User.Role.STAFF, "User"),
                ]

                self.fields["role"].disabled = True

                self.fields["manager"].initial = actor
                self.fields["manager"].disabled = True

                self.fields["warehouses"].queryset = get_user_warehouses(actor)

        if self.instance and self.instance.pk:
            self.fields["warehouses"].initial = Warehouse.objects.filter(
                user_assignments__user=self.instance
            )

        # Apply Bootstrap styling.
        for name, field in self.fields.items():
            if name != "warehouses":
                field.widget.attrs.update({
                    "class": "form-control",
                })

    def clean_username(self):
        username = self.cleaned_data.get("username", "").strip()

        if User.objects.filter(
            username__iexact=username
        ).exclude(pk=self.instance.pk).exists():
            raise ValidationError("This username is already taken.")

        return username

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()

        if User.objects.filter(
            email__iexact=email
        ).exclude(pk=self.instance.pk).exists():
            raise ValidationError("This email is already registered.")

        return email

    def clean(self):
        cleaned_data = super().clean()

        if not self.actor:
            raise ValidationError("User permission context is missing.")

        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if password1 or password2:

            if not password1:
                self.add_error(
                    "password1",
                    "Please enter the new password.",
                )

            elif not password2:
                self.add_error(
                    "password2",
                    "Please confirm the new password.",
                )

            elif password1 != password2:
                self.add_error(
                    "password2",
                    "Passwords do not match.",
                )

            else:
                try:
                    validate_password(password1, user=self.instance)
                except ValidationError as error:
                    self.add_error("password1", error)

        role = cleaned_data.get("role")
        manager = cleaned_data.get("manager")
        warehouses = cleaned_data.get("warehouses")

        if self.actor.role == User.Role.MANAGER:
            manager = self.actor
            cleaned_data["manager"] = manager

        if role == User.Role.STAFF and not manager:
            self.add_error(
                "manager",
                "Please select a manager for this user.",
            )

        if manager:
            if manager.business_id != self.actor.business_id:
                self.add_error(
                    "manager",
                    "Manager must belong to your business.",
                )

            elif manager.role != User.Role.MANAGER:
                self.add_error(
                    "manager",
                    "Selected account must be a manager.",
                )

        if manager and warehouses:
            manager_warehouse_ids = set(
                get_user_warehouses(manager).values_list(
                    "id", flat=True
                )
            )

            for warehouse in warehouses:
                if warehouse.id not in manager_warehouse_ids:
                    self.add_error(
                        "warehouses",
                        "Users can only access warehouses assigned to their manager.",
                    )
                    break

        return cleaned_data

    def save(self, commit=True):

        user = super().save(commit=False)

        if user.role == User.Role.STAFF:
            user.manager = self.cleaned_data.get("manager")
        else:
            user.manager = None

        password = self.cleaned_data.get("password1")

        if password:
            user.set_password(password)

        user.full_clean()

        if commit:
            user.save()

            # Replace the existing warehouse assignments.
            WarehouseAssignment.objects.filter(
                user=user
            ).delete()

            for warehouse in self.cleaned_data["warehouses"]:
                WarehouseAssignment.objects.create(
                    user=user,
                    warehouse=warehouse,
                    assigned_by=self.actor,
                )

        return user
