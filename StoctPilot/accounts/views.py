import logging
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.views.decorators.http import require_POST
from django.contrib.auth.views import LoginView
from django.db.models import Sum
from django.utils import timezone
from datetime import timedelta
from axes.models import AccessAttempt
from businesses.models import Business
from .forms import (
    RegistrationForm,
    VerifiedEmailAuthenticationForm,
    PersonalProfileForm,
    BusinessProfileForm,
    TeamUserForm,
    TeamUserEditForm,
)
from django.core.exceptions import PermissionDenied
from core.permissions import can_manage_user
from inventory.models import WarehouseAssignment

class SecureLoginView(LoginView):
    template_name = 'accounts/login.html'
    authentication_form = VerifiedEmailAuthenticationForm
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        if self.request.method != 'POST':
            return context

        if not context.get('form').errors:
            return context

        username = self.request.POST.get('username', '').strip()

        user_exists = User.objects.filter(
            username__iexact=username
        ).exists()

        context['user_exists'] = user_exists

        if user_exists:
            attempt = AccessAttempt.objects.filter(
                username=username,
                ip_address=self.request.META.get('REMOTE_ADDR')
            ).order_by('-attempt_time').first()

            if attempt:
                context['attempts_remaining'] = max(
                    settings.AXES_FAILURE_LIMIT -
                    attempt.failures_since_start,
                    0
                )

        return context

logger = logging.getLogger(__name__)
User = get_user_model()


def register(request):

    if request.user.is_authenticated:
        return redirect('core:home')

    if request.method == 'POST':
        form = RegistrationForm(request.POST)

        if form.is_valid():
            data = form.cleaned_data

            try:
                with transaction.atomic():

                    business = Business.objects.create(
                        name=data['business_name'],
                        email=data['business_email'],
                        phone=data['business_phone'],
                        address=data['address'],
                        gst_number=data.get('gst_number') or ''
                    )

                    user = User.objects.create_user(
                        username=data['username'],
                        email=data['email'],
                        password=data['password1'],
                        first_name=data['first_name'],
                        last_name=data['last_name'],
                        phone=data['phone'],
                        business=business,
                        role=User.Role.ADMIN,
                        is_active=False,
                        email_verified=False,
                        is_staff=False
                    )

                # Create verification link
                uid = urlsafe_base64_encode(force_bytes(user.pk))

                token = default_token_generator.make_token(user)

                verification_url = request.build_absolute_uri(
                    f'/accounts/verify-email/{uid}/{token}/'
                )

                email_body = render_to_string(
                    'accounts/email_verification.txt',
                    {
                        'user': user,
                        'verification_url': verification_url,
                    }
                )

                send_mail(
                    subject='Verify your StockPilot email address',
                    message=email_body,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False,
                )

                messages.success(
                    request,
                    'Registration successful! Check your email for the verification link.'
                )

                return redirect('accounts:verification_sent')

            except Exception:
                logger.exception('StockPilot registration failed.')

                messages.error(
                    request,
                    'We could not complete registration. Please try again.'
                )

    else:
        form = RegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


def verification_sent(request):
    return render(request, 'accounts/verification_sent.html')


def verify_email(request, uidb64, token):

    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)

    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):

        if not user.email_verified:
            user.email_verified = True
            user.is_active = True
            user.save(update_fields=['email_verified', 'is_active'])

        messages.success(
            request,
            'Your email has been verified. You can now log in.'
        )

        return redirect('accounts:login')

    return render(request, 'accounts/verification_invalid.html')


@login_required
def profile(request):
    business = request.user.business

    can_edit_business = (
        request.user.role == User.Role.ADMIN
        and business is not None
    )

    if request.method == "POST":

        # Update personal information
        if "save_personal" in request.POST:

            personal_form = PersonalProfileForm(
                request.POST,
                instance=request.user,
            )

            business_form = (
                BusinessProfileForm(instance=business)
                if can_edit_business else None
            )

            if personal_form.is_valid():
                personal_form.save()

                messages.success(
                    request,
                    "Personal information updated successfully.",
                )

                return redirect("accounts:profile")

        # Update business information
        elif "save_business" in request.POST:

            personal_form = PersonalProfileForm(
                instance=request.user,
            )

            if can_edit_business:
                business_form = BusinessProfileForm(
                    request.POST,
                    instance=business,
                )

                if business_form.is_valid():
                    business_form.save()

                    messages.success(
                        request,
                        "Business information updated successfully.",
                    )

                    return redirect("accounts:profile")

            else:
                business_form = None

                messages.error(
                    request,
                    "You do not have permission to edit business information.",
                )

        else:
            personal_form = PersonalProfileForm(
                instance=request.user,
            )

            business_form = (
                BusinessProfileForm(instance=business)
                if can_edit_business else None
            )

    else:
        personal_form = PersonalProfileForm(
            instance=request.user,
        )

        business_form = (
            BusinessProfileForm(instance=business)
            if can_edit_business else None
        )

    context = {
        "personal_form": personal_form,
        "business_form": business_form,
        "business": business,
        "can_edit_business": can_edit_business,
    }

    return render(
        request,
        "accounts/profile.html",
        context,
    )

@require_POST
def logout_view(request):
    logout(request)
    return redirect('core:home')


@login_required
def team_list(request):
    if request.user.role not in [User.Role.ADMIN, User.Role.MANAGER]:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied

    users = User.objects.filter(
        business=request.user.business
    ).exclude(pk=request.user.pk)

    if request.user.role == User.Role.MANAGER:
        users = users.filter(
            role=User.Role.STAFF,
            manager=request.user,
        )

    users = users.select_related(
        "manager"
    ).order_by("role", "username")

    return render(
        request,
        "accounts/team_list.html",
        {"team_users": users},
    )



@login_required
def team_user_create(request):
    if request.user.role not in [User.Role.ADMIN, User.Role.MANAGER]:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied

    if request.method == "POST":
        form = TeamUserForm(
            request.POST,
            actor=request.user,
        )

        if form.is_valid():
            try:
                with transaction.atomic():
                    user = form.save()

                messages.success(
                    request,
                    f"User '{user.username}' created successfully.",
                )
                return redirect("accounts:team_list")

            except Exception:
                logger.exception("Team user creation failed.")
                messages.error(
                    request,
                    "Could not create the user. Please check the submitted information.",
                )
    else:
        form = TeamUserForm(actor=request.user)

    manager_warehouse_map = {}

    if request.user.role == User.Role.ADMIN:
        assignments = WarehouseAssignment.objects.filter(
            user__role=User.Role.MANAGER,
            warehouse__business=request.user.business,
            warehouse__is_active=True,
        ).values_list("user_id", "warehouse_id")

        for manager_id, warehouse_id in assignments:
            manager_warehouse_map.setdefault(
                str(manager_id), []
            ).append(warehouse_id)

    return render(
        request,
        "accounts/team_user_form.html",
        {
            "form": form,
            "manager_warehouse_map": manager_warehouse_map,
        },
    )


@login_required
def team_user_edit(request, user_id):

    if request.user.role not in [User.Role.ADMIN, User.Role.MANAGER]:
        raise PermissionDenied

    team_member = get_object_or_404(
        User,
        pk=user_id,
        business=request.user.business,
    )

    if not can_manage_user(request.user, team_member):
        raise PermissionDenied

    if request.method == "POST":
        form = TeamUserEditForm(
            request.POST,
            instance=team_member,
            actor=request.user,
        )

        if form.is_valid():
            try:
                with transaction.atomic():
                    user = form.save()

                messages.success(
                    request,
                    f"Team member '{user.username}' updated successfully."
                )

                return redirect("accounts:team_list")

            except Exception:
                logger.exception("Team member update failed.")
                messages.error(
                    request,
                    "Could not update the team member. Please try again."
                )

    else:
        form = TeamUserEditForm(
            instance=team_member,
            actor=request.user,
        )

    manager_warehouse_map = {}

    if request.user.role == User.Role.ADMIN:
        assignments = WarehouseAssignment.objects.filter(
            user__role=User.Role.MANAGER,
            warehouse__business=request.user.business,
            warehouse__is_active=True,
        ).values_list("user_id", "warehouse_id")

        for manager_id, warehouse_id in assignments:
            manager_warehouse_map.setdefault(
                str(manager_id), []
            ).append(warehouse_id)

    return render(
        request,
        "accounts/team_user_edit.html",
        {
            "form": form,
            "team_member": team_member,
            "manager_warehouse_map": manager_warehouse_map,
        }
    )

@login_required
@require_POST
def team_user_toggle_status(request, user_id):

    if request.user.role not in [User.Role.ADMIN, User.Role.MANAGER]:
        raise PermissionDenied

    team_member = get_object_or_404(
        User,
        pk=user_id,
        business=request.user.business,
    )

    if not can_manage_user(request.user, team_member):
        raise PermissionDenied

    team_member.is_active = not team_member.is_active
    team_member.save(update_fields=["is_active"])

    if team_member.is_active:
        messages.success(
            request,
            f"'{team_member.username}' has been activated successfully."
        )
    else:
        messages.success(
            request,
            f"'{team_member.username}' has been deactivated successfully."
        )

    return redirect("accounts:team_list")