
from django.urls import path,reverse_lazy
from django.contrib.auth import views as auth_views
from . import views
from .forms import VerifiedEmailAuthenticationForm

app_name = 'accounts'

urlpatterns = [
    path('register/', views.register, name='register'),

    path('profile/', views.profile, name='profile'),

    path(
    'login/',
    views.SecureLoginView.as_view(),
    name='login'    
    ),

    path('logout/', views.logout_view, name='logout'),

    path(
        'verification-sent/',
        views.verification_sent,
        name='verification_sent'
    ),

    path(
        'verify-email/<uidb64>/<token>/',
        views.verify_email,
        name='verify_email'
    ),
    # Password reset
path(
    'password-reset/',
    auth_views.PasswordResetView.as_view(
        template_name='accounts/password_reset.html',
        email_template_name='accounts/password_reset_email.txt',
        subject_template_name='accounts/password_reset_subject.txt',
        success_url=reverse_lazy('accounts:password_reset_done'),
    ),
    name='password_reset',
),

path(
    'password-reset/done/',
    auth_views.PasswordResetDoneView.as_view(
        template_name='accounts/password_reset_done.html',
    ),
    name='password_reset_done',
),

path(
    'reset/<uidb64>/<token>/',
    auth_views.PasswordResetConfirmView.as_view(
        template_name='accounts/password_reset_confirm.html',
        success_url=reverse_lazy('accounts:password_reset_complete'),
    ),
    name='password_reset_confirm',
),

path(
    'reset/done/',
    auth_views.PasswordResetCompleteView.as_view(
        template_name='accounts/password_reset_complete.html',
    ),
    name='password_reset_complete',
),
# Team Management
path(
    'team/',
    views.team_list,
    name='team_list',
),

path(
    'team/create/',
    views.team_user_create,
    name='team_user_create',
),

path(
    'team/<int:user_id>/edit/',
    views.team_user_edit,
    name='team_user_edit',
),
path(
    'team/<int:user_id>/toggle-status/',
    views.team_user_toggle_status,
    name='team_user_toggle_status',
),
]

