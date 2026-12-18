
from django.urls import path
from . import views

app_name = "products"

urlpatterns = [
    path("", views.product_list, name="product_list"),
    path("create/", views.product_create, name="product_create"),
    path("<int:pk>/", views.product_detail, name="product_detail"),
    path("<int:pk>/edit/", views.product_update, name="product_update"),
    path("<int:pk>/delete/", views.product_delete, name="product_delete"),

    # Categories
    path("categories/", views.category_list, name="category_list"),
    path("categories/create/", views.category_create, name="category_create"),
    path("categories/<int:pk>/edit/", views.category_update, name="category_update"),
    path("categories/<int:pk>/delete/", views.category_delete, name="category_delete"),

    # Subcategories
    path("subcategories/", views.subcategory_list, name="subcategory_list"),
    path("subcategories/create/", views.subcategory_create, name="subcategory_create"),
    path("subcategories/<int:pk>/edit/", views.subcategory_update, name="subcategory_update"),
    path("subcategories/<int:pk>/delete/", views.subcategory_delete, name="subcategory_delete"),

    # AJAX
    path("ajax/subcategories/", views.subcategory_options, name="subcategory_options"),
    path("ajax/categories/create/", views.quick_category_create, name="quick_category_create"),
    path("ajax/subcategories/create/", views.quick_subcategory_create, name="quick_subcategory_create"),

    path(
    "categories/<int:pk>/toggle-status/",
    views.category_toggle_status,
    name="category_toggle_status"
    ),
    path(
    "subcategories/<int:pk>/toggle-status/",
    views.subcategory_toggle_status,
    name="subcategory_toggle_status"
    ),

        # Product Variants
    path(
        "variants/create/",
        views.product_variant_create,
        name="product_variant_create"
    ),
    path(
        "variants/<int:pk>/edit/",
        views.product_variant_update,
        name="product_variant_update"
    ),
    path(
    "ajax/product-search/",
    views.product_search,
    name="product_search"
),
path(
    "ajax/variant-options/",
    views.product_variant_options,
    name="product_variant_options"
),
path(
    "variants/<int:pk>/toggle-status/",
    views.product_variant_toggle_status,
    name="product_variant_toggle_status"
),
path(
    "variants/<int:pk>/delete/",
    views.product_variant_delete,
    name="product_variant_delete"
),
]
