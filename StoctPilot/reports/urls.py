
from django.urls import path
from . import views

urlpatterns = [
    path(
        "sales-returns/",
        views.sales_return_report,
        name="sales_return_report",
    ),
]
