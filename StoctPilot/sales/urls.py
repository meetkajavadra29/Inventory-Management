
from django.urls import path
from . import views

urlpatterns = [
    path("", views.sale_list, name="sale_list"),
    path("create/", views.sale_create, name="sale_create"),

    # Sales Return
    path(
        "returns/create/",
        views.sales_return_create,
        name="sales_return_create",
    ),

    path(
        "<int:sale_id>/confirm/",
        views.sale_confirm,
        name="sale_confirm",
    ),
    path(
        "<int:sale_id>/",
        views.sale_detail,
        name="sale_detail",
    ),
    path(
        "<int:sale_id>/download-pdf/",
        views.sale_download_pdf,
        name="sale_download_pdf",
    ),
    path(
    "returns/",
    views.sales_return_list,
    name="sales_return_list",
),
path(
    "returns/<int:return_id>/",
    views.sales_return_detail,
    name="sales_return_detail",
),
path(
    "returns/<int:return_id>/receive/",
    views.sales_return_receive,
    name="sales_return_receive",
),
path(
    "returns/<int:return_id>/approve/",
    views.sales_return_approve,
    name="sales_return_approve",
),
]
