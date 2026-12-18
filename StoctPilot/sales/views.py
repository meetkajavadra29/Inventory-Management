
from decimal import Decimal
from uuid import uuid4
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST
from core.permissions import get_user_business
from customers.models import Customer
from inventory.models import Stock, StockMovement
from .models import Sale, SaleItem
from .forms import SaleForm, SaleItemFormSet
from io import BytesIO
from xml.sax.saxutils import escape

from django.http import HttpResponse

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
                        item_form.cleaned_data["tax_rate"] or Decimal("0")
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


@login_required
@require_POST
def sale_confirm(request, sale_id):
    business = get_user_business(request.user)

    with transaction.atomic():

        sale = get_object_or_404(
            Sale.objects.select_for_update(),
            id=sale_id,
            business=business,
        )

        if sale.status != Sale.Status.DRAFT:
            messages.error(request, "Only draft sales can be confirmed.")
            return redirect("sale_list")

        items = list(
            SaleItem.objects.filter(
                sale=sale
            ).select_related("product", "variant")
        )

        if not items:
            messages.error(request, "This sale has no products.")
            return redirect("sale_list")

        # Lock and collect the required stock records.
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

        # Check all stock before deducting anything.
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

        # Deduct stock and create movement history.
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

        sale.status = Sale.Status.CONFIRMED
        sale.save(update_fields=["status"])

    messages.success(
        request,
        f"Sale {sale.invoice_number} confirmed successfully. Stock deducted.",
    )

    return redirect("sale_list")

@login_required
def sale_detail(request, sale_id):
    business = get_user_business(request.user)

    sale = get_object_or_404(
        Sale.objects.select_related(
            "customer",
            "warehouse",
            "created_by",
        ),
        id=sale_id,
        business=business,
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


@login_required
def sale_download_pdf(request, sale_id):
    business = get_user_business(request.user)

    sale = get_object_or_404(
        Sale.objects.select_related(
            "customer",
            "warehouse",
            "created_by",
        ),
        id=sale_id,
        business=business,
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

    # Header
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

    # Customer and invoice details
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

    # Product table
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

    # Payment summary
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

    # Page number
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
