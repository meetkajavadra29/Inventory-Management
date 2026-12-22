
from datetime import date, timedelta
from django.contrib.auth.decorators import login_required
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.shortcuts import render
from django.utils import timezone
from notifications.models import AuditLog
from core.permissions import get_user_business
from inventory.models import Stock, StockMovement, Warehouse
from products.models import Product
from suppliers.models import Supplier
from customers.models import Customer
from sales.models import Sale, SaleItem
from purchases.models import Purchase


@login_required
def dashboard(request):
    business = get_user_business(request.user)

    today = timezone.localdate()
    start_date = today - timedelta(days=6)

    stock_records = Stock.objects.filter(
        warehouse__business=business,
        warehouse__is_active=True,
        product__is_active=True,
    )

    stock_summary = stock_records.aggregate(
        low_stock=Count(
            "id",
            filter=Q(
                quantity__gt=0,
                quantity__lte=F("product__minimum_stock"),
            ),
        ),
        out_of_stock=Count(
            "id",
            filter=Q(quantity=0),
        ),
        healthy_stock=Count(
            "id",
            filter=Q(
                quantity__gt=F("product__minimum_stock"),
            ),
        ),
    )

    recent_movements = StockMovement.objects.filter(
        business=business
    ).select_related(
        "product",
        "variant",
        "warehouse",
        "created_by",
    ).order_by("-created_at")[:5]

    recent_sales = Sale.objects.filter(
        business=business
    ).select_related(
        "customer",
        "warehouse",
    ).order_by("-sale_date")[:5]

    recent_purchases = Purchase.objects.filter(
        business=business
    ).select_related(
        "supplier",
        "warehouse",
    ).order_by("-purchase_date")[:5]

    recent_activities = AuditLog.objects.filter(
        business=business
    ).select_related(
        "user",
    ).order_by(
        "-created_at"
    )[:10]

    # Top 5 Best-Selling Products
        # Top 5 Customers
    top_customers = Sale.objects.filter(
        business=business,
        status__in=[
            Sale.Status.CONFIRMED,
            Sale.Status.COMPLETED,
        ],
        customer__isnull=False,
    ).values(
        "customer__id",
        "customer__name",
        "customer__phone",
    ).annotate(
        total_orders=Count("id"),
        total_spent=Sum("total_amount"),
    ).order_by(
        "-total_spent"
    )[:5]

    best_selling_products = SaleItem.objects.filter(
        sale__business=business,
        sale__status__in=[
            Sale.Status.CONFIRMED,
            Sale.Status.COMPLETED,
        ],
    ).values(
        "product__name"
    ).annotate(
        total_quantity=Sum("quantity"),
        total_sales=Sum("subtotal"),
    ).order_by(
        "-total_quantity"
    )[:5]

    # Dashboard statistics
    total_products = Product.objects.filter(
        business=business,
        is_active=True,
    ).count()

    total_warehouses = Warehouse.objects.filter(
        business=business,
        is_active=True,
    ).count()

    total_suppliers = Supplier.objects.filter(
        business=business,
        is_active=True,
    ).count()

    total_customers = Customer.objects.filter(
        business=business,
    ).count()

    # Last 7 days: Sales overview
    sales_data = Sale.objects.filter(
        business=business,
        sale_date__date__range=(start_date, today),
    ).exclude(
        status="CANCELLED"
    ).annotate(
        day=TruncDate("sale_date")
    ).values(
        "day"
    ).annotate(
        total=Sum("total_amount")
    ).order_by("day")

    # Last 7 days: Purchase overview
    purchases_data = Purchase.objects.filter(
        business=business,
        purchase_date__date__range=(start_date, today),
    ).exclude(
        status="CANCELLED"
    ).annotate(
        day=TruncDate("purchase_date")
    ).values(
        "day"
    ).annotate(
        total=Sum("total_amount")
    ).order_by("day")

    # Prepare chart labels
    chart_dates = [
        start_date + timedelta(days=i)
        for i in range(7)
    ]

    sales_by_day = {
        item["day"]: float(item["total"] or 0)
        for item in sales_data
    }

    purchases_by_day = {
        item["day"]: float(item["total"] or 0)
        for item in purchases_data
    }

    sales_chart_labels = [
        day.strftime("%d %b")
        for day in chart_dates
    ]

    sales_chart_values = [
        sales_by_day.get(day, 0)
        for day in chart_dates
    ]
    purchase_chart_values = [
    purchases_by_day.get(day, 0)
    for day in chart_dates
    ]
    
    # Last 6 months: Monthly Sales and Purchases

    month_starts = []

    for i in range(5, -1, -1):
        month_index = today.year * 12 + today.month - 1 - i
        year = month_index // 12
        month = month_index % 12 + 1
        month_starts.append(date(year, month, 1))

    monthly_sales_data = Sale.objects.filter(
        business=business,
        sale_date__date__gte=month_starts[0],
        sale_date__date__lte=today,
    ).exclude(
        status="CANCELLED"
    ).annotate(
        month=TruncMonth("sale_date")
    ).values(
        "month"
    ).annotate(
        total=Sum("total_amount")
    ).order_by("month")

    monthly_purchases_data = Purchase.objects.filter(
        business=business,
        purchase_date__date__gte=month_starts[0],
        purchase_date__date__lte=today,
    ).exclude(
        status="CANCELLED"
    ).annotate(
        month=TruncMonth("purchase_date")
    ).values(
        "month"
    ).annotate(
        total=Sum("total_amount")
    ).order_by("month")

    monthly_sales_by_month = {
        item["month"].date().replace(day=1): float(item["total"] or 0)
        for item in monthly_sales_data
    }

    monthly_purchases_by_month = {
        item["month"].date().replace(day=1): float(item["total"] or 0)
        for item in monthly_purchases_data
    }

    monthly_chart_labels = [
        month.strftime("%b %Y")
        for month in month_starts
    ]

    monthly_sales_chart_values = [
        monthly_sales_by_month.get(month, 0)
        for month in month_starts
    ]

    monthly_purchase_chart_values = [
        monthly_purchases_by_month.get(month, 0)
        for month in month_starts
    ]


    context = {
        "low_stock_count": stock_summary["low_stock"],
        "out_of_stock_count": stock_summary["out_of_stock"],
        "healthy_stock_count": stock_summary["healthy_stock"],

        "recent_movements": recent_movements,
        "recent_sales": recent_sales,
        "recent_purchases": recent_purchases,

        "total_products": total_products,
        "total_warehouses": total_warehouses,
        "total_suppliers": total_suppliers,
        "total_customers": total_customers,

        # Chart data
        "sales_chart_labels": sales_chart_labels,
        "sales_chart_values": sales_chart_values,
        "purchase_chart_values": purchase_chart_values,

        "monthly_chart_labels": monthly_chart_labels,
        "monthly_sales_chart_values": monthly_sales_chart_values,
        "monthly_purchase_chart_values": monthly_purchase_chart_values,

        "best_selling_products": best_selling_products,
        "top_customers": top_customers,

        "recent_activities": recent_activities,
    }

    return render(request, "dashboard/home.html", context)
