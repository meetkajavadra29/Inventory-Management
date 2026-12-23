
from django.contrib import admin
from .models import Warehouse, WarehouseAssignment, Stock, StockMovement


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'name',
        'business',
        'location',
        'is_active',
    )

    search_fields = ('name', 'business__name')
    list_filter = ('business', 'is_active')


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'product',
        'warehouse',
        'quantity',
        'updated_at',
    )

    search_fields = (
        'product__name',
        'product__sku',
        'warehouse__name',
    )

    list_filter = ('warehouse',)

    # Stock is updated through inventory operations.
    readonly_fields = (
        'warehouse',
        'product',
        'quantity',
        'updated_at',
    )

    def has_add_permission(self, request):
        return False


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'product',
        'warehouse',
        'movement_type',
        'quantity',
        'reference_type',
        'created_by',
        'created_at',
    )

    search_fields = (
        'product__name',
        'product__sku',
        'notes',
    )

    list_filter = (
        'movement_type',
        'reference_type',
        'created_at',
    )

    readonly_fields = (
        'business',
        'warehouse',
        'product',
        'movement_type',
        'quantity',
        'reference_type',
        'reference_id',
        'notes',
        'created_by',
        'created_at',
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(WarehouseAssignment)
class WarehouseAssignmentAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "user",
        "warehouse",
        "assigned_by",
        "created_at",
    )

    search_fields = (
        "user__username",
        "warehouse__name",
    )

    list_filter = (
        "warehouse",
        "created_at",
    )

    readonly_fields = ("created_at",)
