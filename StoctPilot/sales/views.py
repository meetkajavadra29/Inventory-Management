
from decimal import Decimal
from uuid import uuid4
from io import BytesIO
from xml.sax.saxutils import escape

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.permissions import get_user_business, get_user_warehouses
from customers.models import Customer
from inventory.models import Stock, StockMovement
from notifications.activity import log_activity

from .models import (
    Sale,
    SaleItem,
    SalesReturn,
    SalesReturnItem,
)

from .forms import (
    SaleForm,
    SaleItemFormSet,
    SalesReturnForm,
    SalesReturnItemFormSet,
    SalesReturnApprovalItemFormSet,
)

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


# ==========================================================
# ACCESSIBLE SALES AND RETURNS
# ==========================================================

def get_accessible_sales(user, business):
    warehouses = get_user_warehouses(
        user,
        active_only=False,
    )

    return Sale.objects.filter(
        business=business,
        warehouse__in=warehouses,
    )


def get_accessible_sales_return_queryset(user, business):
    warehouses = get_user_warehouses(
        user,
        active_only=False,
    )

    return SalesReturn.objects.filter(
        business=business,
        sale__warehouse__in=warehouses,
    )


# ==========================================================
# SALE LIST
# ==========================================================

@login_required
def sale_list(request):
    business = get_user_business(request.user)

    sales = get_accessible_sales(
        request.user,
        business,
    ).select_related(
        "customer",
        "warehouse",
    )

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


# ==========================================================
# CREATE SALE
# ==========================================================

@login_required
def sale_create(request):
    business = get_user_business(request.user)

    if request.method == "POST":

        sale_form = SaleForm(
            request.POST,
            business=business,
            user=request.user,
        )

        item_formset = SaleItemFormSet(
            request.POST,
            prefix="form",
            form_kwargs={"business": business},
        )

        if sale_form.is_valid() and item_formset.is_valid():

            with transaction.atomic():

                customer_phone = sale_form.cleaned_data["customer_phone"]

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

                if created:
                    log_activity(
                        business=business,
                        user=request.user,
                        action="CUSTOMER_CREATED",
                        table_name="Customer",
                        record_id=customer.pk,
                        description=(
                            f"Customer {customer.name} created through sale."
                        ),
                        old_values={},
                        new_values={
                            "name": customer.name,
                            "phone": customer.phone,
                            "email": customer.email,
                            "address": customer.address,
                            "gst_number": customer.gst_number,
                        },
                        object_repr=str(customer),
                    )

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
                    variant = item_form.cleaned_data.get("variant")
                    quantity = item_form.cleaned_data["quantity"]
                    unit_price = item_form.cleaned_data["unit_price"]

                    tax_rate = (
                        item_form.cleaned_data["tax_rate"]
                        or Decimal("0")
                    )

                    line_subtotal = unit_price * quantity

                    line_tax = (
                        line_subtotal * tax_rate / Decimal("100")
                    ).quantize(Decimal("0.01"))

                    SaleItem.objects.create(
                        sale=sale,
                        product=product,
                        variant=variant,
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

                    log_activity(
                        business=business,
                        user=request.user,
                        action="SALE_CREATED",
                        table_name="Sale",
                        record_id=sale.pk,
                        description=(
                            f"Sale {sale.invoice_number} created "
                            f"for customer {customer.name}. "
                            f"Total amount: ₹{sale.total_amount}"
                        ),
                        old_values={},
                        new_values={
                            "invoice_number": sale.invoice_number,
                            "customer": customer.name,
                            "warehouse": sale.warehouse.name,
                            "subtotal": str(sale.subtotal),
                            "tax_amount": str(sale.tax_amount),
                            "discount": str(sale.discount),
                            "total_amount": str(sale.total_amount),
                            "status": sale.status,
                        },
                        object_repr=(
                            f"{sale.invoice_number} - {customer.name}"
                        ),
                    )

                    messages.success(
                        request,
                        f"Sale {sale.invoice_number} created successfully.",
                    )

                    return redirect("sale_list")

    else:

        sale_form = SaleForm(
            business=business,
            user=request.user,
        )

        item_formset = SaleItemFormSet(
            prefix="form",
            form_kwargs={"business": business},
        )

    context = {
        "sale_form": sale_form,
        "item_formset": item_formset,
    }

    return render(request, "sales/sale_form.html", context)


# ==========================================================
# CONFIRM SALE AND DEDUCT STOCK
# ==========================================================

@login_required
@require_POST
def sale_confirm(request, sale_id):
    business = get_user_business(request.user)

    with transaction.atomic():

        sale = get_object_or_404(
            get_accessible_sales(
                request.user,
                business,
            ).select_for_update(),
            id=sale_id,
        )

        if sale.status != Sale.Status.DRAFT:
            messages.error(
                request,
                "Only draft sales can be confirmed.",
            )
            return redirect("sale_list")

        items = list(
            SaleItem.objects.filter(
                sale=sale
            ).select_related("product", "variant")
        )

        if not items:
            messages.error(
                request,
                "This sale has no products.",
            )
            return redirect("sale_list")

        stock_records = {}
        required_quantities = {}

        for item in items:

            key = (item.product_id, item.variant_id)

            required_quantities[key] = (
                required_quantities.get(key, 0) + item.quantity
            )

        for product_id, variant_id in sorted(
            required_quantities.keys(),
            key=lambda key: (key[0], key[1] or 0),
        ):

            stock = Stock.objects.select_for_update().filter(
                warehouse=sale.warehouse,
                product_id=product_id,
                variant_id=variant_id,
            ).first()

            if stock is None:
                messages.error(
                    request,
                    "Stock record not found for one of the sale products. "
                    "The sale was not confirmed.",
                )
                return redirect("sale_list")

            stock_records[(product_id, variant_id)] = stock

        for key, required_quantity in required_quantities.items():

            stock = stock_records[key]

            if stock.quantity < required_quantity:
                messages.error(
                    request,
                    f"Insufficient stock for {stock.product.name}. "
                    f"Available: {stock.quantity}, "
                    f"Required: {required_quantity}. "
                    "The sale was not confirmed.",
                )
                return redirect("sale_list")

        for item in items:

            key = (item.product_id, item.variant_id)
            stock = stock_records[key]

            stock_before = stock.quantity
            stock.quantity -= item.quantity

            stock.save(update_fields=["quantity"])

            StockMovement.objects.create(
                business=sale.business,
                warehouse=sale.warehouse,
                product=item.product,
                variant=item.variant,
                movement_type=StockMovement.MovementType.OUT,
                quantity=item.quantity,
                stock_before=stock_before,
                stock_after=stock.quantity,
                reference_type=StockMovement.ReferenceType.SALE,
                reference_id=sale.pk,
                notes=f"Sale {sale.invoice_number}",
                created_by=request.user,
            )

        previous_status = sale.status

        sale.status = Sale.Status.CONFIRMED
        sale.save(update_fields=["status"])

        log_activity(
            business=business,
            user=request.user,
            action="SALE_CONFIRMED",
            table_name="Sale",
            record_id=sale.pk,
            description=(
                f"Sale {sale.invoice_number} confirmed. "
                f"Stock deducted from {sale.warehouse.name}."
            ),
            old_values={
                "status": previous_status,
            },
            new_values={
                "status": sale.status,
                "warehouse": sale.warehouse.name,
                "total_amount": str(sale.total_amount),
            },
            object_repr=f"{sale.invoice_number} - {sale.customer.name}",
        )

    messages.success(
        request,
        f"Sale {sale.invoice_number} confirmed successfully. Stock deducted.",
    )

    return redirect("sale_list")


# ==========================================================
# SALE DETAIL
# ==========================================================

@login_required
def sale_detail(request, sale_id):
    business = get_user_business(request.user)

    sale = get_object_or_404(
        get_accessible_sales(
            request.user,
            business,
        ).select_related(
            "customer",
            "warehouse",
            "created_by",
        ),
        id=sale_id,
    )

    items = SaleItem.objects.filter(
        sale=sale
    ).select_related(
        "product",
        "variant",
    )

    context = {
        "sale": sale,
        "items": items,
    }

    return render(
        request,
        "sales/sale_detail.html",
        context,
    )


# ==========================================================
# DOWNLOAD SALE INVOICE PDF
# ==========================================================

@login_required
def sale_download_pdf(request, sale_id):
    business = get_user_business(request.user)

    sale = get_object_or_404(
        get_accessible_sales(
            request.user,
            business,
        ).select_related(
            "customer",
            "warehouse",
            "created_by",
        ),
        id=sale_id,
    )

    items = SaleItem.objects.filter(
        sale=sale
    ).select_related(
        "product",
        "variant",
    )

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=15 * mm,
        bottomMargin=18 * mm,
        title=f"Invoice {sale.invoice_number}",
    )

    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="Brand",
        parent=styles["Title"],
        fontSize=24,
        textColor=colors.HexColor("#172554"),
        alignment=0,
        spaceAfter=4,
    ))

    styles.add(ParagraphStyle(
        name="InvoiceTitle",
        parent=styles["Title"],
        fontSize=22,
        textColor=colors.HexColor("#172554"),
        alignment=TA_RIGHT,
    ))

    styles.add(ParagraphStyle(
        name="Section",
        parent=styles["Heading3"],
        fontSize=10,
        textColor=colors.HexColor("#64748b"),
        spaceAfter=8,
    ))

    styles.add(ParagraphStyle(
        name="SmallText",
        parent=styles["Normal"],
        fontSize=9,
        leading=14,
    ))

    styles.add(ParagraphStyle(
        name="RightText",
        parent=styles["Normal"],
        fontSize=9,
        alignment=TA_RIGHT,
        leading=14,
    ))

    story = []

    def safe(value):
        return escape(str(value if value not in (None, "") else "-"))

    def money(value):
        return f"Rs. {value:,.2f}"

    header = Table(
        [[
            Paragraph("StockPilot", styles["Brand"]),
            Paragraph("INVOICE", styles["InvoiceTitle"]),
        ]],
        colWidths=[93 * mm, 93 * mm],
    )

    header.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
    ]))

    story.append(header)

    story.append(Paragraph(
        "Smart Inventory Management",
        styles["SmallText"],
    ))

    story.append(Spacer(1, 8))

    status = safe(sale.get_status_display())

    status_table = Table(
        [[
            Paragraph(
                f"<b>Invoice:</b> {safe(sale.invoice_number)}",
                styles["SmallText"],
            ),
            Paragraph(
                f"<b>Status:</b> {status}",
                styles["RightText"],
            ),
        ]],
        colWidths=[93 * mm, 93 * mm],
    )

    status_table.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -1), 1, colors.HexColor("#172554")),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))

    story.append(status_table)
    story.append(Spacer(1, 20))

    customer = sale.customer

    bill_to = [
        "<b>BILL TO</b>",
        f"<b>{safe(customer.name)}</b>",
        safe(customer.phone),
        safe(customer.email),
        safe(customer.address),
    ]

    invoice_details = [
        "<b>INVOICE DETAILS</b>",
        f"Invoice No: {safe(sale.invoice_number)}",
        f"Invoice Date: {sale.sale_date.strftime('%d %b %Y, %I:%M %p') if sale.sale_date else '-'}",
        f"Warehouse: {safe(sale.warehouse.name)}",
        f"Created By: {safe(sale.created_by)}",
    ]

    details = Table(
        [[
            Paragraph("<br/>".join(bill_to), styles["SmallText"]),
            Paragraph("<br/>".join(invoice_details), styles["RightText"]),
        ]],
        colWidths=[93 * mm, 93 * mm],
    )

    details.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))

    story.append(details)
    story.append(Spacer(1, 25))

    story.append(Paragraph("ITEM DETAILS", styles["Section"]))

    table_data = [[
        "#",
        "Product",
        "Variant",
        "Qty",
        "Unit Price",
        "Tax",
        "Amount",
    ]]

    for index, item in enumerate(items, start=1):

        table_data.append([
            str(index),
            Paragraph(safe(item.product.name), styles["SmallText"]),
            Paragraph(
                safe(item.variant.name if item.variant else "-"),
                styles["SmallText"],
            ),
            str(item.quantity),
            money(item.unit_price),
            money(item.tax_amount),
            money(item.subtotal),
        ])

    product_table = Table(
        table_data,
        colWidths=[
            8 * mm,
            46 * mm,
            30 * mm,
            14 * mm,
            30 * mm,
            24 * mm,
            34 * mm,
        ],
        repeatRows=1,
    )

    product_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#172554")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#dee2e6")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white,
            colors.HexColor("#f8fafc"),
        ]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (3, 1), (3, -1), "CENTER"),
        ("ALIGN", (4, 1), (-1, -1), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))

    story.append(product_table)
    story.append(Spacer(1, 25))

    summary_data = [
        ["Subtotal", money(sale.subtotal)],
        ["Tax", money(sale.tax_amount)],
        ["Discount", money(sale.discount)],
        ["TOTAL AMOUNT", money(sale.total_amount)],
    ]

    summary_table = Table(
        summary_data,
        colWidths=[55 * mm, 35 * mm],
        hAlign="RIGHT",
    )

    summary_table.setStyle(TableStyle([
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTNAME", (0, 0), (-1, 2), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LINEABOVE", (0, 3), (-1, 3), 1, colors.HexColor("#dee2e6")),
        ("FONTNAME", (0, 3), (-1, 3), "Helvetica-Bold"),
        ("FONTSIZE", (0, 3), (-1, 3), 13),
        ("TEXTCOLOR", (0, 3), (-1, 3), colors.HexColor("#166534")),
    ]))

    story.append(summary_table)
    story.append(Spacer(1, 35))

    footer = Paragraph(
        "<b>Thank you for your business!</b><br/>"
        "Generated by StockPilot | Smart Inventory Management",
        ParagraphStyle(
            "Footer",
            parent=styles["Normal"],
            alignment=TA_CENTER,
            fontSize=9,
            leading=15,
            textColor=colors.HexColor("#64748b"),
        ),
    )

    story.append(footer)

    def add_page_number(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)

        canvas.drawCentredString(
            A4[0] / 2,
            8 * mm,
            f"Page {document.page}",
        )

        canvas.restoreState()

    doc.build(
        story,
        onFirstPage=add_page_number,
        onLaterPages=add_page_number,
    )

    pdf = buffer.getvalue()
    buffer.close()

    response = HttpResponse(
        pdf,
        content_type="application/pdf",
    )

    response["Content-Disposition"] = (
        f'attachment; filename="Invoice-{sale.invoice_number}.pdf"'
    )

    return response


# ==========================================================
# CREATE SALES RETURN
# ==========================================================

@login_required
def sales_return_create(request):
    business = get_user_business(request.user)

    sale_form = SalesReturnForm(
        request.POST or None,
        business=business,
        user=request.user,
    )

    selected_sale = None
    item_formset = None

    if request.method == "POST":

        if sale_form.is_valid():

            selected_sale = sale_form.cleaned_data["sale"]

            with transaction.atomic():

                sale = get_object_or_404(
                    get_accessible_sales(
                        request.user,
                        business,
                    ).select_for_update().filter(
                        status__in=[
                            Sale.Status.CONFIRMED,
                            Sale.Status.COMPLETED,
                        ]
                    ),
                    pk=selected_sale.pk,
                )

                selected_sale = sale

                sale_items = list(
                    SaleItem.objects.filter(
                        sale=sale,
                    ).select_related(
                        "product",
                        "variant",
                    )
                )

                if "items-TOTAL_FORMS" not in request.POST:

                    item_initial = [
                        {"sale_item": item.pk}
                        for item in sale_items
                    ]

                    item_formset = SalesReturnItemFormSet(
                        prefix="items",
                        initial=item_initial,
                        form_kwargs={"sale": sale},
                    )

                    return render(
                        request,
                        "sales/sales_return_form.html",
                        {
                            "sale_form": sale_form,
                            "selected_sale": selected_sale,
                            "item_formset": item_formset,
                            "sale_items": sale_items,
                        },
                    )

                item_formset = SalesReturnItemFormSet(
                    request.POST,
                    prefix="items",
                    form_kwargs={"sale": sale},
                )

                if item_formset.is_valid():

                    reserved_quantities = {}

                    existing_items = (
                        SalesReturnItem.objects.filter(
                            sale_item__sale=sale,
                        ).select_related("sales_return")
                    )

                    for existing in existing_items:

                        status = existing.sales_return.status

                        if status == SalesReturn.Status.APPROVED:
                            reserved_quantity = existing.approved_quantity

                        elif status in [
                            SalesReturn.Status.PENDING,
                            SalesReturn.Status.RECEIVED,
                        ]:
                            reserved_quantity = existing.requested_quantity

                        else:
                            continue

                        reserved_quantities[existing.sale_item_id] = (
                            reserved_quantities.get(
                                existing.sale_item_id, 0
                            ) + reserved_quantity
                        )

                    seen_items = set()
                    has_errors = False

                    for item_form in item_formset:

                        if not item_form.cleaned_data:
                            continue

                        sale_item = item_form.cleaned_data["sale_item"]

                        requested_quantity = (
                            item_form.cleaned_data["requested_quantity"]
                        )

                        if sale_item.pk in seen_items:
                            item_form.add_error(
                                "sale_item",
                                "This product is already added.",
                            )
                            has_errors = True
                            continue

                        seen_items.add(sale_item.pk)

                        remaining_quantity = (
                            sale_item.quantity
                            - reserved_quantities.get(sale_item.pk, 0)
                        )

                        if requested_quantity > remaining_quantity:
                            item_form.add_error(
                                "requested_quantity",
                                f"Only {remaining_quantity} more "
                                "unit(s) can be returned.",
                            )
                            has_errors = True

                    if not has_errors:

                        return_number = (
                            f"RET-{timezone.now():%Y%m%d}-"
                            f"{uuid4().hex[:8].upper()}"
                        )

                        sales_return = SalesReturn.objects.create(
                            business=business,
                            sale=sale,
                            return_number=return_number,
                            reason=sale_form.cleaned_data["reason"],
                            status=SalesReturn.Status.PENDING,
                            created_by=request.user,
                        )

                        for item_form in item_formset:

                            if not item_form.cleaned_data:
                                continue

                            sale_item = item_form.cleaned_data["sale_item"]

                            SalesReturnItem.objects.create(
                                sales_return=sales_return,
                                sale_item=sale_item,
                                requested_quantity=(
                                    item_form.cleaned_data[
                                        "requested_quantity"
                                    ]
                                ),
                                approved_quantity=0,
                                unit_refund_amount=sale_item.unit_price,
                                refund_amount=Decimal("0.00"),
                            )

                        messages.success(
                            request,
                            f"Return request {return_number} created "
                            "successfully. Awaiting item receipt.",
                        )

                        return redirect(
                            "sales_return_detail",
                            return_id=sales_return.pk,
                        )

    else:

        selected_sale_id = request.GET.get("sale")

        if selected_sale_id:

            selected_sale = get_accessible_sales(
                request.user,
                business,
            ).filter(
                pk=selected_sale_id,
                status__in=[
                    Sale.Status.CONFIRMED,
                    Sale.Status.COMPLETED,
                ],
            ).first()

            if selected_sale:

                sale_items = list(
                    SaleItem.objects.filter(
                        sale=selected_sale,
                    ).select_related(
                        "product",
                        "variant",
                    )
                )

                sale_form = SalesReturnForm(
                    business=business,
                    user=request.user,
                    initial={"sale": selected_sale},
                )

                item_initial = [
                    {"sale_item": item.pk}
                    for item in sale_items
                ]

                item_formset = SalesReturnItemFormSet(
                    prefix="items",
                    initial=item_initial,
                    form_kwargs={"sale": selected_sale},
                )

    context = {
        "sale_form": sale_form,
        "selected_sale": selected_sale,
        "item_formset": item_formset,
        "sale_items": (
            list(
                SaleItem.objects.filter(
                    sale=selected_sale,
                ).select_related("product", "variant")
            )
            if selected_sale else []
        ),
    }

    return render(
        request,
        "sales/sales_return_form.html",
        context,
    )


# ==========================================================
# SALES RETURN LIST
# ==========================================================

@login_required
def sales_return_list(request):
    business = get_user_business(request.user)

    returns = get_accessible_sales_return_queryset(
        request.user,
        business,
    ).select_related(
        "sale",
        "sale__customer",
        "sale__warehouse",
        "created_by",
    ).order_by("-created_at")

    search = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()

    if search:
        returns = returns.filter(
            Q(return_number__icontains=search)
            | Q(sale__invoice_number__icontains=search)
            | Q(sale__customer__name__icontains=search)
            | Q(sale__customer__phone__icontains=search)
        )

    valid_statuses = [
        choice[0] for choice in SalesReturn.Status.choices
    ]

    if status in valid_statuses:
        returns = returns.filter(status=status)

    paginator = Paginator(returns, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "page_obj": page_obj,
        "search": search,
        "selected_status": status,
        "status_choices": SalesReturn.Status.choices,
    }

    return render(
        request,
        "sales/sales_return_list.html",
        context,
    )


# ==========================================================
# SALES RETURN DETAIL
# ==========================================================

@login_required
def sales_return_detail(request, return_id):
    business = get_user_business(request.user)

    sales_return = get_object_or_404(
        get_accessible_sales_return_queryset(
            request.user,
            business,
        ).select_related(
            "sale",
            "sale__customer",
            "sale__warehouse",
            "created_by",
            "received_by",
            "approved_by",
        ),
        pk=return_id,
    )

    items = list(
        sales_return.items.select_related(
            "sale_item",
            "sale_item__product",
            "sale_item__variant",
        ).order_by("pk")
    )

    approval_formset = None

    if (
        sales_return.status == SalesReturn.Status.RECEIVED
        and request.user.role in ["ADMIN", "MANAGER"]
    ):

        approval_initial = [
            {
                "return_item": item.pk,
                "approved_quantity": item.requested_quantity,
            }
            for item in items
        ]

        approval_formset = SalesReturnApprovalItemFormSet(
            prefix="approval",
            initial=approval_initial,
            form_kwargs={
                "sales_return": sales_return,
            },
        )

    return render(
        request,
        "sales/sales_return_detail.html",
        {
            "sales_return": sales_return,
            "items": items,
            "approval_formset": approval_formset,
        },
    )


# ==========================================================
# RECEIVE RETURNED ITEMS
# ==========================================================

@login_required
@require_POST
def sales_return_receive(request, return_id):

    if request.user.role not in ["ADMIN", "MANAGER"]:
        messages.error(
            request,
            "You do not have permission to receive returned items.",
        )
        return redirect("sales_return_list")

    business = get_user_business(request.user)

    with transaction.atomic():

        sales_return = get_object_or_404(
            get_accessible_sales_return_queryset(
                request.user,
                business,
            ).select_for_update(),
            pk=return_id,
        )

        if sales_return.status != SalesReturn.Status.PENDING:
            messages.error(
                request,
                "Only pending returns can be marked as received.",
            )
            return redirect(
                "sales_return_detail",
                return_id=sales_return.pk,
            )

        sales_return.status = SalesReturn.Status.RECEIVED
        sales_return.received_by = request.user
        sales_return.received_at = timezone.now()

        sales_return.save(
            update_fields=[
                "status",
                "received_by",
                "received_at",
            ]
        )

    messages.success(
        request,
        "Returned items marked as received. Awaiting approval.",
    )

    return redirect(
        "sales_return_detail",
        return_id=sales_return.pk,
    )


# ==========================================================
# APPROVE SALES RETURN AND RESTORE STOCK
# ==========================================================

@login_required
@require_POST
def sales_return_approve(request, return_id):

    if request.user.role not in ["ADMIN", "MANAGER"]:
        messages.error(
            request,
            "You do not have permission to approve sales returns.",
        )
        return redirect("sales_return_list")

    business = get_user_business(request.user)

    with transaction.atomic():

        sales_return = get_object_or_404(
            get_accessible_sales_return_queryset(
                request.user,
                business,
            ).select_for_update().select_related(
                "sale",
                "sale__warehouse",
            ),
            pk=return_id,
        )

        if sales_return.status != SalesReturn.Status.RECEIVED:
            messages.error(
                request,
                "Only received returns can be approved.",
            )
            return redirect(
                "sales_return_detail",
                return_id=sales_return.pk,
            )

        return_items = list(
            SalesReturnItem.objects.filter(
                sales_return=sales_return,
            ).select_related(
                "sale_item",
                "sale_item__product",
                "sale_item__variant",
            ).order_by("pk")
        )

        approval_initial = [
            {
                "return_item": item.pk,
                "approved_quantity": item.requested_quantity,
            }
            for item in return_items
        ]

        formset = SalesReturnApprovalItemFormSet(
            request.POST,
            prefix="approval",
            initial=approval_initial,
            form_kwargs={
                "sales_return": sales_return,
            },
        )

        if not formset.is_valid():
            messages.error(
                request,
                "Please correct the approval quantities and try again.",
            )
            return redirect(
                "sales_return_detail",
                return_id=sales_return.pk,
            )

        submitted_items = {}

        for form in formset:

            return_item = form.cleaned_data["return_item"]
            approved_quantity = form.cleaned_data["approved_quantity"]

            if return_item.pk in submitted_items:
                messages.error(
                    request,
                    "Duplicate return item submitted.",
                )
                return redirect(
                    "sales_return_detail",
                    return_id=sales_return.pk,
                )

            submitted_items[return_item.pk] = approved_quantity

        expected_item_ids = {
            item.pk for item in return_items
        }

        if set(submitted_items) != expected_item_ids:
            messages.error(
                request,
                "All return items must be included in the approval.",
            )
            return redirect(
                "sales_return_detail",
                return_id=sales_return.pk,
            )

        total_refund = Decimal("0.00")

        for return_item in return_items:

            approved_quantity = submitted_items[return_item.pk]

            if approved_quantity > return_item.requested_quantity:
                messages.error(
                    request,
                    "Approved quantity cannot exceed requested quantity.",
                )
                return redirect(
                    "sales_return_detail",
                    return_id=sales_return.pk,
                )

            sale_item = return_item.sale_item

            if approved_quantity > 0:

                stock, created = (
                    Stock.objects.select_for_update().get_or_create(
                        warehouse=sales_return.sale.warehouse,
                        product=sale_item.product,
                        variant=sale_item.variant,
                        defaults={
                            "quantity": 0,
                        },
                    )
                )

                stock_before = stock.quantity
                stock.quantity += approved_quantity

                stock.save(update_fields=["quantity"])

                StockMovement.objects.create(
                    business=business,
                    warehouse=sales_return.sale.warehouse,
                    product=sale_item.product,
                    variant=sale_item.variant,
                    movement_type=StockMovement.MovementType.IN,
                    quantity=approved_quantity,
                    stock_before=stock_before,
                    stock_after=stock.quantity,
                    reference_type=StockMovement.ReferenceType.SALE_RETURN,
                    reference_id=sales_return.pk,
                    notes=(
                        f"Approved sales return "
                        f"{sales_return.return_number}"
                    ),
                    created_by=request.user,
                )

            return_item.approved_quantity = approved_quantity

            return_item.refund_amount = (
                return_item.unit_refund_amount * approved_quantity
            )

            return_item.save(
                update_fields=[
                    "approved_quantity",
                    "refund_amount",
                ]
            )

            total_refund += return_item.refund_amount

        previous_status = sales_return.status

        sales_return.status = SalesReturn.Status.APPROVED
        sales_return.approved_by = request.user
        sales_return.approved_at = timezone.now()
        sales_return.refund_amount = total_refund

        sales_return.save(
            update_fields=[
                "status",
                "approved_by",
                "approved_at",
                "refund_amount",
            ]
        )

        log_activity(
            business=business,
            user=request.user,
            action="SALES_RETURN_APPROVED",
            table_name="SalesReturn",
            record_id=sales_return.pk,
            description=(
                f"Sales return {sales_return.return_number} approved. "
                f"Refund amount: ₹{sales_return.refund_amount}."
            ),
            old_values={
                "status": previous_status,
            },
            new_values={
                "status": sales_return.status,
                "refund_amount": str(sales_return.refund_amount),
                "approved_by": request.user.username,
                "approved_quantities": {
                    str(item.pk): item.approved_quantity
                    for item in sales_return.items.all()
                },
            },
            object_repr=(
                f"{sales_return.return_number} - "
                f"Refund ₹{sales_return.refund_amount}"
            ),
        )

    messages.success(
        request,
        "Return approved successfully. Approved quantities have been "
        "restored to warehouse stock and recorded in movement history.",
    )

    return redirect(
        "sales_return_detail",
        return_id=sales_return.pk,
    )
