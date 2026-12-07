from django import template

register = template.Library()


@register.filter
def is_wide(field):
    return field.field.widget.__class__.__name__ == "Textarea"


@register.filter
def is_check(field):
    return field.field.widget.__class__.__name__ == "CheckboxInput"


@register.filter
def money(v):
    try:
        return f"{float(v):,.2f}"
    except (TypeError, ValueError):
        return v


@register.filter
def pct(v):
    try:
        return f"{float(v) * 100:.0f}%"
    except (TypeError, ValueError):
        return v


@register.filter
def pdfsafe(v):
    """The built-in PDF fonts lack the cedi glyph; print GHS instead."""
    return str(v).replace("GH₵", "GHS ").replace("₵", "GHS ")


MONEY = ("price", "cost", "amount", "budget", "deposit", "discount", "rate")
ICON_EXACT = {"start": "calendar-event", "end": "calendar-x", "due_at": "alarm", "due_date": "calendar-check", "number": "hash", "floor": "layers",
              "sku": "upc", "unit": "rulers", "quantity": "123", "capacity": "people", "adults": "person", "children": "emoji-smile",
              "city": "geo-alt", "address": "geo-alt", "location": "geo-alt", "title": "pencil", "name": "tag", "description": "text-left"}
ICON_SUB = [("email", "envelope"), ("phone", "telephone"), ("username", "at"), ("password", "lock"), ("first_name", "person"),
            ("last_name", "person"), ("client_name", "person-badge"), ("customer_name", "person-badge"), ("check_in", "box-arrow-in-right"),
            ("check_out", "box-arrow-right"), ("issue_date", "calendar-event"), ("nationality", "globe2"), ("id_number", "card-text"),
            ("loyalty", "gem"), ("reference", "upc-scan"), ("expected_guests", "people"), ("hotel", "building"), ("room", "door-open"),
            ("guest", "person-heart"), ("venue", "building-up"), ("supplier", "truck"), ("event", "calendar-event"), ("invoice", "receipt"),
            ("order", "receipt-cutoff"), ("item", "box-seam"), ("table", "grid"), ("category", "tags"), ("status", "flag"),
            ("source", "diagram-3"), ("role", "shield-lock"), ("date", "calendar-event"), ("prep", "stopwatch"), ("weight", "speedometer2")]


@register.filter
def kind(field):
    w = field.field.widget.__class__.__name__
    return {"CheckboxInput": "check", "RadioSelect": "pills", "Textarea": "textarea", "Select": "select",
            "SelectMultiple": "select", "PasswordInput": "password", "ClearableFileInput": "file", "FileInput": "file"}.get(w, "input")


@register.filter
def prefix(field):
    n = field.name
    if "tax_rate" not in n and field.field.__class__.__name__ == "DecimalField" and any(h in n for h in MONEY):
        return "GH₵"
    return ""


@register.filter
def suffix(field):
    n = field.name
    return "%" if "tax_rate" in n else "kg" if n.endswith("_kg") else ""


@register.filter
def icon(field):
    n = field.name
    if n in ICON_EXACT:
        return ICON_EXACT[n]
    return next((i for k, i in ICON_SUB if k in n), "")


@register.filter
def unlocalize_num(v):
    """Plain '12.50' for data-* attributes (no thousands separators / locale commas)."""
    try:
        return f"{float(v):.2f}"
    except (TypeError, ValueError):
        return "0.00"
