
from django.contrib import admin
from .models import Purchase, PurchaseItem


class PurchaseItemInline(admin.TabularInline):
    model = PurchaseItem
    extra = 0


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):

    list_display = (
        'purchase_number',
        'supplier',
        'warehouse',
        'total_amount',
        'status',
        'purchase_date',
    )

    search_fields = (
        'purchase_number',
        'supplier__name',
    )

    list_filter = (
        'status',
        'purchase_date',
    )

    readonly_fields = (
        'created_at',
        'updated_at',
        'received_at',
    )

    inlines = [PurchaseItemInline]


@admin.register(PurchaseItem)
class PurchaseItemAdmin(admin.ModelAdmin):

    list_display = (
        'purchase',
        'product',
        'quantity',
        'received_quantity',
        'unit_price',
        'subtotal',
    )

    search_fields = (
        'purchase__purchase_number',
        'product__name',
    )
