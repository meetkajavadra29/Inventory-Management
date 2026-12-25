
from decimal import Decimal, ROUND_HALF_UP

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.permissions import get_user_business, get_user_warehouses
from .models import Purchase, PurchaseItem
from .forms import (
    PurchaseForm,
    PurchaseItemFormSet,
    PurchaseReceiveItemFormSet,
)
from inventory.models import Stock, StockMovement
from notifications.activity import log_activity


def money(value):
    return Decimal(value).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def get_accessible_purchases(user, business):
    """
    Return purchases belonging to warehouses accessible by the user.
    Admin sees all business warehouses.
    Manager and Staff see assigned warehouses only.
    """
    warehouses = get_user_warehouses(
        user,
        active_only=False,
    )

    return Purchase.objects.filter(
        business=business,
        warehouse__in=warehouses,
    )


def get_accessible_purchase(user, business, pk, lock=False):
    """
    Fetch a purchase only if the user can access its warehouse.
    """
    purchases = get_accessible_purchases(user, business)

    if lock:
        purchases = purchases.select_for_update()

    return get_object_or_404(
        purchases.select_related("warehouse", "supplier"),
        pk=pk,
    )


@login_required
def purchase_create(request):
    business = get_user_business(request.user)

    if request.user.role not in ["ADMIN", "MANAGER"]:
        raise PermissionDenied(
            "You do not have permission to create purchases."
        )

    if request.method == "POST":
        purchase_form = PurchaseForm(
            request.POST,
            business=business,
            user=request.user,
        )

        item_formset = PurchaseItemFormSet(
            request.POST,
            form_kwargs={"business": business},
        )

        if purchase_form.is_valid() and item_formset.is_valid():

            items_data = [
                form.cleaned_data
                for form in item_formset.forms
                if form.cleaned_data
                and not form.cleaned_data.get("DELETE", False)
            ]

            item_keys = [
                (
                    item["product"].pk,
                    item["variant"].pk if item.get("variant") else None,
                )
                for item in items_data
            ]

            if len(item_keys) != len(set(item_keys)):
                messages.error(
                    request,
                    "Please add each product only once in a purchase order.",
                )

            else:
                subtotal = Decimal("0.00")
                tax_amount = Decimal("0.00")
                calculated_items = []

                for item in items_data:
                    quantity = item["quantity"]
                    unit_price = item["unit_price"]
                    tax_rate = item.get("tax_rate") or Decimal("0")

                    item_subtotal = money(unit_price * quantity)

                    item_tax = money(
                        item_subtotal * tax_rate / Decimal("100")
                    )

                    subtotal += item_subtotal
                    tax_amount += item_tax

                    calculated_items.append({
                        "product": item["product"],
                        "variant": item.get("variant"),
                        "quantity": quantity,
                        "unit_price": unit_price,
                        "subtotal": item_subtotal,
                        "tax_amount": item_tax,
                    })

                subtotal = money(subtotal)
                tax_amount = money(tax_amount)

                discount = money(
                    purchase_form.cleaned_data.get("discount")
                    or Decimal("0")
                )

                if discount > subtotal + tax_amount:
                    purchase_form.add_error(
                        "discount",
                        "Discount cannot exceed the subtotal plus tax.",
                    )

                else:
                    total_amount = money(
                        subtotal + tax_amount - discount
                    )

                    with transaction.atomic():

                        last_purchase = (
                            Purchase.objects
                            .select_for_update()
                            .filter(business=business)
                            .order_by("-id")
                            .first()
                        )

                        next_number = (
                            last_purchase.id + 1
                            if last_purchase else 1
                        )

                        purchase_number = (
                            f"PO-{timezone.now():%Y%m%d}-{next_number:05d}"
                        )

                        purchase = Purchase.objects.create(
                            business=business,
                            supplier=purchase_form.cleaned_data["supplier"],
                            warehouse=purchase_form.cleaned_data["warehouse"],
                            purchase_number=purchase_number,
                            subtotal=subtotal,
                            tax_amount=tax_amount,
                            discount=discount,
                            total_amount=total_amount,
                            status=Purchase.Status.DRAFT,
                            purchase_date=purchase_form.cleaned_data[
                                "purchase_date"
                            ],
                            created_by=request.user,
                        )

                        PurchaseItem.objects.bulk_create([
                            PurchaseItem(
                                purchase=purchase,
                                product=item["product"],
                                variant=item["variant"],
                                quantity=item["quantity"],
                                unit_price=item["unit_price"],
                                subtotal=item["subtotal"],
                                tax_amount=item["tax_amount"],
                            )
                            for item in calculated_items
                        ])

                        log_activity(
                            business=business,
                            user=request.user,
                            action="PURCHASE_CREATED",
                            table_name="Purchase",
                            record_id=purchase.pk,
                            description=(
                                f"Purchase {purchase.purchase_number} created. "
                                f"Total amount: ₹{purchase.total_amount}."
                            ),
                            old_values={},
                            new_values={
                                "purchase_number": purchase.purchase_number,
                                "supplier": str(purchase.supplier),
                                "warehouse": str(purchase.warehouse),
                                "subtotal": str(purchase.subtotal),
                                "tax_amount": str(purchase.tax_amount),
                                "discount": str(purchase.discount),
                                "total_amount": str(purchase.total_amount),
                                "status": purchase.status,
                                "item_count": len(calculated_items),
                            },
                            object_repr=purchase.purchase_number,
                        )

                    messages.success(
                        request,
                        f"Purchase order {purchase_number} created successfully.",
                    )

                    return redirect("purchase_list")

    else:
        purchase_form = PurchaseForm(
            business=business,
            user=request.user,
        )

        item_formset = PurchaseItemFormSet(
            form_kwargs={"business": business},
        )

    return render(request, "purchases/purchase_form.html", {
        "purchase_form": purchase_form,
        "item_formset": item_formset,
    })


@login_required
def purchase_list(request):
    business = get_user_business(request.user)

    purchases = get_accessible_purchases(
        request.user,
        business,
    ).select_related(
        "supplier",
        "warehouse",
        "created_by",
    )

    search_query = request.GET.get("q", "").strip()[:100]

    if search_query:
        purchases = purchases.filter(
            Q(purchase_number__icontains=search_query)
            | Q(supplier__name__icontains=search_query)
        )

    status = request.GET.get("status", "").strip()

    valid_statuses = [
        choice[0] for choice in Purchase.Status.choices
    ]

    if status in valid_statuses:
        purchases = purchases.filter(status=status)
    else:
        status = ""

    paginator = Paginator(purchases, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "purchases/purchase_list.html", {
        "purchases": page_obj,
        "page_obj": page_obj,
        "search_query": search_query,
        "selected_status": status,
        "status_choices": Purchase.Status.choices,
    })


@login_required
def purchase_detail(request, pk):
    business = get_user_business(request.user)

    purchase = get_object_or_404(
        get_accessible_purchases(request.user, business)
        .select_related(
            "supplier",
            "warehouse",
            "created_by",
        )
        .prefetch_related(
            "items__product",
            "items__variant",
        ),
        pk=pk,
    )

    return render(
        request,
        "purchases/purchase_detail.html",
        {
            "purchase": purchase,
            "items": purchase.items.all(),
        },
    )


@login_required
@require_POST
def purchase_mark_ordered(request, pk):
    business = get_user_business(request.user)

    if request.user.role not in ["ADMIN", "MANAGER"]:
        raise PermissionDenied(
            "You do not have permission to mark purchases as ordered."
        )

    with transaction.atomic():
        purchase = get_accessible_purchase(
            request.user,
            business,
            pk,
            lock=True,
        )

        if purchase.status != Purchase.Status.DRAFT:
            messages.error(
                request,
                "Only draft purchases can be marked as ordered.",
            )
        else:
            previous_status = purchase.status
            purchase.status = Purchase.Status.ORDERED

            purchase.save(
                update_fields=["status", "updated_at"]
            )

            log_activity(
                business=business,
                user=request.user,
                action="PURCHASE_MARKED_ORDERED",
                table_name="Purchase",
                record_id=purchase.pk,
                description=(
                    f"Purchase {purchase.purchase_number} marked as ordered."
                ),
                old_values={"status": previous_status},
                new_values={"status": purchase.status},
                object_repr=purchase.purchase_number,
            )

            messages.success(
                request,
                f"Purchase {purchase.purchase_number} marked as ordered.",
            )

    return redirect("purchase_detail", pk=pk)


@login_required
def purchase_receive(request, pk):
    business = get_user_business(request.user)

    if request.user.role not in ["ADMIN", "MANAGER"]:
        raise PermissionDenied(
            "You do not have permission to receive purchases."
        )

    with transaction.atomic():
        purchase = get_accessible_purchase(
            request.user,
            business,
            pk,
            lock=True,
        )

        if purchase.status not in [
            Purchase.Status.ORDERED,
            Purchase.Status.PARTIALLY_RECEIVED,
        ]:
            messages.error(
                request,
                "Only ordered or partially received purchases can be received.",
            )
            return redirect("purchase_detail", pk=pk)

        items = list(
            purchase.items.select_related(
                "product",
                "variant",
            ).order_by("id")
        )

        initial_data = [
            {
                "remaining_quantity": (
                    item.quantity - item.received_quantity
                ),
            }
            for item in items
        ]

        if request.method == "POST":
            formset = PurchaseReceiveItemFormSet(
                request.POST,
                initial=initial_data,
            )

            if formset.is_valid():

                receiving_data = []

                for item, form in zip(items, formset.forms):
                    quantity = form.cleaned_data["quantity_to_receive"]

                    if quantity > 0:
                        receiving_data.append((item, quantity))

                if not receiving_data:
                    messages.error(
                        request,
                        "Enter at least one quantity to receive.",
                    )

                else:
                    for item, quantity in receiving_data:

                        stock, created = Stock.objects.get_or_create(
                            warehouse=purchase.warehouse,
                            product=item.product,
                            variant=item.variant,
                            defaults={"quantity": 0},
                        )

                        stock = Stock.objects.select_for_update().get(
                            pk=stock.pk
                        )

                        stock_before = stock.quantity
                        stock.quantity += quantity

                        stock.save(
                            update_fields=["quantity", "updated_at"]
                        )

                        item.received_quantity += quantity

                        item.save(
                            update_fields=["received_quantity"]
                        )

                        StockMovement.objects.create(
                            business=business,
                            warehouse=purchase.warehouse,
                            product=item.product,
                            variant=item.variant,
                            movement_type=StockMovement.MovementType.IN,
                            quantity=quantity,
                            stock_before=stock_before,
                            stock_after=stock.quantity,
                            reference_type=(
                                StockMovement.ReferenceType.PURCHASE
                            ),
                            reference_id=purchase.id,
                            notes=(
                                f"Received against purchase "
                                f"{purchase.purchase_number}"
                            ),
                            created_by=request.user,
                        )

                    previous_status = purchase.status

                    all_received = all(
                        item.received_quantity == item.quantity
                        for item in items
                    )

                    if all_received:
                        purchase.status = Purchase.Status.RECEIVED
                        purchase.received_at = timezone.now()
                    else:
                        purchase.status = (
                            Purchase.Status.PARTIALLY_RECEIVED
                        )

                    purchase.save(
                        update_fields=[
                            "status",
                            "received_at",
                            "updated_at",
                        ]
                    )

                    log_activity(
                        business=business,
                        user=request.user,
                        action=(
                            "PURCHASE_RECEIVED"
                            if all_received
                            else "PURCHASE_PARTIALLY_RECEIVED"
                        ),
                        table_name="Purchase",
                        record_id=purchase.pk,
                        description=(
                            f"Purchase {purchase.purchase_number}: "
                            f"{sum(q for _, q in receiving_data)} units received "
                            f"at {purchase.warehouse.name}. "
                            f"Status changed from {previous_status} "
                            f"to {purchase.status}."
                        ),
                        old_values={
                            "status": previous_status,
                        },
                        new_values={
                            "status": purchase.status,
                            "received_quantity_this_operation": sum(
                                q for _, q in receiving_data
                            ),
                        },
                        object_repr=(
                            f"{purchase.purchase_number} - "
                            f"{purchase.warehouse.name}"
                        ),
                    )

                    messages.success(
                        request,
                        "Purchase products received and warehouse stock updated successfully.",
                    )

                    return redirect("purchase_detail", pk=pk)

        else:
            formset = PurchaseReceiveItemFormSet(
                initial=initial_data,
            )

    receiving_rows = []

    for item, form in zip(items, formset.forms):
        receiving_rows.append({
            "item": item,
            "form": form,
            "remaining": item.quantity - item.received_quantity,
        })

    return render(
        request,
        "purchases/purchase_receive.html",
        {
            "purchase": purchase,
            "receiving_rows": receiving_rows,
            "formset": formset,
        },
    )


@login_required
@require_POST
def purchase_cancel(request, pk):
    business = get_user_business(request.user)

    if request.user.role not in ["ADMIN", "MANAGER"]:
        raise PermissionDenied(
            "You do not have permission to cancel purchases."
        )

    with transaction.atomic():
        purchase = get_accessible_purchase(
            request.user,
            business,
            pk,
            lock=True,
        )

        if purchase.status not in [
            Purchase.Status.DRAFT,
            Purchase.Status.ORDERED,
        ]:
            messages.error(
                request,
                "Only draft or ordered purchases can be cancelled.",
            )
        else:
            previous_status = purchase.status
            purchase.status = Purchase.Status.CANCELLED

            purchase.save(
                update_fields=["status", "updated_at"]
            )

            log_activity(
                business=business,
                user=request.user,
                action="PURCHASE_CANCELLED",
                table_name="Purchase",
                record_id=purchase.pk,
                description=(
                    f"Purchase {purchase.purchase_number} cancelled."
                ),
                old_values={"status": previous_status},
                new_values={"status": purchase.status},
                object_repr=purchase.purchase_number,
            )

            messages.success(
                request,
                f"Purchase {purchase.purchase_number} cancelled successfully.",
            )

    return redirect("purchase_detail", pk=pk)
