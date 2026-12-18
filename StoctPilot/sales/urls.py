from django.urls import path
from . import views

urlpatterns = [
    path("", views.sale_list, name="sale_list"),
    path("create/", views.sale_create, name="sale_create"),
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
]