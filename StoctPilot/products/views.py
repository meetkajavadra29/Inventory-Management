
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404, redirect
from .models import Product, Category, ProductVariant
from .forms import (
    ProductForm,
    CategoryForm,
    SubcategoryForm,
    ProductVariantForm,
)
from core.permissions import get_user_business
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.db import transaction
from django.core.paginator import Paginator
from django.db.models import Q
from notifications.activity import log_activity




# -------------------------
# PRODUCT VIEWS
# -------------------------

@login_required
def product_list(request):
    business = get_user_business(request.user)

    # Base queryset: only this business's products
    products = Product.objects.filter(
        business=business
    ).select_related(
        "category", "subcategory"
    )

    # Search by product name or SKU
    search_query = request.GET.get("q", "").strip()[:100]

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(sku__icontains=search_query)
        )

    # Main category filter
    category_id = request.GET.get("category", "").strip()

    categories = Category.objects.filter(
        business=business,
        parent__isnull=True
    ).order_by("name")

    selected_category = None

    if category_id:
        selected_category = categories.filter(pk=category_id).first()

        if selected_category:
            products = products.filter(category=selected_category)
        else:
            category_id = ""

    # Subcategory filter
    subcategory_id = request.GET.get("subcategory", "").strip()

    subcategories = Category.objects.filter(
        business=business,
        parent__isnull=False
    ).select_related("parent").order_by("name")

    if selected_category:
        subcategories = subcategories.filter(parent=selected_category)

    if subcategory_id:
        selected_subcategory = subcategories.filter(
            pk=subcategory_id
        ).first()

        if selected_subcategory:
            products = products.filter(subcategory=selected_subcategory)
        else:
            subcategory_id = ""

    # Active / inactive filter
    status = request.GET.get("status", "").strip()

    if status == "active":
        products = products.filter(is_active=True)
    elif status == "inactive":
        products = products.filter(is_active=False)
    else:
        status = ""

    # Newest products first
    products = products.order_by("-created_at")

    # Pagination: 10 products per page
    paginator = Paginator(products, 10)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    # Keep current filters when changing pages
    query_params = request.GET.copy()
    query_params.pop("page", None)
    query_string = query_params.urlencode()

    context = {
        "products": page_obj,
        "page_obj": page_obj,
        "categories": categories,
        "subcategories": subcategories,
        "search_query": search_query,
        "selected_category": category_id,
        "selected_subcategory": subcategory_id,
        "selected_status": status,
        "query_string": query_string,
    }

    return render(request, "products/product_list.html", context)


@login_required
def product_create(request):
    business = get_user_business(request.user)

    if request.method == "POST":
        form = ProductForm(
            request.POST,
            request.FILES,
            business=business
        )

        if form.is_valid():
            product = form.save(commit=False)
            product.business = business
            product.save()

            log_activity(
                business=business,
                user=request.user,
                action="PRODUCT_CREATED",
                table_name="Product",
                record_id=product.pk,
                description=f"Product {product.name} created.",
                old_values={},
                new_values={
                    "name": product.name,
                    "sku": product.sku,
                    "category": str(product.category) if product.category else None,
                    "subcategory": (
                        str(product.subcategory)
                        if product.subcategory else None
                    ),
                    "purchase_price": str(product.purchase_price),
                    "selling_price": str(product.selling_price),
                   "minimum_stock": product.minimum_stock,
                },
                object_repr=f"{product.name} ({product.sku})",
            )    

            return redirect("products:product_detail", pk=product.pk)
    else:
        form = ProductForm(business=business)

    return render(request, "products/product_form.html", {
        "form": form,
        "title": "Add Product"
    })


@login_required
def product_detail(request, pk):
    business = get_user_business(request.user)

    product = get_object_or_404(
        Product.objects.select_related("category", "subcategory"),
        pk=pk,
        business=business
    )

    return render(request, "products/product_detail.html", {
        "product": product
    })




@login_required
def product_update(request, pk):
    business = get_user_business(request.user)

    product = get_object_or_404(
        Product,
        pk=pk,
        business=business
    )

    if request.method == "POST":
        old_image_name = (
            product.image.name if product.image else None
        )

        old_image_storage = (
            product.image.storage if product.image else None
        )

        form = ProductForm(
            request.POST,
            request.FILES,
            instance=product,
            business=business
        )

        if form.is_valid():

            old_values = {
                "name": product.name,
                "sku": product.sku,
                "category": str(product.category) if product.category else None,
                "subcategory": (
                    str(product.subcategory)
                    if product.subcategory else None
                ),
                "purchase_price": str(product.purchase_price),
                "selling_price": str(product.selling_price),
                "minimum_stock": product.minimum_stock,
                "image": old_image_name,
            }

            updated_product = form.save()

            new_image_name = (
                updated_product.image.name
                if updated_product.image else None
            )

            # Delete old image only if a different image was uploaded.
            if (
                old_image_name
                and old_image_name != new_image_name
            ):
                old_image_storage.delete(old_image_name)
            log_activity(
                business=business,
                user=request.user,
                action="PRODUCT_UPDATED",
                table_name="Product",
                record_id=updated_product.pk,
                description=f"Product {updated_product.name} updated.",
                old_values=old_values,
                new_values={
                    "name": updated_product.name,
                    "sku": updated_product.sku,
                    "category": (
                        str(updated_product.category)
                        if updated_product.category else None
                    ),
                    "subcategory": (
                        str(updated_product.subcategory)
                        if updated_product.subcategory else None
                    ),
                    "purchase_price": str(updated_product.purchase_price),
                    "selling_price": str(updated_product.selling_price),
                    "minimum_stock": updated_product.minimum_stock,
                    "image": new_image_name,
                },
                object_repr=(
                    f"{updated_product.name} ({updated_product.sku})"
                ),
            )
            return redirect(
                "products:product_detail",
                pk=updated_product.pk
            )

    else:
        form = ProductForm(
            instance=product,
            business=business
        )

    return render(request, "products/product_form.html", {
        "form": form,
        "title": "Edit Product",
        "product": product
    })





@login_required
def product_delete(request, pk):
    business = get_user_business(request.user)

    product = get_object_or_404(
        Product,
        pk=pk,
        business=business
    )

    if request.method == "POST":

        image_name = (
            product.image.name if product.image else None
        )
        image_storage = (
            product.image.storage if product.image else None
        )

        product_snapshot = {
            "name": product.name,
            "sku": product.sku,
            "category": str(product.category) if product.category else None,
            "subcategory": (
                str(product.subcategory)
                if product.subcategory else None
            ),
            "purchase_price": str(product.purchase_price),
            "selling_price": str(product.selling_price),
            "minimum_stock": product.minimum_stock,
            "image": image_name,
        }

        with transaction.atomic():
            product.delete()

            log_activity(
                business=business,
                user=request.user,
                action="PRODUCT_DELETED",
                table_name="Product",
                record_id=product.pk,
                description=f"Product {product.name} deleted.",
                old_values=product_snapshot,
                new_values={},
                object_repr=f"{product.name} ({product.sku})",
            )

            # Remove image after successful database deletion.
            if image_name:
                transaction.on_commit(
                    lambda name=image_name,
                    storage=image_storage: storage.delete(name)
                )

        return redirect("products:product_list")

    return render(request, "products/product_confirm_delete.html", {
        "product": product
    })



# -------------------------
# CATEGORY VIEWS
# -------------------------

@login_required
def category_list(request):
    business = get_user_business(request.user)

    categories = Category.objects.filter(
        business=business,
        parent__isnull=True
    ).prefetch_related("subcategories")

    return render(request, "products/category_list.html", {
        "categories": categories
    })


@login_required
def category_create(request):
    business = get_user_business(request.user)

    if request.method == "POST":
        form = CategoryForm(request.POST, business=business)

        if form.is_valid():
            category = form.save(commit=False)
            category.business = business
            category.save()

            log_activity(
                business=business,
                user=request.user,
                action="CATEGORY_CREATED",
                table_name="Category",
                record_id=category.pk,
                description=f"Category {category.name} created.",
                old_values={},
                new_values={
                    "name": category.name,
                    "is_active": category.is_active,
                },
                object_repr=category.name,
            )

            return redirect("products:category_list")
    else:
        form = CategoryForm(business=business)

    return render(request, "products/category_form.html", {
        "form": form,
        "title": "Add Category"
    })


@login_required
def category_update(request, pk):
    business = get_user_business(request.user)

    category = get_object_or_404(
        Category,
        pk=pk,
        business=business,
        parent__isnull=True
    )

    if request.method == "POST":
        form = CategoryForm(
            request.POST,
            instance=category,
            business=business
        )

        if form.is_valid():
            old_values = {
                "name": category.name,
                "is_active": category.is_active,
            }
            updated_category = form.save()

            log_activity(
                business=business,
                user=request.user,
                action="CATEGORY_UPDATED",
                table_name="Category",
                record_id=updated_category.pk,
                description=f"Category {updated_category.name} updated.",
                old_values=old_values,
                new_values={
                    "name": updated_category.name,
                    "is_active": updated_category.is_active,
                },
                object_repr=updated_category.name,
            )
            return redirect("products:category_list")
    else:
        form = CategoryForm(
            instance=category,
            business=business
        )

    return render(request, "products/category_form.html", {
        "form": form,
        "title": "Edit Category"
    })



@login_required
def category_delete(request, pk):
    business = get_user_business(request.user)

    category = get_object_or_404(
        Category,
        pk=pk,
        business=business,
        parent__isnull=True
    )

    if request.method == "POST":
        category_name = category.name
        category_id = category.pk

        category.delete()

        log_activity(
            business=business,
            user=request.user,
            action="CATEGORY_DELETED",
            table_name="Category",
            record_id=category_id,
            description=f"Category {category_name} deleted.",
            old_values={
                "name": category_name,
            },
            new_values={},
            object_repr=category_name,
        )
        return redirect("products:category_list")

    return render(request, "products/category_confirm_delete.html", {
        "category": category
    })


# -------------------------
# SUBCATEGORY VIEWS
# -------------------------


@login_required
def subcategory_list(request):
    business = get_user_business(request.user)

    subcategories = Category.objects.filter(
        business=business,
        parent__isnull=False
    ).select_related("parent").order_by("parent__name", "name")

    return render(request, "products/subcategory_list.html", {
        "subcategories": subcategories
    })

@login_required
def subcategory_create(request):
    business = get_user_business(request.user)

    if request.method == "POST":
        form = SubcategoryForm(request.POST, business=business)

        if form.is_valid():
            subcategory = form.save(commit=False)
            subcategory.business = business
            subcategory.save()

            log_activity(
                business=business,
                user=request.user,
                action="SUBCATEGORY_CREATED",
                table_name="Category",
                record_id=subcategory.pk,
                description=(
                    f"Subcategory {subcategory.name} created "
                    f"under {subcategory.parent.name}."
                ),
                old_values={},
                new_values={
                    "name": subcategory.name,
                    "parent": subcategory.parent.name,
                    "is_active": subcategory.is_active,
                },
                object_repr=(
                    f"{subcategory.parent.name} / {subcategory.name}"
                ),
            )

            return redirect("products:category_list")
    else:
        form = SubcategoryForm(business=business)

    return render(request, "products/subcategory_form.html", {
        "form": form,
        "title": "Add Subcategory"
    })


@login_required
def subcategory_update(request, pk):
    business = get_user_business(request.user)

    subcategory = get_object_or_404(
        Category,
        pk=pk,
        business=business,
        parent__isnull=False
    )

    if request.method == "POST":
        form = SubcategoryForm(
            request.POST,
            instance=subcategory,
            business=business
        )

        if form.is_valid():
            old_values = {
                "name": subcategory.name,
                "parent": (
                    subcategory.parent.name
                    if subcategory.parent else None
                ),
                "is_active": subcategory.is_active,
            }
            updated_subcategory = form.save()

            log_activity(
                business=business,
                user=request.user,
                action="SUBCATEGORY_UPDATED",
                table_name="Category",
                record_id=updated_subcategory.pk,
                description=(
                    f"Subcategory {updated_subcategory.name} updated."
                ),
                old_values=old_values,
                new_values={
                    "name": updated_subcategory.name,
                    "parent": (
                        updated_subcategory.parent.name
                        if updated_subcategory.parent else None
                    ),
                    "is_active": updated_subcategory.is_active,
                },
                object_repr=(
                    f"{updated_subcategory.parent.name} / "
                    f"{updated_subcategory.name}"
                    if updated_subcategory.parent
                    else updated_subcategory.name
                ),
            )
            return redirect("products:category_list")
    else:
        form = SubcategoryForm(
            instance=subcategory,
            business=business
        )

    return render(request, "products/subcategory_form.html", {
        "form": form,
        "title": "Edit Subcategory"
    })


@login_required
def subcategory_delete(request, pk):
    business = get_user_business(request.user)

    subcategory = get_object_or_404(
        Category,
        pk=pk,
        business=business,
        parent__isnull=False
    )

    if request.method == "POST":
        subcategory_name = subcategory.name
        parent_name = (
            subcategory.parent.name if subcategory.parent else None
        )
        subcategory_id = subcategory.pk

        subcategory.delete()

        log_activity(
            business=business,
            user=request.user,
            action="SUBCATEGORY_DELETED",
            table_name="Category",
            record_id=subcategory_id,
            description=f"Subcategory {subcategory_name} deleted.",
            old_values={
                "name": subcategory_name,
                "parent": parent_name,
            },
            new_values={},
            object_repr=(
                f"{parent_name} / {subcategory_name}"
                if parent_name else subcategory_name
            ),
        )
        return redirect("products:category_list")

    return render(request, "products/subcategory_confirm_delete.html", {
        "subcategory": subcategory
    })



@login_required
def subcategory_options(request):
    business = get_user_business(request.user)

    category_id = request.GET.get("category_id")

    if not category_id:
        return JsonResponse({"subcategories": []})

    category = get_object_or_404(
        Category,
        pk=category_id,
        business=business,
        parent__isnull=True,
        is_active=True
    )

    subcategories = Category.objects.filter(
        business=business,
        parent=category,
        is_active=True
    ).order_by("name")

    data = [
        {
            "id": item.id,
            "name": item.name
        }
        for item in subcategories
    ]

    return JsonResponse({
        "subcategories": data
    })


@login_required
@require_POST
def quick_category_create(request):
    business = get_user_business(request.user)

    form = CategoryForm(request.POST, business=business)

    if form.is_valid():
        category = form.save(commit=False)
        category.business = business
        category.save()

        log_activity(
            business=business,
            user=request.user,
            action="CATEGORY_CREATED",
            table_name="Category",
            record_id=category.pk,
            description=f"Category {category.name} created using quick add.",
            old_values={},
            new_values={
                "name": category.name,
                "is_active": category.is_active,
            },
            object_repr=category.name,
        )

        return JsonResponse({
            "success": True,
            "id": category.id,
            "name": category.name
        })

    return JsonResponse({
        "success": False,
        "errors": form.errors.get_json_data()
    }, status=400)


@login_required
@require_POST
def quick_subcategory_create(request):
    business = get_user_business(request.user)

    form = SubcategoryForm(request.POST, business=business)

    if form.is_valid():
        subcategory = form.save(commit=False)
        subcategory.business = business
        subcategory.save()

        log_activity(
            business=business,
            user=request.user,
            action="SUBCATEGORY_CREATED",
            table_name="Category",
            record_id=subcategory.pk,
            description=(
                f"Subcategory {subcategory.name} created "
                f"under {subcategory.parent.name} using quick add."
            ),
            old_values={},
            new_values={
                "name": subcategory.name,
                "parent": subcategory.parent.name,
                "is_active": subcategory.is_active,
            },
            object_repr=(
                f"{subcategory.parent.name} / {subcategory.name}"
            ),
        )

        return JsonResponse({
            "success": True,
            "id": subcategory.id,
            "name": subcategory.name,
            "parent_id": subcategory.parent_id
        })

    return JsonResponse({
        "success": False,
        "errors": form.errors.get_json_data()
    }, status=400)

@login_required
@require_POST
def category_toggle_status(request, pk):
    business = get_user_business(request.user)

    category = get_object_or_404(
        Category,
        pk=pk,
        business=business,
        parent__isnull=True
    )

    with transaction.atomic():
        previous_status = category.is_active
        category.is_active = not category.is_active
        category.save(update_fields=["is_active"])

        log_activity(
            business=business,
            user=request.user,
            action=(
                "CATEGORY_ACTIVATED"
                if category.is_active
                else "CATEGORY_DEACTIVATED"
            ),
            table_name="Category",
            record_id=category.pk,
            description=(
                f"Category {category.name} "
                f"{'activated' if category.is_active else 'deactivated'}."
            ),
            old_values={"is_active": previous_status},
            new_values={"is_active": category.is_active},
            object_repr=category.name,
        )

        # If main category becomes inactive,
        # all its subcategories become inactive.
        if not category.is_active:
            Category.objects.filter(
                business=business,
                parent=category
            ).update(is_active=False)

    return redirect("products:category_list")


@login_required
@require_POST
def subcategory_toggle_status(request, pk):
    business = get_user_business(request.user)

    subcategory = get_object_or_404(
        Category.objects.select_related("parent"),
        pk=pk,
        business=business,
        parent__isnull=False
    )

    # Do not allow activating a subcategory
    # while its main category is inactive.
    if not subcategory.parent.is_active:
        return redirect("products:subcategory_list")

    previous_status = subcategory.is_active
    subcategory.is_active = not subcategory.is_active
    subcategory.save(update_fields=["is_active"])

    log_activity(
        business=business,
        user=request.user,
        action=(
            "SUBCATEGORY_ACTIVATED"
            if subcategory.is_active
            else "SUBCATEGORY_DEACTIVATED"
        ),
        table_name="Category",
        record_id=subcategory.pk,
        description=(
            f"Subcategory {subcategory.name} "
            f"{'activated' if subcategory.is_active else 'deactivated'}."
        ),
        old_values={"is_active": previous_status},
        new_values={"is_active": subcategory.is_active},
        object_repr=(
            f"{subcategory.parent.name} / {subcategory.name}"
        ),
    )

    return redirect("products:subcategory_list")

# -------------------------
# PRODUCT VARIANT VIEWS
# -------------------------

@login_required
def product_variant_create(request):
    business = get_user_business(request.user)

    if request.method == "POST":
        form = ProductVariantForm(
            request.POST,
            business=business
        )

        if form.is_valid():
            variant = form.save()

            log_activity(
                business=business,
                user=request.user,
                action="PRODUCT_VARIANT_CREATED",
                table_name="ProductVariant",
                record_id=variant.pk,
                description=(
                    f"Variant {variant.name} created "
                    f"for product {variant.product.name}."
                ),
                old_values={},
                new_values={
                    "name": variant.name,
                    "sku": variant.sku,
                    "product": variant.product.name,
                    "selling_price": str(
                        variant.effective_selling_price
                    ),
                    "is_active": variant.is_active,
                },
                object_repr=(
                    f"{variant.product.name} - {variant.name} "
                    f"({variant.sku})"
                ),
            )

            return redirect(
                "products:product_detail",
                pk=variant.product.pk
            )

    else:
        form = ProductVariantForm(business=business)

    return render(request, "products/variant_form.html", {
        "form": form,
        "title": "Add Product Variant",
    })


@login_required
def product_variant_update(request, pk):
    business = get_user_business(request.user)

    variant = get_object_or_404(
        ProductVariant.objects.select_related("product"),
        pk=pk,
        business=business,
        product__business=business
    )

    if request.method == "POST":
        form = ProductVariantForm(
            request.POST,
            instance=variant,
            business=business
        )

        # Keep the variant connected to its original product.

        if form.is_valid():
            old_values = {
                "name": variant.name,
                "sku": variant.sku,
                "product": variant.product.name,
                "selling_price": str(
                    variant.effective_selling_price
                ),
                "is_active": variant.is_active,
            }
            updated_variant = form.save()

            log_activity(
                business=business,
                user=request.user,
                action="PRODUCT_VARIANT_UPDATED",
                table_name="ProductVariant",
                record_id=updated_variant.pk,
                description=(
                    f"Variant {updated_variant.name} updated "
                    f"for product {updated_variant.product.name}."
                ),
                old_values=old_values,
                new_values={
                    "name": updated_variant.name,
                    "sku": updated_variant.sku,
                    "product": updated_variant.product.name,
                    "selling_price": str(
                        updated_variant.effective_selling_price
                    ),
                    "is_active": updated_variant.is_active,
                },
                object_repr=(
                    f"{updated_variant.product.name} - "
                    f"{updated_variant.name} ({updated_variant.sku})"
                ),
            )

            return redirect(
                "products:product_detail",
                pk=updated_variant.product.pk
            )

    else:
        form = ProductVariantForm(
            instance=variant,
            business=business
        )
    

    return render(request, "products/variant_form.html", {
        "form": form,
        "title": "Edit Product Variant",
        "variant": variant,
    })


@login_required
def product_search(request):
    business = get_user_business(request.user)

    query = request.GET.get("q", "").strip()

    try:
        page = max(int(request.GET.get("page", 1)), 1)
    except (TypeError, ValueError):
        page = 1

    if len(query) < 2:
        return JsonResponse({
            "results": [],
            "pagination": {"more": False}
        })

    products = Product.objects.filter(
        business=business,
        is_active=True
    ).filter(
        Q(name__icontains=query) |
        Q(sku__icontains=query) |
        Q(barcode__icontains=query)
    ).order_by("name")

    page_size = 20
    start = (page - 1) * page_size
    products = list(products[start:start + page_size + 1])

    results = [
        {
            "id": product.pk,
            "text": f"{product.name} — SKU: {product.sku}"
        }
        for product in products[:page_size]
    ]

    return JsonResponse({
        "results": results,
        "pagination": {
            "more": len(products) > page_size
        }
    })


@login_required
@require_POST
def product_variant_toggle_status(request, pk):
    business = get_user_business(request.user)

    variant = get_object_or_404(
        ProductVariant,
        pk=pk,
        business=business,
        product__business=business
    )

    previous_status = variant.is_active
    variant.is_active = not variant.is_active
    variant.save(update_fields=["is_active", "updated_at"])

    log_activity(
        business=business,
        user=request.user,
        action=(
            "PRODUCT_VARIANT_ACTIVATED"
            if variant.is_active
            else "PRODUCT_VARIANT_DEACTIVATED"
        ),
        table_name="ProductVariant",
        record_id=variant.pk,
        description=(
            f"Variant {variant.name} "
            f"{'activated' if variant.is_active else 'deactivated'}."
        ),
        old_values={"is_active": previous_status},
        new_values={"is_active": variant.is_active},
        object_repr=(
            f"{variant.product.name} - {variant.name} ({variant.sku})"
        ),
    )

    return redirect(
        "products:product_detail",
        pk=variant.product_id
    )


@login_required
@require_POST
def product_variant_delete(request, pk):
    business = get_user_business(request.user)

    variant = get_object_or_404(
        ProductVariant,
        pk=pk,
        business=business,
        product__business=business
    )

    product_id = variant.product_id
    variant_name = variant.name
    variant_sku = variant.sku
    product_name = variant.product.name
    variant_id = variant.pk

    variant.delete()

    log_activity(
        business=business,
        user=request.user,
        action="PRODUCT_VARIANT_DELETED",
        table_name="ProductVariant",
        record_id=variant_id,
        description=(
            f"Variant {variant_name} deleted from product {product_name}."
        ),
        old_values={
            "name": variant_name,
            "sku": variant_sku,
            "product": product_name,
        },
        new_values={},
        object_repr=f"{product_name} - {variant_name} ({variant_sku})",
    )

    return redirect(
        "products:product_detail",
        pk=product_id
    )



@login_required
def product_variant_options(request):
    business = get_user_business(request.user)
    product_id = request.GET.get("product_id")

    if not product_id:
        return JsonResponse({
            "product_selling_price": None,
            "variants": [],
        })

    product = Product.objects.filter(
        id=product_id,
        business=business,
        is_active=True,
    ).first()

    if not product:
        return JsonResponse({
            "product_selling_price": None,
            "variants": [],
        }, status=404)

    variants = ProductVariant.objects.filter(
        business=business,
        product=product,
        is_active=True,
    ).order_by("name")

    data = [
        {
            "id": variant.id,
            "name": variant.name,
            "sku": variant.sku,
            "text": f"{variant.name} — SKU: {variant.sku}",
            "selling_price": str(variant.effective_selling_price),
        }
        for variant in variants
    ]

    return JsonResponse({
        "product_selling_price": str(product.selling_price),
        "variants": data,
    })

