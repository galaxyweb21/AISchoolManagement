import json
from datetime import date, timedelta
from accounts.permissions import can, link_if, require
from django.utils import timezone

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.crud import Crud, build_rows, fail, get_qs, header, inline, kpi, ok, page_size, register

from billing import services as bs
from core.i18n import tr_fmt
from hospitality import selectors

from .models import MenuCategory, MenuItem, Order, OrderItem, RestaurantTable


def order_kpis(request, qs):
    today = qs.filter(created_at__date=date.today()).exclude(status="cancelled")
    return [kpi("Orders", qs.count(), "bi-receipt-cutoff"), kpi("Open / cooking", qs.filter(status__in=("open", "preparing")).count(), "bi-fire", "warning"),
            kpi("Today's orders", today.count(), "bi-calendar-day", "primary"),
            kpi("Today's sales", round(sum(float(o.total) for o in today)), "bi-cash-coin", "success", prefix="GH₵")]


ITEM = register(Crud(model=OrderItem, slug="order_items", app="restaurant", title="Order line", plural="Order Lines", hidden=True,
                     fields=["order", "menu_item", "quantity", "price"], hidden_fields=["order"], columns=["menu_item", "quantity", "price", "amount"]))
CFGS = [
    register(Crud(model=Order, slug="orders", app="restaurant", title="Order", plural="Orders & POS", icon="bi-receipt-cutoff", section="Food & Beverage",
                  fields=["order_type", "table", "room", "guest", "status", "notes"], columns=["code", "order_type", "table", "room", "guest", "status", "billing", "total", "created_at"], create_page="pos",
                  search=["code", "guest__last_name", "notes"], filters=["status", "order_type"], select_related=["table", "room", "guest"], detail_url="order_detail", kpis=order_kpis,
                  choice_filters={"guest": selectors.guest_choices, "room": selectors.room_choices},
                  actions=[{"label": "Advance", "url_name": "advance", "icon": "bi-arrow-right-circle", "color": "primary", "when": lambda o: o.status in ("open", "preparing")},
                           {"label": "Add to final bill", "url_name": "bill_order", "icon": "bi-receipt", "color": "secondary", "when": lambda o: not o.invoice_id and o.status != "cancelled"}])),
    register(Crud(model=MenuItem, slug="menu", app="restaurant", title="Menu item", plural="Menu", icon="bi-journal-richtext", section="Food & Beverage",
                  fields=["category", "name", "description", "image", "emoji", "price", "cost", "prep_minutes", "is_vegetarian", "is_available"],
                  sections=[("Dish", ["category", "name", "description"]), ("Photo", ["image", "emoji"]), ("Pricing & prep", ["price", "cost", "prep_minutes"]), ("Options", ["is_vegetarian", "is_available"])],
                  columns=["image", "name", "category", "price", "cost", "margin", "prep_minutes", "is_vegetarian", "is_available"], search=["name", "description"],
                  filters=["category", "is_available"], select_related=["category"], order_by="name")),
    register(Crud(model=MenuCategory, slug="categories", app="restaurant", title="Category", plural="Menu Categories", icon="bi-tags", section="Food & Beverage",
                  fields=["name"], columns=["name"], search=["name"], order_by="name")),
    register(Crud(model=RestaurantTable, slug="tables", app="restaurant", title="Table", plural="Tables", icon="bi-grid", section="Food & Beverage",
                  fields=["number", "seats", "status"], columns=["number", "seats", "status"], filters=["status"], order_by="number")),
    ITEM,
]


@login_required
@require("restaurant", "view")
def order_detail(request, pk):
    o = get_object_or_404(Order.objects.select_related("table", "room", "guest"), pk=pk, organization=request.org)
    return render(request, "restaurant/order_detail.html", {"o": o, "lines": inline(request, ITEM, o.items.select_related("menu_item"), {"order": o.pk})})


@login_required
@require_POST
@require("restaurant", "manage")
def advance(request, pk):
    o = get_object_or_404(Order, pk=pk, organization=request.org)
    i = Order.FLOW.index(o.status)
    o.status = Order.FLOW[min(i + 1, len(Order.FLOW) - 1)]
    o.save()
    return ok(f"{o.code} is now {o.get_status_display()}.", reload=True)


@login_required
@require_POST
@require("restaurant", "manage")
def bill_order(request, pk):
    o = get_object_or_404(Order, pk=pk, organization=request.org)
    if o.invoice_id or o.status == "cancelled" or not o.items.exists():
        return fail("Order is empty or already billed.")
    inv = bs.bill_order(o)
    return ok(tr_fmt("Added to invoice {number}.", number=inv.number), **link_if(request.user, "billing", reverse("billing:invoice_detail", args=[inv.pk])))


ORDER_CFG = CFGS[0]


@require("restaurant", "view")
def orders_board(request):
    """Orders as cards (grid) or a table (list) with live filtering."""
    from django.core.paginator import Paginator
    from django.db.models import Count, Q
    from urllib.parse import urlencode
    cfg = ORDER_CFG
    view = request.GET.get("view") if request.GET.get("view") in ("grid", "list") else "grid"
    status, q = request.GET.get("status", ""), request.GET.get("q", "").strip()
    base = get_qs(cfg, request)
    counts = {r["status"]: r["n"] for r in base.values("status").annotate(n=Count("id"))}
    qs = base.prefetch_related("items__menu_item")
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(guest__first_name__icontains=q) | Q(guest__last_name__icontains=q) | Q(notes__icontains=q)
                       | Q(table__number__iexact=q) | Q(room__number__iexact=q))
    if status in dict(Order.STATUS):
        qs = qs.filter(status=status)
    page = Paginator(qs.order_by("-created_at"), page_size(request)).get_page(request.GET.get("page"))
    params = {k: v for k, v in request.GET.items() if k != "page" and v}
    ctx = {"cfg": cfg, "page": page, "rows": build_rows(cfg, page.object_list, request), "headers": [header(cfg.model, c) for c in cfg.columns],
           "view": view, "status": status, "q": q, "qs_params": urlencode(params), "qs_noper": urlencode({k: v for k, v in params.items() if k != "per"}), "per": page.paginator.per_page, "kpis": order_kpis(request, base),
           "chips": [("", "All", sum(counts.values()))] + [(k, l, counts.get(k, 0)) for k, l in Order.STATUS],
           "can_create": can(request.user, "restaurant", "manage")}
    tpl = "restaurant/_orders_results.html" if request.headers.get("x-requested-with") == "XMLHttpRequest" else "restaurant/orders.html"
    return render(request, tpl, ctx)


@require("restaurant", "manage")
def pos(request):
    """Shopping-style ordering screen: browse dishes (grid/list), build a cart, place the order."""
    from django.db.models import Count, Sum
    from billing.models import Payment
    from hospitality.models import Reservation
    org = request.org
    since = timezone.now() - timedelta(days=30)
    sold = {r["menu_item"]: r["q"] for r in OrderItem.objects.filter(organization=org, created_at__gte=since).exclude(order__status="cancelled")
            .values("menu_item").annotate(q=Sum("quantity"))}
    top = set(sorted(sold, key=sold.get, reverse=True)[:4])
    items = list(MenuItem.objects.filter(organization=org, is_available=True).select_related("category"))
    for m in items:
        m.sold, m.popular = sold.get(m.pk, 0), m.pk in top
    cats = [{"pk": c.pk, "name": c.name, "n": sum(1 for m in items if m.category_id == c.pk)} for c in MenuCategory.objects.filter(organization=org)]
    stays = {r.room_id: {"id": r.guest_id, "name": r.guest.full_name} for r in
             Reservation.objects.filter(organization=org, status="checked_in", room__isnull=False).select_related("guest")}
    rooms = [{"pk": r.pk, "label": f"{r.number} · {stays[r.pk]['name']}"} for r in selectors.inhouse_rooms(org).order_by("number") if r.pk in stays]
    inhouse = [{"pk": g.pk, "label": f"{g.full_name}" + "".join(f" · {r.room}" for r in g.reservations.filter(status="checked_in") if r.room_id)} for g in selectors.inhouse_guests(org).order_by("last_name")]
    return render(request, "restaurant/pos.html", {"items": items, "cats": [c for c in cats if c["n"]], "tables": RestaurantTable.objects.filter(organization=org),
                                                   "rooms": rooms, "room_guest": stays, "guests": inhouse, "methods": Payment.METHODS,
                                                   "order_types": Order.TYPES})


@require("restaurant", "manage")
@require_POST
def pos_submit(request):
    from decimal import Decimal
    from django.db import transaction
    from billing.models import Payment
    try:
        body = json.loads(request.body)
    except ValueError:
        return fail("Bad request")
    cart = body.get("items")
    if not isinstance(cart, list) or not cart or len(cart) > 60:
        return fail("Your cart is empty")
    otype = body.get("order_type")
    if otype not in dict(Order.TYPES):
        return fail("Choose an order type.")
    try:
        wanted = [(int(i.get("id")), int(i.get("qty"))) for i in cart]
    except (TypeError, ValueError, AttributeError):
        return fail("Invalid cart.")
    menu = {m.pk: m for m in MenuItem.objects.filter(organization=request.org, pk__in=[w[0] for w in wanted], is_available=True)}
    if any(mid not in menu or not 1 <= qty <= 50 for mid, qty in wanted):
        return fail("One of the dishes is no longer available.")

    from hospitality.models import Guest
    from hotels.models import Room

    def pick(model, key):
        val = body.get(key)
        if not val:
            return None
        return model.objects.filter(organization=request.org, pk=val).first() if str(val).isdigit() else None

    table, room, guest = pick(RestaurantTable, "table"), pick(Room, "room"), pick(Guest, "guest")
    res = None
    if room:                                   # services attach to the guest who is checked in to that room
        res = selectors.inhouse_reservations(request.org).filter(room=room).select_related("guest").first()
        if not res:
            return fail("That room has no checked-in guest.")
        guest = res.guest
    elif guest:
        res = selectors.inhouse_reservations(request.org).filter(guest=guest).first()
        if not res:
            return fail("This guest is not checked in.")
    if otype == "room_service" and not room:
        return fail("Choose a room for room service.")
    mode = body.get("settlement") if body.get("settlement") in ("folio", "pay_now") else ("folio" if res else "pay_now")
    if mode == "folio" and not res:
        return fail("Only checked-in guests can put an order on their final bill. Choose 'Pay now'.")
    method = body.get("pay_method") or "cash"
    if mode == "pay_now":
        if method not in dict(Payment.METHODS):
            return fail("Choose a payment method.")
        if method.startswith("momo") and not str(body.get("pay_phone") or "").strip():
            return fail("Enter the mobile money number.")
        try:
            bs.check_reference(body.get("pay_ref"))
        except ValueError as exc:
            return fail(str(exc))
    redirect_url = None
    with transaction.atomic():
        o = Order.objects.create(organization=request.org, order_type=otype, table=table if otype == "dine_in" else None, room=room if otype == "room_service" else None,
                                 guest=guest, reservation=res, notes=str(body.get("notes", ""))[:255])
        for mid, qty in wanted:
            OrderItem.objects.create(organization=request.org, order=o, menu_item=menu[mid], quantity=qty, price=menu[mid].price)
        if o.table_id:
            RestaurantTable.objects.filter(pk=o.table_id).update(status="occupied")
        inv = bs.bill_order(o)                  # either way the charge lands on a bill (the stay's folio or a walk-in invoice)
        if mode == "pay_now":
            amount = (o.total * (1 + Decimal(inv.tax_rate) / 100)).quantize(Decimal("0.01"))
            if method == "paystack":
                try:
                    _, redirect_url = bs.start_online_payment(inv, amount)
                except Exception as exc:
                    transaction.set_rollback(True)
                    return fail(str(exc) or "Could not start the online payment.", 502)
            else:
                bs.record_payment(inv, amount, method, str(body.get("pay_phone") or "").strip(), str(body.get("pay_ref") or "").strip())
    return ok(tr_fmt("Order {code} placed.", code=o.code), redirect=redirect_url or reverse("restaurant:order_detail", args=[o.pk]))
