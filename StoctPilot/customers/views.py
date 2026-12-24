
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q, Sum, Count
from django.shortcuts import render, redirect, get_object_or_404

from core.permissions import get_user_business
from notifications.activity import log_activity

from .models import Customer
from .forms import CustomerForm
from sales.models import Sale, SaleItem

def get_customer_audit_values(customer):
    return {
        "name": customer.name,
        "email": customer.email,
        "phone": customer.phone,
        "address": customer.address,
        "gst_number": customer.gst_number,
    }


@login_required
def customer_list(request):
    business = get_user_business(request.user)

    customers = Customer.objects.filter(
        business=business
    ).annotate(
        total_sales=Count("sales"),
        sales_value=Sum("sales__total_amount"),
    )

    search_query = request.GET.get("q", "").strip()[:100]

    if search_query:
        customers = customers.filter(
            Q(name__icontains=search_query)
            | Q(email__icontains=search_query)
            | Q(phone__icontains=search_query)
            | Q(gst_number__icontains=search_query)
        )

    paginator = Paginator(customers, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "customers/customer_list.html", {
        "page_obj": page_obj,
        "customers": page_obj,
        "search_query": search_query,
    })


@login_required
def customer_create(request):
    business = get_user_business(request.user)

    if request.method == "POST":
        form = CustomerForm(request.POST, business=business)

        if form.is_valid():
            customer = form.save()

            log_activity(
                business=business,
                user=request.user,
                action="CUSTOMER_CREATED",
                table_name="Customer",
                record_id=customer.pk,
                description=f"Customer {customer.name} created.",
                old_values={},
                new_values=get_customer_audit_values(customer),
                object_repr=customer.name,
            )

            messages.success(
                request,
                "Customer created successfully."
            )
            return redirect("customers:customer_list")

    else:
        form = CustomerForm(business=business)

    return render(request, "customers/customer_form.html", {
        "form": form,
        "title": "Add Customer",
    })



@login_required
def customer_update(request, pk):
    business = get_user_business(request.user)

    customer = get_object_or_404(
        Customer,
        pk=pk,
        business=business,
    )

    if request.method == "POST":

        # Capture original values BEFORE ModelForm validation.
        old_values = get_customer_audit_values(customer)

        form = CustomerForm(
            request.POST,
            instance=customer,
            business=business,
        )

        if form.is_valid():
            customer = form.save()

            new_values = get_customer_audit_values(customer)

            log_activity(
                business=business,
                user=request.user,
                action="CUSTOMER_UPDATED",
                table_name="Customer",
                record_id=customer.pk,
                description=f"Customer {customer.name} updated.",
                old_values=old_values,
                new_values=new_values,
                object_repr=customer.name,
            )

            messages.success(
                request,
                "Customer updated successfully."
            )

            return redirect(
                "customers:customer_detail",
                pk=customer.pk,
            )

    else:
        form = CustomerForm(
            instance=customer,
            business=business,
        )

    return render(request, "customers/customer_form.html", {
        "form": form,
        "title": "Edit Customer",
        "customer": customer,
    })




@login_required
def customer_detail(request, pk):
    business = get_user_business(request.user)

    customer = get_object_or_404(
        Customer,
        pk=pk,
        business=business,
    )

    successful_statuses = [
        Sale.Status.CONFIRMED,
        Sale.Status.COMPLETED,
    ]

    # Successful invoice history for this customer and business.
    sales = Sale.objects.filter(
        customer=customer,
        business=business,
        status__in=successful_statuses,
    ).order_by("-sale_date", "-created_at")

    # Overall purchase summary.
    summary = sales.aggregate(
        total_sales=Count("id"),
        total_amount=Sum("total_amount"),
    )

    # Date of the most recent successful purchase.
    last_purchase_date = sales.values_list(
        "sale_date",
        flat=True,
    ).first()

    # Product and variant-wise purchase history.
    purchase_items = SaleItem.objects.filter(
        sale__customer=customer,
        sale__business=business,
        sale__status__in=successful_statuses,
    ).values(
        "product__name",
        "variant__name",
    ).annotate(
        total_quantity=Sum("quantity"),
        purchase_value=Sum("subtotal"),
    ).order_by("-purchase_value")

    return render(request, "customers/customer_detail.html", {
        "customer": customer,
        "sales": sales,
        "summary": summary,
        "last_purchase_date": last_purchase_date,
        "purchase_items": purchase_items,
    })


@login_required
def customer_delete(request, pk):
    if request.method != "POST":
        return redirect("customers:customer_list")

    business = get_user_business(request.user)

    customer = get_object_or_404(
        Customer,
        pk=pk,
        business=business,
    )

    old_values = get_customer_audit_values(customer)
    customer_name = customer.name
    customer_id = customer.pk

    customer.delete()

    log_activity(
        business=business,
        user=request.user,
        action="CUSTOMER_DELETED",
        table_name="Customer",
        record_id=customer_id,
        description=(
            f"Customer {customer_name} deleted. "
            "Historical sales have been preserved."
        ),
        old_values=old_values,
        new_values={},
        object_repr=customer_name,
    )

    messages.success(
        request,
        "Customer deleted successfully. Historical sales were preserved."
    )

    return redirect("customers:customer_list")
 