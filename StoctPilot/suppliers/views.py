
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404

from core.permissions import get_user_business
from notifications.activity import log_activity
from .models import Supplier
from .forms import SupplierForm


def get_supplier_audit_values(supplier):
    return {
        "name": supplier.name,
        "email": supplier.email,
        "phone": supplier.phone,
        "gst_number": supplier.gst_number,
        "address": supplier.address,
        "is_active": supplier.is_active,
    }


@login_required
def supplier_list(request):
    business = get_user_business(request.user)

    suppliers = Supplier.objects.filter(business=business)

    search_query = request.GET.get("q", "").strip()[:100]
    if search_query:
        suppliers = suppliers.filter(
            Q(name__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(phone__icontains=search_query) |
            Q(gst_number__icontains=search_query)
        )

    status = request.GET.get("status", "").strip()

    if status == "active":
        suppliers = suppliers.filter(is_active=True)
    elif status == "inactive":
        suppliers = suppliers.filter(is_active=False)
    else:
        status = ""

    paginator = Paginator(suppliers, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "suppliers/supplier_list.html", {
        "page_obj": page_obj,
        "suppliers": page_obj,
        "search_query": search_query,
        "selected_status": status,
    })


@login_required
def supplier_create(request):
    business = get_user_business(request.user)

    if request.method == "POST":
        form = SupplierForm(request.POST, business=business)

        if form.is_valid():
            supplier = form.save(commit=False)
            supplier.business = business
            supplier.save()

            log_activity(
                business=business,
                user=request.user,
                action="SUPPLIER_CREATED",
                table_name="Supplier",
                record_id=supplier.pk,
                description=f"Supplier {supplier.name} created.",
                old_values={},
                new_values=get_supplier_audit_values(supplier),
                object_repr=supplier.name,
            )

            messages.success(request, "Supplier created successfully.")
            return redirect("supplier_list")
    else:
        form = SupplierForm(business=business)

    return render(request, "suppliers/supplier_form.html", {
        "form": form,
        "title": "Add Supplier",
    })


@login_required
def supplier_update(request, pk):
    business = get_user_business(request.user)

    supplier = get_object_or_404(
        Supplier,
        pk=pk,
        business=business,
    )

    if request.method == "POST":
        form = SupplierForm(
            request.POST,
            instance=supplier,
            business=business,
        )

        if form.is_valid():
            old_values = get_supplier_audit_values(supplier)

            supplier = form.save()

            new_values = get_supplier_audit_values(supplier)

            log_activity(
                business=business,
                user=request.user,
                action="SUPPLIER_UPDATED",
                table_name="Supplier",
                record_id=supplier.pk,
                description=f"Supplier {supplier.name} updated.",
                old_values=old_values,
                new_values=new_values,
                object_repr=supplier.name,
            )

            messages.success(request, "Supplier updated successfully.")
            return redirect("supplier_list")
    else:
        form = SupplierForm(
            instance=supplier,
            business=business,
        )

    return render(request, "suppliers/supplier_form.html", {
        "form": form,
        "title": "Edit Supplier",
    })


@login_required
def supplier_toggle_status(request, pk):
    if request.method != "POST":
        return redirect("supplier_list")

    business = get_user_business(request.user)

    supplier = get_object_or_404(
        Supplier,
        pk=pk,
        business=business,
    )

    old_values = get_supplier_audit_values(supplier)

    supplier.is_active = not supplier.is_active
    supplier.save(update_fields=["is_active", "updated_at"])

    new_values = get_supplier_audit_values(supplier)

    log_activity(
        business=business,
        user=request.user,
        action="SUPPLIER_STATUS_CHANGED",
        table_name="Supplier",
        record_id=supplier.pk,
        description=(
            f"Supplier {supplier.name} "
            f"{'activated' if supplier.is_active else 'deactivated'}."
        ),
        old_values=old_values,
        new_values=new_values,
        object_repr=supplier.name,
    )

    if supplier.is_active:
        messages.success(request, "Supplier activated successfully.")
    else:
        messages.success(request, "Supplier deactivated successfully.")

    return redirect("supplier_list")
