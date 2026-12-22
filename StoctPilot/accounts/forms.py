
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.contrib.auth.forms import AuthenticationForm
from businesses.models import Business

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