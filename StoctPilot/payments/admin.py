
from django.contrib import admin
from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'business',
        'sale',
        'purchase',
        'amount',
        'payment_method',
        'status',
        'payment_date',
    )

    search_fields = (
        'transaction_reference',
        'sale__invoice_number',
        'purchase__purchase_number',
    )

    list_filter = (
        'payment_method',
        'status',
        'payment_date',
    )

    readonly_fields = ('created_at',)
