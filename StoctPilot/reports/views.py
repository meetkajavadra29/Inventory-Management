
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum
from django.shortcuts import render

from core.permissions import get_user_business
from sales.models import SalesReturn, SalesReturnItem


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
