
from django.contrib import admin
from .models import Business, BusinessSettings


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'name',
        'email',
        'phone',
        'gst_number',
        'created_at',
    )

    search_fields = (
        'name',
        'email',
        'phone',
        'gst_number',
    )

    list_filter = ('created_at',)


@admin.register(BusinessSettings)
class BusinessSettingsAdmin(admin.ModelAdmin):

    list_display = (
        'business',
        'currency',
        'tax_enabled',
        'default_tax_rate',
        'low_stock_alert',
    )

    search_fields = ('business__name',)
    list_filter = ('tax_enabled', 'low_stock_alert')
