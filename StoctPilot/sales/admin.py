
from django.contrib import admin
from .models import Sale, SaleItem


class SaleItemInline(admin.TabularInline):
    model = SaleItem
    extra = 0


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):

    list_display = (
        'invoice_number',
        'customer',
        'warehouse',
        'total_amount',
        'status',
        'sale_date',
    )

    search_fields = (
        'invoice_number',
        'customer__name',
    )

    list_filter = (
        'status',
        'sale_date',
    )

    readonly_fields = (
        'created_at',
        'updated_at',
    )

    inlines = [SaleItemInline]


@admin.register(SaleItem)
class SaleItemAdmin(admin.ModelAdmin):

    list_display = (
        'sale',
        'product',
        'quantity',
        'unit_price',
        'discount',
        'subtotal',
    )

    search_fields = (
        'sale__invoice_number',
        'product__name',
    )
