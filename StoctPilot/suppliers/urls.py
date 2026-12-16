
from django.urls import path

from . import views

urlpatterns = [
    path("", views.supplier_list, name="supplier_list"),
    path("add/", views.supplier_create, name="supplier_create"),
    path("edit/<int:pk>/", views.supplier_update, name="supplier_update"),
    path(
        "toggle-status/<int:pk>/",
        views.supplier_toggle_status,
        name="supplier_toggle_status",
    ),
]
