from django import template
from django.utils.http import urlencode

register = template.Library()


@register.simple_tag
def pagination_query(request, page_number):
    """Return the current query string with only the page parameter replaced."""
    if request is None:
        return urlencode({"page": page_number})
    params = request.GET.copy()
    params["page"] = page_number
    return params.urlencode()


@register.simple_tag
def pagination_window(page_obj, radius=2):
    """Compact page-number window with first/last pages and None as an ellipsis."""
    if not page_obj:
        return []
    total = page_obj.paginator.num_pages
    current = page_obj.number
    visible = set(range(max(1, current - radius), min(total, current + radius) + 1))
    visible.update((1, total))
    result = []
    previous = 0
    for number in sorted(visible):
        if previous and number - previous > 1:
            result.append(None)
        result.append(number)
        previous = number
    return result
