
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):

    list_display = (
        'username',
        'email',
        'business',
        'role',
        'phone',
        'is_staff',
        'is_active',
    )

    list_filter = (
        'role',
        'is_staff',
        'is_active',
        'business',
    )

    search_fields = (
        'username',
        'email',
        'phone',
    )

    fieldsets = UserAdmin.fieldsets + (
        ('Business Information', {
            'fields': ('business', 'role', 'phone')
        }),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Business Information', {
            'fields': ('business', 'role', 'phone')
        }),
    )
