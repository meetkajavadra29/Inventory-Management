
from django.core.exceptions import PermissionDenied


def get_user_business(user):
    """
    Return the authenticated user's assigned business.
    """
    if not user.is_authenticated:
        raise PermissionDenied("Authentication required.")

    if not user.business_id:
        raise PermissionDenied("No business is assigned to this account.")

    return user.business


def check_business_access(user, obj):
    """
    Verify that an object belongs to the user's business.
    """
    business = get_user_business(user)

    if obj.business_id != business.id:
        raise PermissionDenied("You cannot access this business data.")

    return obj


def get_user_warehouses(user, active_only=True):
    """
    Return warehouses accessible to the current user.

    ADMIN:
        All warehouses in the business.

    MANAGER:
        Only assigned warehouses.

    STAFF (User):
        Only assigned warehouses.
    """
    from inventory.models import Warehouse

    business = get_user_business(user)

    warehouses = Warehouse.objects.filter(
        business_id=business.id
    )

    if active_only:
        warehouses = warehouses.filter(is_active=True)

    if user.role == "ADMIN":
        return warehouses

    return warehouses.filter(
        user_assignments__user=user
    ).distinct()


def get_user_warehouse_ids(user, active_only=True):
    """
    Return IDs of warehouses accessible to the user.
    """
    return get_user_warehouses(
        user,
        active_only=active_only
    ).values_list("id", flat=True)


def can_access_warehouse(user, warehouse):
    """
    Check whether a user can access a warehouse.
    """
    if not user.is_authenticated:
        return False

    if not user.business_id:
        return False

    if warehouse.business_id != user.business_id:
        return False

    if user.role == "ADMIN":
        return True

    from inventory.models import WarehouseAssignment

    return WarehouseAssignment.objects.filter(
        user=user,
        warehouse=warehouse
    ).exists()


def check_warehouse_access(user, warehouse):
    """
    Raise PermissionDenied if the user cannot access a warehouse.
    """
    if not can_access_warehouse(user, warehouse):
        raise PermissionDenied(
            "You do not have permission to access this warehouse."
        )

    return warehouse


def can_manage_warehouse(user, warehouse):
    """
    Only Admin and Manager can manage warehouse-level settings.
    """
    if user.role not in ["ADMIN", "MANAGER"]:
        return False

    return can_access_warehouse(user, warehouse)


def check_warehouse_management_access(user, warehouse):
    """
    Check warehouse management permission.
    """
    if not can_manage_warehouse(user, warehouse):
        raise PermissionDenied(
            "You do not have permission to manage this warehouse."
        )

    return warehouse


def can_manage_user(actor, target):
    """
    Check whether one user can manage another user.

    ADMIN:
        Can manage Managers and Users in their business.

    MANAGER:
        Can manage only Users assigned under them.
    """
    if not actor.is_authenticated:
        return False

    if not actor.business_id:
        return False

    if target.business_id != actor.business_id:
        return False

    if actor.pk == target.pk:
        return False

    if actor.role == "ADMIN":
        return target.role in ["MANAGER", "STAFF"]

    if actor.role == "MANAGER":
        return (
            target.role == "STAFF"
            and target.manager_id == actor.pk
        )

    return False


def check_user_management_access(actor, target):
    """
    Raise PermissionDenied if the actor cannot manage the target user.
    """
    if not can_manage_user(actor, target):
        raise PermissionDenied(
            "You do not have permission to manage this user."
        )

    return target
