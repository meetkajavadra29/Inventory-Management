from django import template

register = template.Library()


@register.filter
def action_label(value):
    """Convert PRODUCT_CREATED into Product Created."""
    if not value:
        return ""

    return str(value).replace("_", " ").title()