
from django.core.exceptions import PermissionDenied


def get_user_business(user):
    """
    Return the authenticated user's assigned business.
    Deny access if no business is assigned.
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
