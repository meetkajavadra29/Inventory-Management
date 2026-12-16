
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import F, Q, Case, When, Value,CharField
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from core.permissions import get_user_business
from .models import Warehouse,Stock,StockMovement
from .forms import WarehouseForm, StockMovementForm,StockAdjustmentForm,WarehouseTransferForm
from django.contrib import messages
from django.db import transaction
from django.core.exceptions import ValidationError


@login_required
def warehouse_list(request):
    business = get_user_business(request.user)

    warehouses = Warehouse.objects.filter(
        business=business
    )

    # Search by warehouse name or location
    search_query = request.GET.get("q", "").strip()[:100]

    if search_query:
        warehouses = warehouses.filter(
            Q(name__icontains=search_query) |
            Q(location__icontains=search_query)
        )

    # Active / inactive filter
    status = request.GET.get("status", "").strip()

    if status == "active":
        warehouses = warehouses.filter(is_active=True)
    elif status == "inactive":
        warehouses = warehouses.filter(is_active=False)
    else:
        status = ""

    warehouses = warehouses.order_by("name")

    # Pagination
    paginator = Paginator(warehouses, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = request.GET.copy()
    query_params.pop("page", None)

    context = {
        "warehouses": page_obj,
        "page_obj": page_obj,
        "search_query": search_query,
        "selected_status": status,
        "query_string": query_params.urlencode(),
    }

    return render(
        request,
        "inventory/warehouse_list.html",
        context
    )


@login_required
def warehouse_create(request):
    business = get_user_business(request.user)

    if request.method == "POST":
        form = WarehouseForm(
            request.POST,
            business=business
        )

        if form.is_valid():
            form.save()
            return redirect("inventory:warehouse_list")

    else:
        form = WarehouseForm(business=business)

    return render(
        request,
        "inventory/warehouse_form.html",
        {
            "form": form,
            "title": "Add Warehouse",
        }
    )


@login_required
def warehouse_update(request, pk):
    business = get_user_business(request.user)

    warehouse = get_object_or_404(
        Warehouse,
        pk=pk,
        business=business
    )

    if request.method == "POST":
        form = WarehouseForm(
            request.POST,
            instance=warehouse,
            business=business
        )

        if form.is_valid():
            form.save()
            return redirect("inventory:warehouse_list")

    else:
        form = WarehouseForm(
            instance=warehouse,
            business=business
        )

    return render(
        request,
        "inventory/warehouse_form.html",
        {
            "form": form,
            "title": "Edit Warehouse",
            "warehouse": warehouse,
        }
    )


@login_required
@require_POST
def warehouse_toggle_status(request, pk):
    business = get_user_business(request.user)

    warehouse = get_object_or_404(
        Warehouse,
        pk=pk,
        business=business
    )

    warehouse.is_active = not warehouse.is_active
    warehouse.save(update_fields=["is_active"])

    return redirect("inventory:warehouse_list")

@login_required
def stock_overview(request):
    business = get_user_business(request.user)

    stocks = Stock.objects.filter(
        warehouse__business=business,
        product__business=business,
    ).select_related(
        "warehouse",
        "product",
    )

    # Search product name, SKU or barcode
    search_query = request.GET.get("q", "").strip()[:100]

    if search_query:
        stocks = stocks.filter(
            Q(product__name__icontains=search_query) |
            Q(product__sku__icontains=search_query) |
            Q(product__barcode__icontains=search_query)
        )

    # Filter by warehouse
    warehouse_id = request.GET.get("warehouse", "").strip()

    warehouses = Warehouse.objects.filter(
        business=business
    ).order_by("name")

    if warehouse_id.isdigit():
        stocks = stocks.filter(warehouse_id=int(warehouse_id))
    else:
        warehouse_id = ""

    # Filter by stock status
    status = request.GET.get("status", "").strip()

    if status == "out":
        stocks = stocks.filter(quantity=0)

    elif status == "low":
        stocks = stocks.filter(
            quantity__gt=0,
            quantity__lte=F("product__minimum_stock")
        )

    elif status == "in":
        stocks = stocks.filter(
            quantity__gt=F("product__minimum_stock")
        )

    else:
        status = ""

    # Calculate stock status for display
    stocks = stocks.annotate(
        stock_status=Case(
            When(quantity=0, then=Value("Out of Stock")),
            When(
                quantity__lte=F("product__minimum_stock"),
                then=Value("Low Stock")
            ),
            default=Value("In Stock"),
            output_field=CharField(),
        )
    ).order_by("product__name", "warehouse__name")

    context = {
        "stocks": stocks,
        "warehouses": warehouses,
        "search_query": search_query,
        "selected_warehouse": warehouse_id,
        "selected_status": status,
    }

    return render(
        request,
        "inventory/stock_overview.html",
        context
    )

@login_required
def stock_movement_create(request):

    business = get_user_business(request.user)

    if request.method == "POST":
        form = StockMovementForm(
            request.POST,
            business=business,
        )

        if form.is_valid():

            product = form.cleaned_data["product"]
            warehouse = form.cleaned_data["warehouse"]
            movement_type = form.cleaned_data["movement_type"]
            quantity = form.cleaned_data["quantity"]
            notes = form.cleaned_data["notes"]

            try:
                with transaction.atomic():

                    stock, created = Stock.objects.get_or_create(
                        warehouse=warehouse,
                        product=product,
                        defaults={"quantity": 0},
                    )

                    stock = Stock.objects.select_for_update().get(pk=stock.pk)

                    # Record quantity before movement
                    stock_before = stock.quantity

                    if movement_type == StockMovement.MovementType.IN:
                        stock.quantity += quantity

                    elif movement_type == StockMovement.MovementType.OUT:
                        if stock.quantity < quantity:
                            raise ValidationError(
                                f"Insufficient stock. Available quantity: {stock.quantity}"
                            )

                        stock.quantity -= quantity

                    # Record quantity after movement
                    stock_after = stock.quantity

                    stock.save(update_fields=["quantity", "updated_at"])

                    movement = form.save(commit=False)
                    movement.business = business
                    movement.created_by = request.user
                    movement.stock_before = stock_before
                    movement.stock_after = stock_after
                    movement.save()

                messages.success(
                    request,
                    "Stock movement recorded successfully."
                )

                return redirect("inventory:stock_overview")

            except ValidationError as error:
                form.add_error(None, error)

    else:
        form = StockMovementForm(business=business)

    return render(
        request,
        "inventory/stock_movement_form.html",
        {
            "form": form,
            "title": "Stock In / Stock Out",
        },
    )


@login_required
def stock_movement_history(request):
    business = get_user_business(request.user)

    movements = StockMovement.objects.filter(
        business=business
    ).select_related(
        "product",
        "warehouse",
        "created_by",
    )

    # Search by product name, SKU or barcode
    search_query = request.GET.get("q", "").strip()[:100]

    if search_query:
        movements = movements.filter(
            Q(product__name__icontains=search_query) |
            Q(product__sku__icontains=search_query) |
            Q(product__barcode__icontains=search_query)
        )

    # Filter by warehouse
    warehouse_id = request.GET.get("warehouse", "").strip()

    warehouses = Warehouse.objects.filter(
        business=business
    ).order_by("name")

    if warehouse_id.isdigit():
        movements = movements.filter(
            warehouse_id=int(warehouse_id)
        )
    else:
        warehouse_id = ""

    # Filter by movement type
    movement_type = request.GET.get("type", "").strip()

    valid_types = [
        StockMovement.MovementType.IN,
        StockMovement.MovementType.OUT,
    ]

    if movement_type in valid_types:
        movements = movements.filter(
            movement_type=movement_type
        )
    else:
        movement_type = ""

    # Newest transactions first
    movements = movements.order_by("-created_at")

    # Pagination: 15 records per page
    paginator = Paginator(movements, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    # Preserve filters when changing pages
    query_params = request.GET.copy()
    query_params.pop("page", None)

    context = {
        "movements": page_obj,
        "page_obj": page_obj,
        "warehouses": warehouses,
        "search_query": search_query,
        "selected_warehouse": warehouse_id,
        "selected_type": movement_type,
        "query_string": query_params.urlencode(),
    }

    return render(
        request,
        "inventory/stock_movement_history.html",
        context,
    )


@login_required
def stock_adjustment_create(request):

    business = get_user_business(request.user)

    if request.method == "POST":
        form = StockAdjustmentForm(
            request.POST,
            business=business,
        )

        if form.is_valid():

            product = form.cleaned_data["product"]
            warehouse = form.cleaned_data["warehouse"]
            actual_quantity = form.cleaned_data["actual_quantity"]
            reason = form.cleaned_data["reason"].strip()

            try:
                with transaction.atomic():

                    stock, created = Stock.objects.get_or_create(
                        warehouse=warehouse,
                        product=product,
                        defaults={"quantity": 0},
                    )

                    stock = Stock.objects.select_for_update().get(
                        pk=stock.pk
                    )

                    stock_before = stock.quantity

                    difference = actual_quantity - stock_before

                    if difference == 0:
                        form.add_error(
                            "actual_quantity",
                            "Physical quantity matches system stock. No adjustment is needed."
                        )
                        raise ValidationError("No adjustment required.")

                    if difference > 0:
                        movement_type = StockMovement.MovementType.ADJUSTMENT_IN
                    else:
                        movement_type = StockMovement.MovementType.ADJUSTMENT_OUT

                    stock.quantity = actual_quantity
                    stock_after = stock.quantity

                    stock.save(update_fields=["quantity", "updated_at"])

                    StockMovement.objects.create(
                        business=business,
                        warehouse=warehouse,
                        product=product,
                        movement_type=movement_type,
                        quantity=abs(difference),
                        stock_before=stock_before,
                        stock_after=stock_after,
                        reference_type=StockMovement.ReferenceType.ADJUSTMENT,
                        notes=reason,
                        created_by=request.user,
                    )

                messages.success(
                    request,
                    f"Stock adjusted successfully. New quantity: {stock_after}"
                )

                return redirect("inventory:stock_overview")

            except ValidationError as error:
                if not form.errors:
                    form.add_error(None, error)

    else:
        form = StockAdjustmentForm(business=business)

    return render(
        request,
        "inventory/stock_adjustment_form.html",
        {
            "form": form,
            "title": "Stock Adjustment",
        },
    )


@login_required
def warehouse_transfer_create(request):

    business = get_user_business(request.user)

    if request.method == "POST":
        form = WarehouseTransferForm(
            request.POST,
            business=business,
        )

        if form.is_valid():

            product = form.cleaned_data["product"]
            source = form.cleaned_data["source_warehouse"]
            destination = form.cleaned_data["destination_warehouse"]
            quantity = form.cleaned_data["quantity"]
            notes = form.cleaned_data["notes"].strip()

            try:
                with transaction.atomic():

                    source_stock = Stock.objects.select_for_update().filter(
                        warehouse=source,
                        product=product,
                    ).first()

                    if not source_stock:
                        raise ValidationError(
                            "No stock record exists in the source warehouse."
                        )

                    if source_stock.quantity < quantity:
                        raise ValidationError(
                            f"Insufficient stock. Available quantity: {source_stock.quantity}"
                        )

                    destination_stock, created = Stock.objects.get_or_create(
                        warehouse=destination,
                        product=product,
                        defaults={"quantity": 0},
                    )

                    destination_stock = Stock.objects.select_for_update().get(
                        pk=destination_stock.pk
                    )

                    source_before = source_stock.quantity
                    destination_before = destination_stock.quantity

                    source_stock.quantity -= quantity
                    destination_stock.quantity += quantity

                    source_after = source_stock.quantity
                    destination_after = destination_stock.quantity

                    source_stock.save(
                        update_fields=["quantity", "updated_at"]
                    )

                    destination_stock.save(
                        update_fields=["quantity", "updated_at"]
                    )

                    # Record both movements with a shared transfer reference.
                    transfer_reference = StockMovement.objects.create(
                        business=business,
                        warehouse=source,
                        product=product,
                        movement_type=StockMovement.MovementType.OUT,
                        quantity=quantity,
                        stock_before=source_before,
                        stock_after=source_after,
                        reference_type=StockMovement.ReferenceType.TRANSFER,
                        notes=notes,
                        created_by=request.user,
                    )

                    StockMovement.objects.create(
                        business=business,
                        warehouse=destination,
                        product=product,
                        movement_type=StockMovement.MovementType.IN,
                        quantity=quantity,
                        stock_before=destination_before,
                        stock_after=destination_after,
                        reference_type=StockMovement.ReferenceType.TRANSFER,
                        reference_id=transfer_reference.id,
                        notes=notes,
                        created_by=request.user,
                    )

                    # Link the source movement to itself as well.
                    transfer_reference.reference_id = transfer_reference.id
                    transfer_reference.save(update_fields=["reference_id"])

                messages.success(
                    request,
                    "Warehouse transfer completed successfully."
                )

                return redirect("inventory:stock_overview")

            except ValidationError as error:
                form.add_error(None, error)

    else:
        form = WarehouseTransferForm(business=business)

    return render(
        request,
        "inventory/warehouse_transfer_form.html",
        {
            "form": form,
            "title": "Warehouse Transfer",
        },
    )
