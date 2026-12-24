from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum, Q
from django.db.models.functions import TruncMonth
from django.shortcuts import render
from django.utils import timezone

from core.permissions import get_user_business
from customers.models import Customer
from sales.models import Sale, SalesReturn, SalesReturnItem



@login_required
def sales_return_report(request):
    business = get_user_business(request.user)

    returns = SalesReturn.objects.filter(
        business=business
    )

    # Return status summary
    total_returns = returns.count()

    pending_returns = returns.filter(
        status=SalesReturn.Status.PENDING
    ).count()

    received_returns = returns.filter(
        status=SalesReturn.Status.RECEIVED
    ).count()

    approved_returns = returns.filter(
        status=SalesReturn.Status.APPROVED
    ).count()

    rejected_returns = returns.filter(
        status=SalesReturn.Status.REJECTED
    ).count()

    cancelled_returns = returns.filter(
        status=SalesReturn.Status.CANCELLED
    ).count()

    # Return quantity summary
    return_items = SalesReturnItem.objects.filter(
        sales_return__business=business
    ).exclude(
        sales_return__status__in=[
            SalesReturn.Status.REJECTED,
            SalesReturn.Status.CANCELLED,
        ]
    )

    quantity_summary = return_items.aggregate(
        total_requested=Sum("requested_quantity"),
        total_approved=Sum("approved_quantity"),
    )

    total_requested_quantity = (
        quantity_summary["total_requested"] or 0
    )

    total_approved_quantity = (
        quantity_summary["total_approved"] or 0
    )

    # Total refund amount recorded for approved returns
    total_refund_amount = (
        returns.filter(
            status=SalesReturn.Status.APPROVED
        ).aggregate(
            total=Sum("refund_amount")
        )["total"] or 0
    )

    # Product-wise return analysis
    product_returns = (
        return_items
        .values(
            "sale_item__product__name",
            "sale_item__variant__name",
        )
        .annotate(
            requested_quantity=Sum("requested_quantity"),
            approved_quantity=Sum("approved_quantity"),
            return_count=Count("sales_return", distinct=True),
        )
        .order_by("-requested_quantity")
    )

    context = {
        "total_returns": total_returns,
        "pending_returns": pending_returns,
        "received_returns": received_returns,
        "approved_returns": approved_returns,
        "rejected_returns": rejected_returns,
        "cancelled_returns": cancelled_returns,
        "total_requested_quantity": total_requested_quantity,
        "total_approved_quantity": total_approved_quantity,
        "total_refund_amount": total_refund_amount,
        "product_returns": product_returns,
    }

    return render(
        request,
        "reports/sales_return_report.html",
        context,
    )


@login_required
def customer_analytics_report(request):
    business = get_user_business(request.user)

    # Only successful sales are included.
    valid_statuses = [
        Sale.Status.CONFIRMED,
        Sale.Status.COMPLETED,
    ]

    valid_sales = Sale.objects.filter(
        business=business,
        status__in=valid_statuses,
    )

    today = timezone.localdate()
    month_start = today.replace(day=1)

    # Customer statistics.
    customers = Customer.objects.filter(
        business=business
    ).annotate(
        total_sales=Count(
            "sales",
            filter=Q(sales__business=business,
                     sales__status__in=valid_statuses),
            distinct=True,
        ),
        sales_value=Sum(
            "sales__total_amount",
            filter=Q(sales__business=business,
                     sales__status__in=valid_statuses),
        ),
    ).order_by("-sales_value", "name")

    total_customers = customers.count()

    new_customers = Customer.objects.filter(
        business=business,
        created_at__date__gte=month_start,
        created_at__date__lte=today,
    ).count()

    repeat_customers = customers.filter(
        total_sales__gte=2
    ).count()

    sales_summary = valid_sales.aggregate(
        total_sales=Count("id"),
        total_revenue=Sum("total_amount"),
    )

    total_sales = sales_summary["total_sales"] or 0
    total_revenue = sales_summary["total_revenue"] or 0

    # Top 10 customers.
    top_customers = customers.filter(
        total_sales__gt=0
    )[:10]

    # Monthly sales trend for the current calendar year.
    monthly_sales = (
        valid_sales.filter(
            sale_date__year=today.year
        )
        .annotate(month=TruncMonth("sale_date"))
        .values("month")
        .annotate(
            sales_count=Count("id"),
            revenue=Sum("total_amount"),
        )
        .order_by("month")
    )

    context = {
        "total_customers": total_customers,
        "new_customers": new_customers,
        "repeat_customers": repeat_customers,
        "total_sales": total_sales,
        "total_revenue": total_revenue,
        "top_customers": top_customers,
        "monthly_sales": monthly_sales,
        "report_year": today.year,
    }

    return render(
        request,
        "reports/customer_analytics.html",
        context,
    )
