
from django.urls import path
from . import views

app_name = "inventory"

urlpatterns = [
    path("warehouses/", views.warehouse_list, name="warehouse_list"),
    path("warehouses/add/", views.warehouse_create, name="warehouse_create"),
    path(
        "warehouses/<int:pk>/edit/",
        views.warehouse_update,
        name="warehouse_update",
    ),
    path(
        "warehouses/<int:pk>/toggle-status/",
        views.warehouse_toggle_status,
        name="warehouse_toggle_status",
    ),
    path(
    "stock-overview/",
    views.stock_overview,
    name="stock_overview",
),
path(
    "stock-movement/add/",
    views.stock_movement_create,
    name="stock_movement_create",
),
path(
    "stock-movements/",
    views.stock_movement_history,
    name="stock_movement_history",
),
path(
    "stock-adjustment/",
    views.stock_adjustment_create,
    name="stock_adjustment_create",
),
path(
    "warehouse-transfer/",
    views.warehouse_transfer_create,
    name="warehouse_transfer_create",
),
]
