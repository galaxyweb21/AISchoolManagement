from django.contrib.auth.decorators import login_required
from accounts.permissions import can, link_if, require
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from core.crud import Crud, fail, kpi, ok, register

from billing import services as bs
from core.i18n import tr_fmt
from hospitality import selectors

from .models import LaundryOrder, LaundryPriceItem


def ld_kpis(request, qs):
    return [kpi("Orders", qs.count(), "bi-basket"), kpi("In process", qs.filter(status__in=("washing", "drying", "ironing")).count(), "bi-water", "primary"),
            kpi("Ready for delivery", qs.filter(status="ready").count(), "bi-bag-check", "success"),
            kpi("Express", qs.filter(express=True).exclude(status="delivered").count(), "bi-lightning-charge", "warning"),
            kpi("Revenue", round(sum(float(o.price) for o in qs)), "bi-cash", "info", prefix="GH₵")]


CFGS = [
    register(Crud(model=LaundryOrder, slug="orders", app="laundry", title="Laundry order", plural="Laundry Orders", icon="bi-basket2",
                  section="Housekeeping & Laundry", fields=["order_type", "guest", "room", "description", "pieces", "weight_kg", "express", "price", "status", "due_at"],
                  columns=["reference", "order_type", "guest", "room", "pieces", "express", "price", "billing", "status", "due_at"], choice_filters={"guest": selectors.guest_choices, "room": selectors.room_choices}, search=["reference", "description", "guest__last_name"],
                  filters=["status", "order_type"], select_related=["guest", "room"], kpis=ld_kpis,
                  actions=[{"label": "Next stage", "url_name": "advance", "icon": "bi-arrow-right-circle", "color": "primary", "when": lambda o: o.status != "delivered"},
                           {"label": "Add to final bill", "url_name": "bill", "icon": "bi-receipt", "color": "secondary", "when": lambda o: not o.invoice_id and o.price > 0}])),
    register(Crud(model=LaundryPriceItem, slug="prices", app="laundry", title="Price item", plural="Laundry Prices", icon="bi-tags",
                  section="Housekeeping & Laundry", fields=["name", "category", "price"], columns=["name", "category", "price"], search=["name"], order_by="name")),
]


@login_required
@require_POST
@require("laundry", "manage")
def advance(request, pk):
    o = get_object_or_404(LaundryOrder, pk=pk, organization=request.org)
    i = LaundryOrder.FLOW.index(o.status)
    if i >= len(LaundryOrder.FLOW) - 1:
        return fail("Already delivered.")
    o.status = LaundryOrder.FLOW[i + 1]
    o.save()
    return ok(f"{o.reference} → {o.get_status_display()}")


@login_required
@require_POST
@require("laundry", "manage")
def bill(request, pk):
    from django.urls import reverse
    from accounts.permissions import link_if
    lo = get_object_or_404(LaundryOrder, pk=pk, organization=request.org)
    if lo.invoice_id or lo.price <= 0:
        return fail("This order is already billed or has no price.")
    inv = bs.bill_laundry(lo)
    return ok(tr_fmt("Added to invoice {number}.", number=inv.number), **link_if(request.user, "billing", reverse("billing:invoice_detail", args=[inv.pk])))
