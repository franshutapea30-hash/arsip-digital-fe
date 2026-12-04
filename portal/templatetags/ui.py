from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def url_replace(context, **kwargs):
    """Ganti parameter query pada URL saat ini (untuk filter/pagination)."""
    query = context["request"].GET.copy()
    for key, value in kwargs.items():
        if value is None or value == "":
            query.pop(key, None)
        else:
            query[key] = value
    return query.urlencode()


@register.filter
def get_item(mapping, key):
    if not mapping:
        return None
    return mapping.get(key)


@register.filter
def badge_class(value):
    return {
        "active": "badge-success",
        "approved": "badge-success",
        "returned": "badge-info",
        "public": "badge-success",
        "internal": "badge-info",
        "draft": "badge-warning",
        "pending": "badge-warning",
        "inactive": "badge-muted",
        "confidential": "badge-warning",
        "overdue": "badge-danger",
        "rejected": "badge-danger",
        "secret": "badge-danger",
        "destroyed": "badge-muted",
    }.get(str(value), "badge-muted")


@register.filter
def human_size(value):
    try:
        size = float(value or 0)
    except (TypeError, ValueError):
        return "0 B"
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


@register.filter
def absval(value):
    try:
        return abs(float(value))
    except (TypeError, ValueError):
        return value


@register.filter
def role_label(value):
    return {"admin": "Administrator", "archivist": "Arsiparis", "staff": "Staf"}.get(value, value)