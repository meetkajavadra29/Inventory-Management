
from decimal import Decimal
from uuid import uuid4

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import render, redirect
from django.utils import timezone

from core.permissions import get_user_business
from customers.models import Customer
from .models import Sale, SaleItem
from .forms import SaleForm, SaleItemFormSet


@login_required
def sale_list(request):
    business = get_user_business(request.user)

    sales = Sale.objects.filter(
        business=business
    ).select_related("customer", "warehouse")

    search = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()

    if search:
        sales = sales.filter(
            Q(invoice_number__icontains=search)
            | Q(customer__name__icontains=search)
            | Q(customer__phone__icontains=search)
        )

    if status:
        sales = sales.filter(status=status)

    paginator = Paginator(sales, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "page_obj": page_obj,
        "search": search,
        "selected_status": status,
        "status_choices": Sale.Status.choices,
    }

    return render(request, "sales/sale_list.html", context)


@login_required
def sale_create(request):
    business = get_user_business(request.user)

    if request.method == "POST":
        sale_form = SaleForm(
            request.POST,
            business=business,
        )

        item_formset = SaleItemFormSet(
            request.POST,
            prefix="form",
            form_kwargs={"business": business},
        )

        if sale_form.is_valid() and item_formset.is_valid():

            with transaction.atomic():

                customer_phone = sale_form.cleaned_data[
                    "customer_phone"
                ]

                customer, created = Customer.objects.get_or_create(
                    business=business,
                    phone=customer_phone,
                    defaults={
                        "name": sale_form.cleaned_data["customer_name"],
                        "email": sale_form.cleaned_data["customer_email"],
                        "address": sale_form.cleaned_data["customer_address"],
                    },
                )

                if not created:
                    customer.name = sale_form.cleaned_data["customer_name"]
                    customer.email = (
                        sale_form.cleaned_data["customer_email"]
                        or customer.email
                    )
                    customer.address = (
                        sale_form.cleaned_data["customer_address"]
                        or customer.address
                    )
                    customer.save()

                warehouse = sale_form.cleaned_data["warehouse"]

                invoice_number = (
                    f"SALE-{timezone.now():%Y%m%d}-"
                    f"{uuid4().hex[:8].upper()}"
                )

                sale = Sale.objects.create(
                    business=business,
                    customer=customer,
                    warehouse=warehouse,
                    invoice_number=invoice_number,
                    sale_date=sale_form.cleaned_data["sale_date"],
                    discount=sale_form.cleaned_data["discount"] or Decimal("0"),
                    created_by=request.user,
                    status=Sale.Status.DRAFT,
                )

                subtotal = Decimal("0")
                total_tax = Decimal("0")

                for item_form in item_formset:
                    if not item_form.cleaned_data:
                        continue

                    product = item_form.cleaned_data["product"]
                    quantity = item_form.cleaned_data["quantity"]
                    unit_price = item_form.cleaned_data["unit_price"]
                    tax_rate = item_form.cleaned_data["tax_rate"] or Decimal("0")

                    line_subtotal = unit_price * quantity
                    line_tax = (
                        line_subtotal * tax_rate / Decimal("100")
                    ).quantize(Decimal("0.01"))

                    SaleItem.objects.create(
                        sale=sale,
                        product=product,
                        quantity=quantity,
                        unit_price=unit_price,
                        discount=Decimal("0"),
                        tax_amount=line_tax,
                        subtotal=line_subtotal,
                    )

                    subtotal += line_subtotal
                    total_tax += line_tax

                if sale.discount > subtotal + total_tax:
                    sale_form.add_error(
                        "discount",
                        "Discount cannot exceed the sale total.",
                    )
                    transaction.set_rollback(True)

                else:
                    sale.subtotal = subtotal
                    sale.tax_amount = total_tax
                    sale.total_amount = (
                        subtotal + total_tax - sale.discount
                    )
                    sale.save()

                    messages.success(
                        request,
                        f"Sale {sale.invoice_number} created successfully.",
                    )

                    return redirect("sale_list")

    else:
        sale_form = SaleForm(business=business)

        item_formset = SaleItemFormSet(
            prefix="form",
            form_kwargs={"business": business},
        )

    context = {
        "sale_form": sale_form,
        "item_formset": item_formset,
    }

    return render(request, "sales/sale_form.html", context)
