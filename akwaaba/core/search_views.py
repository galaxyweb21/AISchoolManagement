from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from accounts.permissions import can


@login_required
@require_GET
def global_search(request):
    q = request.GET.get("q", "").strip()
    if not q or len(q) < 2:
        return JsonResponse({"results": []})

    org = request.org
    results = []

    # 1. Guests
    if can(request.user, "front_office", "view"):
        from hospitality.models import Guest
        for g in Guest.objects.filter(organization=org).filter(
            Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q)
        )[:4]:
            results.append({"type": "Guest", "icon": "bi-person", "label": g.full_name,
                            "sub": g.email or g.phone or "—",
                            "url": f"/hospitality/guests/?q={g.full_name}"})

    # 2. Invoices
    if can(request.user, "billing", "view"):
        from billing.models import Invoice
        for inv in Invoice.objects.filter(organization=org).filter(
            Q(number__icontains=q) | Q(customer_name__icontains=q)
        )[:4]:
            results.append({"type": "Invoice", "icon": "bi-receipt",
                            "label": f"{inv.number} · {inv.customer_name}",
                            "sub": f"Balance GH₵ {inv.balance:,.2f}",
                            "url": f"/billing/invoices/{inv.pk}/"})

    # 3. Reservations
    if can(request.user, "front_office", "view"):
        from hospitality.models import Reservation
        for r in Reservation.objects.filter(organization=org).filter(
            Q(code__icontains=q) | Q(guest__first_name__icontains=q) | Q(guest__last_name__icontains=q)
        ).select_related("guest")[:4]:
            results.append({"type": "Reservation", "icon": "bi-calendar-check",
                            "label": r.code,
                            "sub": f"{r.guest.full_name} · {r.check_in:%d %b}",
                            "url": f"/hospitality/reservations/?q={r.code}"})

    # 4. Events
    if can(request.user, "events", "view"):
        from event.models import Event
        for ev in Event.objects.filter(organization=org).filter(
            Q(name__icontains=q) | Q(client_name__icontains=q)
        )[:4]:
            results.append({"type": "Event", "icon": "bi-calendar-event",
                            "label": ev.name,
                            "sub": f"{ev.client_name} · {ev.start:%d %b}",
                            "url": f"/event/events/?q={ev.name}"})

    # 5. Menu items (POS quick add)
    if can(request.user, "restaurant", "view"):
        from restaurant.models import MenuItem
        for m in MenuItem.objects.filter(organization=org, is_available=True).filter(
            Q(name__icontains=q)
        )[:3]:
            results.append({"type": "Menu", "icon": "bi-egg-fried", "label": m.name,
                            "sub": f"GH₵ {m.price:,.2f}",
                            "url": f"/restaurant/menu/?q={m.name}"})

    return JsonResponse({"results": results})