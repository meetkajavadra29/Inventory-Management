from django.urls import path
from . import views

urlpatterns = [
    path(
        "sales-returns/",
        views.sales_return_report,
        name="sales_return_report",
    ),
    path(
        "customer-analytics/",
        views.customer_analytics_report,
        name="customer_analytics_report",
    ),
]
