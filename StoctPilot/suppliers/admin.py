
from django.contrib import admin
from .models import Supplier


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'name',
        'business',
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

    list_filter = ('business',)
