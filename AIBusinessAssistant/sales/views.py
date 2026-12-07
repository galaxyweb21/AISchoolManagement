"""
sales/views.py — POS, tax, discount, customers, receipts, refunds.

Design notes
============
- Every view resolves the active business via accounts.get_business(request)
  (which handles staff users, superusers, and missing profiles gracefully).
- The POS flow (sales()) is one atomic transaction. Anything that could
  fail mid-loop (stock unavailable, invalid product) raises
  InsufficientStockError to roll back cleanly and re-render with a
  user-friendly message.
- Refunds are proportional: tax_amount and discount_amount on the original
  sale are apportioned to the remaining items, not recomputed from scratch,
  so a partially refunded sale's `total` matches what was actually charged.
"""

import csv
import io
import json
import uuid
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.contenttypes.models import ContentType
from django.core.paginator import Paginator
from django.db import transaction
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import get_template, render_to_string
from django.utils import timezone
from django.views.decorators.http import require_POST

from xhtml2pdf import pisa

from accounts.get_business import get_business
from accounts.models import AuditLog
from business.models import Business
from catalog.models import Category
from inventory.models import Inventory, InventoryStockHistory

from .forms import SaleForm, TaxForm, DiscountForm
from .models import (
    Sale, SaleItem, Tax, Discount, Customer,
    Refund, RefundItem, SalesMetric,
)
from .utils import update_business_metrics


class InsufficientStockError(Exception):
    """Raised inside the sales() atomic block to trigger a clean rollback."""
    pass


def _get_client_ip(request):
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _parse_decimal(raw, default="0.00"):
    """Safely parse a decimal from user input, defaulting to `default`."""
    if raw in (None, "", "None"):
        return Decimal(default)
    try:
        return Decimal(str(raw))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal(default)


def _resolve_tax_for_sale(business, tax_id):
    """Return Tax instance matching id & business, or None."""
    if not tax_id:
        return None
    return Tax.objects.filter(id=tax_id, business=business, active=True).first()


def _resolve_discount_for_sale(business, discount_id):
    """Return Discount instance matching id & business & currently valid, or None."""
    if not discount_id:
        return None
    discount = Discount.objects.filter(
        id=discount_id, business=business, active=True
    ).first()
    if discount and discount.is_valid():
        return discount
    return None


# =============================================================
# BARCODE LOOKUP
# =============================================================
@login_required
def barcode_lookup(request):
    business = get_business(request)
    if not business:
        return JsonResponse({"success": False, "message": "No business assigned"}, status=400)

    barcode = (request.GET.get("barcode") or "").strip()
    if not barcode:
        return JsonResponse({"success": False, "message": "No barcode provided"}, status=400)

    product = Inventory.objects.filter(
        business=business, barcode=barcode, status="active"
    ).first()
    if not product:
        return JsonResponse({"success": False, "message": "Product not found"})

    return JsonResponse({
        "success": True,
        "product": {
            "id": product.id,
            "name": product.product_name,
            "price": float(product.selling_price),
            "stock": product.stock_quantity,
            "barcode": product.barcode,
        },
    })


# =============================================================
# TAX
# =============================================================
@login_required
def tax_list(request):
    business = get_business(request)
    search = (request.GET.get("search") or "").strip()

    tax_qs = Tax.objects.filter(business=business)
    if search:
        tax_qs = tax_qs.filter(name__icontains=search)

    tax_qs = tax_qs.order_by("name")
    page_obj = Paginator(tax_qs, 12).get_page(request.GET.get("page"))
    return render(request, "sales/tax_list.html", {
        "tax": page_obj,
        "page_obj": page_obj,
        "business": business,
        "search": search,
        "title": "Taxes",
    })


@login_required
@transaction.atomic
def tax(request):
    business = get_business(request)
    form = TaxForm()

    if request.method == "POST":
        form = TaxForm(request.POST)
        if form.is_valid():
            instance = form.save(commit=False)
            instance.business = business
            instance.save()

            AuditLog.objects.create(
                user=request.user,
                action="Add Tax",
                description=f"Added tax '{instance.name}' ({instance.tax_percentage}%).",
                content_type=ContentType.objects.get_for_model(Tax),
                object_id=instance.id,
                ip_address=_get_client_ip(request),
            )
            messages.success(request, "Tax saved successfully.")
            return redirect("tax_list")

    return render(request, "sales/tax.html", {
        "business": business,
        "form": form,
        "title": "Add Tax",
    })


@login_required
@transaction.atomic
def update_tax(request, pk):
    business = get_business(request)
    tax_obj = get_object_or_404(Tax, id=pk, business=business)
    form = TaxForm(instance=tax_obj)

    if request.method == "POST":
        form = TaxForm(request.POST, instance=tax_obj)
        if form.is_valid():
            instance = form.save()

            AuditLog.objects.create(
                user=request.user,
                action="Update Tax",
                description=f"Updated tax '{instance.name}' to {instance.tax_percentage}%.",
                content_type=ContentType.objects.get_for_model(Tax),
                object_id=instance.id,
                ip_address=_get_client_ip(request),
            )
            messages.success(request, "Tax updated successfully.")
            return redirect("tax_list")

    return render(request, "sales/tax.html", {
        "business": business,
        "form": form,
        "title": f"Update Tax — {tax_obj.name}",
    })


@login_required
@transaction.atomic
def delete_tax(request, pk):
    business = get_business(request)
    tax_obj = get_object_or_404(Tax, id=pk, business=business)

    AuditLog.objects.create(
        user=request.user,
        action="Delete Tax",
        description=f"Deleted tax '{tax_obj.name}' ({tax_obj.tax_percentage}%).",
        content_type=ContentType.objects.get_for_model(Tax),
        object_id=tax_obj.id,
        ip_address=_get_client_ip(request),
    )
    tax_obj.delete()

    messages.success(request, "Tax deleted successfully.")
    return redirect("tax_list")


# =============================================================
# DISCOUNTS
# =============================================================
@login_required
def discount_list(request):
    business = get_business(request)
    search = (request.GET.get("search") or "").strip()

    discounts = Discount.objects.filter(business=business)
    if search:
        discounts = discounts.filter(name__icontains=search)

    discounts = discounts.order_by("name")
    page_obj = Paginator(discounts, 12).get_page(request.GET.get("page"))
    return render(request, "sales/discount_list.html", {
        "discounts": page_obj,
        "page_obj": page_obj,
        "business": business,
        "search": search,
        "title": "Discounts",
    })


@login_required
@transaction.atomic
def discount(request):
    business = get_business(request)
    form = DiscountForm()

    if request.method == "POST":
        form = DiscountForm(request.POST)
        if form.is_valid():
            instance = form.save(commit=False)
            instance.business = business
            instance.save()

            AuditLog.objects.create(
                user=request.user,
                action="Add Discount",
                description=f"Added discount '{instance.name}' ({instance.percentage}%).",
                content_type=ContentType.objects.get_for_model(Discount),
                object_id=instance.id,
                ip_address=_get_client_ip(request),
            )
            messages.success(request, "Discount created successfully.")
            return redirect("discount_list")

    return render(request, "sales/discount.html", {
        "form": form,
        "business": business,
        "title": "Add Discount",
    })


@login_required
@transaction.atomic
def update_discount(request, pk):
    business = get_business(request)
    discount_obj = get_object_or_404(Discount, pk=pk, business=business)
    form = DiscountForm(instance=discount_obj)

    if request.method == "POST":
        form = DiscountForm(request.POST, instance=discount_obj)
        if form.is_valid():
            instance = form.save()

            AuditLog.objects.create(
                user=request.user,
                action="Update Discount",
                description=f"Updated discount '{instance.name}'.",
                content_type=ContentType.objects.get_for_model(Discount),
                object_id=instance.id,
                ip_address=_get_client_ip(request),
            )
            messages.success(request, "Discount updated successfully.")
            return redirect("discount_list")

    return render(request, "sales/discount.html", {
        "form": form,
        "business": business,
        "title": f"Update — {discount_obj.name}",
    })


@login_required
@transaction.atomic
def delete_discount(request, pk):
    business = get_business(request)
    discount_obj = get_object_or_404(Discount, pk=pk, business=business)

    AuditLog.objects.create(
        user=request.user,
        action="Delete Discount",
        description=f"Deleted discount '{discount_obj.name}'.",
        content_type=ContentType.objects.get_for_model(Discount),
        object_id=discount_obj.id,
        ip_address=_get_client_ip(request),
    )
    discount_obj.delete()

    messages.success(request, "Discount deleted successfully.")
    return redirect("discount_list")


# =============================================================
# POS — MAIN SALES VIEW
# =============================================================
@login_required
def sales(request):
    business = get_business(request)
    if not business:
        messages.error(request, "No business assigned to your account.")
        return redirect("user-login")

    today = timezone.now().date()

    # -------- KPI tile data (yesterday & today) --------
    today_sales_qs = Sale.objects.filter(
        business=business,
        status__in=["Completed", "Partially Refunded"],
        created_at__date=today,
    )
    today_orders_count = today_sales_qs.count()
    today_sales_total = (
        today_sales_qs.aggregate(total=Sum("total"))["total"] or Decimal("0.00")
    )


    # -------- Product browser (with optional search + pagination) --------
    search = (request.GET.get("search") or "").strip()
    products_qs = Inventory.objects.filter(business=business).order_by("-id")
    if search:
        products_qs = products_qs.filter(
            Q(product_name__icontains=search) | Q(barcode__icontains=search)
        )
    products_qs = products_qs.distinct()

    paginator = Paginator(products_qs, 12)
    products_page = paginator.get_page(request.GET.get("page", 1))

    # AJAX "load more" returns just the grid fragment.
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({
            "html": render_to_string(
                "sales/partials/product_grid.html",
                {"products": products_page},
                request=request,
            ),
            "has_next": products_page.has_next(),
            "next_page": (
                products_page.next_page_number() if products_page.has_next() else None
            ),
        })

    # -------- Tax / Discount / Category dropdowns --------
    taxes = Tax.objects.filter(business=business, active=True)
    discounts = [
        d for d in Discount.objects.filter(business=business, active=True) if d.is_valid()
    ]
    categories = Category.objects.filter(business=business, is_active=True).order_by("name")

    form = SaleForm()
    form.fields["customer"].queryset = (
        Customer.objects.filter(business=business).order_by("full_name")
    )
    form.fields["tax"].queryset = taxes
    form.fields["discount"].queryset = Discount.objects.filter(
        id__in=[d.id for d in discounts]
    )

    # -------- POST handler --------
    if request.method == "POST":
        form = SaleForm(request.POST)
        form.fields["customer"].queryset = (
            Customer.objects.filter(business=business).order_by("full_name")
        )
        form.fields["tax"].queryset = taxes
        form.fields["discount"].queryset = Discount.objects.filter(
            id__in=[d.id for d in discounts]
        )

        sale_type = request.POST.get("sale_type", "Completed")
        if sale_type not in ("Completed", "Proforma"):
            sale_type = "Completed"

        if not form.is_valid():
            messages.error(request, "Please correct the form errors.")
            return redirect("sales")

        product_ids = request.POST.getlist("product_id")
        quantities = request.POST.getlist("quantity")
        raw_amount_paid = request.POST.get("amount_paid", "0")

        if not product_ids:
            messages.error(request, "Please select at least one product.")
            return redirect("sales")

        try:
            with transaction.atomic():
                sale = form.save(commit=False)
                sale.business = business
                sale.staff = request.user
                sale.status = sale_type
                sale.subtotal = Decimal("0.00")
                sale.tax_amount = Decimal("0.00")
                sale.discount_amount = Decimal("0.00")
                sale.total = Decimal("0.00")
                sale.amount_paid = Decimal("0.00")
                sale.change = Decimal("0.00")
                sale.save()

                subtotal = Decimal("0.00")
                items_created = 0

                for pid, qty_raw in zip(product_ids, quantities):
                    try:
                        qty = int(qty_raw)
                    except (TypeError, ValueError):
                        continue
                    if qty <= 0:
                        continue

                    try:
                        product = Inventory.objects.select_for_update().get(
                            id=pid, business=business
                        )
                    except Inventory.DoesNotExist:
                        continue

                    if product.track_stock and qty > product.stock_quantity:
                        raise InsufficientStockError(
                            f"{product.product_name} only has {product.stock_quantity} in stock."
                        )

                    item_price = Decimal(str(product.selling_price))
                    item_cost = Decimal(str(product.cost_price))
                    item_total = item_price * qty
                    item_profit = (item_price - item_cost) * qty

                    SaleItem.objects.create(
                        sale=sale,
                        product=product,
                        quantity=qty,
                        price=item_price,
                        cost_price=item_cost,
                        total=item_total,
                        profit=item_profit,
                    )

                    # Deduct stock only for Completed sales of tracked products.
                    if sale.status == "Completed" and product.track_stock:
                        previous_stock = product.stock_quantity
                        product.stock_quantity = previous_stock - qty
                        product.save(update_fields=["stock_quantity", "updated_at"])

                        InventoryStockHistory.objects.create(
                            business=business,
                            inventory=product,
                            previous_stock=previous_stock,
                            quantity=-qty,
                            new_stock=product.stock_quantity,
                            action_type="sale",
                            reference_number=f"SALE-{sale.receipt_number}",
                            received_by=request.user,
                            remarks=f"Sale #{sale.receipt_number}",
                        )

                    subtotal += item_total
                    items_created += 1

                if items_created == 0:
                    raise InsufficientStockError("No valid products were selected.")

                # Tax
                tax_amount = Decimal("0.00")
                if sale.tax and sale.tax.active:
                    tax_amount = (
                        subtotal * Decimal(str(sale.tax.tax_percentage)) / Decimal("100")
                    )

                # Discount
                discount_amount = Decimal("0.00")
                if sale.discount and sale.discount.is_valid():
                    discount_amount = (
                        subtotal * Decimal(str(sale.discount.percentage)) / Decimal("100")
                    )

                grand_total = subtotal + tax_amount - discount_amount
                if grand_total < 0:
                    grand_total = Decimal("0.00")

                if sale.status == "Proforma":
                    amount_paid = Decimal("0.00")
                    change = Decimal("0.00")
                else:
                    amount_paid = _parse_decimal(raw_amount_paid)
                    if amount_paid < 0:
                        amount_paid = Decimal("0.00")
                    change = amount_paid - grand_total if amount_paid > grand_total else Decimal("0.00")

                sale.subtotal = subtotal
                sale.tax_amount = tax_amount
                sale.discount_amount = discount_amount
                sale.total = grand_total
                sale.amount_paid = amount_paid
                sale.change = change
                sale.save(update_fields=[
                    "subtotal", "tax_amount", "discount_amount",
                    "total", "amount_paid", "change",
                ])

                # Audit log INSIDE the atomic block — no orphans on rollback.
                AuditLog.objects.create(
                    user=request.user,
                    action=(
                        "Sale Completed"
                        if sale.status == "Completed"
                        else "Pro-forma Generated"
                    ),
                    description=(
                        f"{request.user.username} "
                        f"{'completed sale' if sale.status == 'Completed' else 'generated pro-forma'} "
                        f"#{(sale.receipt_number if sale.status == 'Completed' else sale.invoice_number)} "
                        f"Total: {sale.total} Items: {items_created}"
                    ),
                    content_type=ContentType.objects.get_for_model(Sale),
                    object_id=sale.id,
                    ip_address=_get_client_ip(request),
                )

                if sale.status == "Completed":
                    update_business_metrics(business, sale)

        except InsufficientStockError as e:
            messages.error(request, str(e))
            return redirect("sales")
        except Exception:
            messages.error(
                request,
                "Something went wrong while processing this sale. Please try again.",
            )
            return redirect("sales")

        if sale.status == "Completed":
            messages.success(
                request,
                f"Sale completed successfully. Receipt No: {sale.receipt_number}",
            )
            return redirect("pos_receipt", pk=sale.id)
        else:
            messages.success(
                request,
                f"Pro-forma invoice generated. Invoice No: {sale.invoice_number}",
            )
            return redirect("proforma_invoice", pk=sale.id)

    return render(request, "sales/sales.html", {
        "form": form,
        "business": business,
        "products": products_page,
        "search": search,
        "taxes": taxes,
        "discounts": discounts,
        "categories": categories,
        "title": "Enterprise POS",
        "today_orders_count": today_orders_count,
        "today_sales_total": today_sales_total,
    })


# =============================================================
# UPDATE SALE (edit existing)
# =============================================================
@login_required
@transaction.atomic
def update_sales(request, pk):
    business = get_business(request)
    sale = get_object_or_404(Sale, id=pk, business=business)
    form = SaleForm(instance=sale)

    if request.method == "POST":
        form = SaleForm(request.POST, instance=sale)
        if form.is_valid():
            instance = form.save(commit=False)
            instance.business = business
            instance.save()

            AuditLog.objects.create(
                user=request.user,
                action="Sale Updated",
                description=(
                    f"{request.user.username} updated sale "
                    f"#{instance.receipt_number}. New total: {instance.total}"
                ),
                content_type=ContentType.objects.get_for_model(Sale),
                object_id=instance.id,
                ip_address=_get_client_ip(request),
            )
            messages.success(request, "Sale updated successfully.")
            return redirect("view_sales")

    return render(request, "sales/sales.html", {
        "form": form,
        "queryset": sale,
        "business": business,
        "title": "Update Sale",
    })


# =============================================================
# REFUND
# =============================================================
@login_required
@transaction.atomic
def refund_sale(request, pk):
    business = get_business(request)
    sale = get_object_or_404(Sale, id=pk, business=business)

    if not sale.can_refund:
        messages.error(request, "Refund window has expired for this sale.")
        return redirect("view_sales")

    if request.method != "POST":
        return redirect("view_sales")

    sale_item_ids = request.POST.getlist("items")
    reason = (request.POST.get("reason") or "").strip()

    if not sale_item_ids:
        messages.error(request, "No items selected for refund.")
        return redirect("view_sales")

    refund = Refund.objects.create(
        sale=sale,
        business=business,
        processed_by=request.user,
        reason=reason,
    )

    for sale_item_id in sale_item_ids:
        sale_item = get_object_or_404(SaleItem, id=sale_item_id, sale=sale)

        raw_qty = request.POST.get(f"qty_{sale_item_id}", "1")
        try:
            qty = int(raw_qty)
        except (TypeError, ValueError):
            qty = 1

        remaining = sale_item.quantity - sale_item.refunded_quantity
        if qty <= 0 or qty > remaining:
            messages.error(
                request,
                f"Invalid refund quantity for {sale_item.product.product_name}.",
            )
            return redirect("view_sales")

        # Restore stock
        product = sale_item.product
        if product.track_stock:
            old_stock = product.stock_quantity
            product.stock_quantity = old_stock + qty
            product.save(update_fields=["stock_quantity", "updated_at"])

            InventoryStockHistory.objects.create(
                business=business,
                inventory=product,
                previous_stock=old_stock,
                quantity=qty,
                new_stock=product.stock_quantity,
                action_type="returned",
                reference_number=f"REFUND-{sale.receipt_number}",
                received_by=request.user,
                remarks=reason or f"Refund against #{sale.receipt_number}",
            )

        sale_item.refunded_quantity += qty
        sale_item.save(update_fields=["refunded_quantity"])

        RefundItem.objects.create(
            refund=refund,
            sale_item=sale_item,
            quantity=qty,
            unit_price=sale_item.price,
        )

    # Recompute remaining sale total, proportional to original tax/discount.
    remaining_subtotal = Decimal("0.00")
    for item in sale.items.all():
        remaining_qty = item.quantity - item.refunded_quantity
        if remaining_qty <= 0:
            continue
        remaining_subtotal += item.price * remaining_qty

    if sale.subtotal and sale.subtotal > 0:
        tax_rate = sale.tax_amount / sale.subtotal
        discount_rate = sale.discount_amount / sale.subtotal
    else:
        tax_rate = Decimal("0.00")
        discount_rate = Decimal("0.00")

    remaining_tax = remaining_subtotal * tax_rate
    remaining_discount = remaining_subtotal * discount_rate
    remaining_total = remaining_subtotal + remaining_tax - remaining_discount
    if remaining_total < 0:
        remaining_total = Decimal("0.00")

    sale.subtotal = remaining_subtotal
    sale.tax_amount = remaining_tax
    sale.discount_amount = remaining_discount
    sale.total = remaining_total

    total_items = sum(i.quantity for i in sale.items.all())
    total_refunded = sum(i.refunded_quantity for i in sale.items.all())

    if total_refunded == 0:
        sale.status = "Completed"
    elif total_refunded < total_items:
        sale.status = "Partially Refunded"
    else:
        sale.status = "Refunded"
        # Fully refunded → no cash remains with the shop.
        sale.amount_paid = Decimal("0.00")
        sale.change = Decimal("0.00")

    sale.refund_date = timezone.now()
    sale.save(update_fields=[
        "subtotal", "tax_amount", "discount_amount", "total",
        "amount_paid", "change", "status", "refund_date",
    ])

    AuditLog.objects.create(
        user=request.user,
        action="Sale Refunded",
        description=(
            f"{request.user.username} processed refund for sale "
            f"#{sale.receipt_number}. Status: {sale.status}. "
            f"Remaining total: {sale.total}"
            + (f" | Reason: {reason}" if reason else "")
        ),
        content_type=ContentType.objects.get_for_model(Sale),
        object_id=sale.id,
        ip_address=_get_client_ip(request),
    )

    messages.success(request, "Refund processed successfully.")
    return redirect("view_sales")


# =============================================================
# SALES HISTORY
# =============================================================
@login_required
def view_sales(request):
    business = get_business(request)
    tab = (request.GET.get("tab") or "all").strip()
    search = (request.GET.get("search") or "").strip()

    sales_qs = (
        Sale.objects.filter(business=business)
        .select_related("customer")
        .prefetch_related("items", "items__product")
        .order_by("-id")
    )

    if search:
        sales_qs = sales_qs.filter(
            Q(receipt_number__icontains=search)
            | Q(invoice_number__icontains=search)
            | Q(customer__full_name__icontains=search)
        )

    if tab == "completed":
        sales_qs = sales_qs.filter(status="Completed")
    elif tab == "refunded":
        sales_qs = sales_qs.filter(status="Refunded")
    elif tab == "partial":
        sales_qs = sales_qs.filter(status="Partially Refunded")
    elif tab == "proforma":
        sales_qs = sales_qs.filter(status="Proforma")
    else:
        # "all" excludes pro-forma (unpaid / quote documents)
        sales_qs = sales_qs.exclude(status="Proforma")

    total_revenue = Decimal("0.00")
    total_profit = Decimal("0.00")

    for sale in sales_qs:
        remaining_items = 0
        live_profit = Decimal("0.00")
        for item in sale.items.all():
            remaining_qty = item.quantity - item.refunded_quantity
            if remaining_qty > 0:
                remaining_items += remaining_qty
                live_profit += (item.price - item.cost_price) * remaining_qty
        sale.remaining_items = remaining_items
        sale.live_profit = live_profit

        if sale.status in ("Completed", "Partially Refunded"):
            total_revenue += sale.total
            total_profit += live_profit

    paginator = Paginator(sales_qs, 15)
    sales_page = paginator.get_page(request.GET.get("page"))

    return render(request, "sales/view_sales.html", {
        "sales": sales_page,
        "search": search,
        "tab": tab,
        "total_sales": sales_qs.count(),
        "total_revenue": total_revenue,
        "total_profit": total_profit,
        "completed_sales_count": Sale.objects.filter(business=business, status="Completed").count(),
        "refunded_sales_count": Sale.objects.filter(business=business, status="Refunded").count(),
        "partial_refund_sales_count": Sale.objects.filter(business=business, status="Partially Refunded").count(),
        "proforma_sales_count": Sale.objects.filter(business=business, status="Proforma").count(),
        "business": business,
        "title": "Sales History",
    })


# =============================================================
# CUSTOMERS
# =============================================================
@login_required
def customers(request):
    business = get_business(request)
    search = (request.GET.get("search") or "").strip()

    qs = Customer.objects.filter(business=business).order_by("full_name")
    if search:
        qs = qs.filter(
            Q(full_name__icontains=search)
            | Q(phone__icontains=search)
            | Q(email__icontains=search)
        )

    total_customers = qs.count()
    with_email = qs.exclude(email__isnull=True).exclude(email="").count()
    with_phone = qs.exclude(phone__isnull=True).exclude(phone="").count()

    paginator = Paginator(qs, 15)
    page = paginator.get_page(request.GET.get("page"))

    return render(request, "sales/customers.html", {
        "cust": page,
        "customer_queryset": qs,
        "search": search,
        "business": business,
        "total_customers": total_customers,
        "customers_with_email": with_email,
        "customers_with_phone": with_phone,
        "title": f"{business.name} — Customers" if business else "Customers",
    })


@login_required
@transaction.atomic
def check_or_create_customer(request):
    if request.method != "POST":
        return JsonResponse({"status": "error", "message": "Invalid method"}, status=405)

    business = get_business(request)
    if not business:
        return JsonResponse({"status": "error", "message": "No business"}, status=400)

    name = (request.POST.get("name") or "").strip()
    phone = (request.POST.get("phone") or "").strip()
    email = (request.POST.get("email") or "").strip()

    if not phone and not email:
        return JsonResponse({"status": "error", "message": "Phone or email is required."})

    customer = None
    if phone:
        customer = Customer.objects.filter(business=business, phone=phone).first()
    if not customer and email:
        customer = Customer.objects.filter(business=business, email=email).first()

    if customer:
        return JsonResponse({
            "status": "exists",
            "customer_id": customer.id,
            "customer_name": customer.full_name,
            "message": "Existing customer selected.",
        })

    customer = Customer.objects.create(
        business=business,
        full_name=name or "Walk-in Customer",
        phone=phone,
        email=email,
    )

    AuditLog.objects.create(
        user=request.user,
        action="Customer Created",
        description=(
            f"{request.user.username} created customer "
            f"'{customer.full_name}' (Phone: {customer.phone or 'N/A'})"
        ),
        content_type=ContentType.objects.get_for_model(Customer),
        object_id=customer.id,
        ip_address=_get_client_ip(request),
    )

    return JsonResponse({
        "status": "created",
        "customer_id": customer.id,
        "customer_name": customer.full_name,
        "message": "Customer created successfully.",
    })


@login_required
@transaction.atomic
def update_customer(request, pk):
    business = get_business(request)
    customer = get_object_or_404(Customer, id=pk, business=business)

    if request.method != "POST":
        return redirect("customers")

    full_name = (request.POST.get("full_name") or "").strip()
    phone = (request.POST.get("phone") or "").strip()
    email = (request.POST.get("email") or "").strip()
    address = (request.POST.get("address") or "").strip()

    if not full_name:
        messages.error(request, "Customer name is required.")
        return redirect("customers")

    if phone and Customer.objects.filter(business=business, phone=phone).exclude(id=customer.id).exists():
        messages.error(request, "Phone number already exists.")
        return redirect("customers")

    if email and Customer.objects.filter(business=business, email=email).exclude(id=customer.id).exists():
        messages.error(request, "Email already exists.")
        return redirect("customers")

    customer.full_name = full_name
    customer.phone = phone
    customer.email = email
    customer.address = address
    customer.save()

    AuditLog.objects.create(
        user=request.user,
        action="Customer Updated",
        description=(
            f"{request.user.username} updated customer "
            f"'{customer.full_name}' (ID: {customer.id})"
        ),
        content_type=ContentType.objects.get_for_model(Customer),
        object_id=customer.id,
        ip_address=_get_client_ip(request),
    )

    messages.success(request, "Customer updated successfully.")
    return redirect("customers")


@login_required
@transaction.atomic
def delete_customer(request, pk):
    business = get_business(request)
    customer = get_object_or_404(Customer, id=pk, business=business)

    if Sale.objects.filter(customer=customer).exists():
        messages.error(request, "Cannot delete customer with sales history.")
        return redirect("customers")

    AuditLog.objects.create(
        user=request.user,
        action="Customer Deleted",
        description=(
            f"{request.user.username} deleted customer '{customer.full_name}' "
            f"(Phone: {customer.phone or 'N/A'})"
        ),
        content_type=ContentType.objects.get_for_model(Customer),
        object_id=customer.id,
        ip_address=_get_client_ip(request),
    )
    customer.delete()

    messages.success(request, "Customer deleted successfully.")
    return redirect("customers")


@login_required
def customers_purchase(request, pk):
    business = get_business(request)
    customer = get_object_or_404(Customer, id=pk, business=business)

    tab = (request.GET.get("tab") or "all").strip()
    search = (request.GET.get("search") or "").strip()

    qs = (
        Sale.objects.filter(business=business, customer=customer)
        .select_related("customer")
        .prefetch_related("items", "items__product")
        .order_by("-id")
    )
    if search:
        qs = qs.filter(
            Q(receipt_number__icontains=search)
            | Q(invoice_number__icontains=search)
        )

    if tab == "completed":
        qs = qs.filter(status="Completed")
    elif tab == "refunded":
        qs = qs.filter(status="Refunded")

    total_revenue = Decimal("0.00")
    total_profit = Decimal("0.00")
    total_count = 0
    completed_count = 0
    refunded_count = 0

    for sale in qs:
        remaining_items = 0
        live_profit = Decimal("0.00")
        for item in sale.items.all():
            remaining = item.quantity - item.refunded_quantity
            if remaining > 0:
                remaining_items += remaining
                live_profit += (item.price - item.cost_price) * remaining
        sale.remaining_items = remaining_items
        sale.live_profit = live_profit

        if sale.status == "Refunded":
            refunded_count += 1
            continue
        total_count += 1
        completed_count += 1
        total_revenue += sale.total
        total_profit += live_profit

    paginator = Paginator(qs, 15)
    page = paginator.get_page(request.GET.get("page"))

    return render(request, "sales/customers_purchase.html", {
        "sales": page,
        "customer": customer,
        "search": search,
        "tab": tab,
        "total_sales": total_count,
        "total_revenue": total_revenue,
        "total_profit": total_profit,
        "completed_sales_count": completed_count,
        "refunded_sales_count": refunded_count,
        "business": business,
        "title": f"{customer.full_name} — Purchases",
    })


# =============================================================
# RECEIPT
# =============================================================
@login_required
def pos_receipt(request, pk):
    business = get_business(request)
    sale = get_object_or_404(
        Sale.objects.select_related("customer", "tax", "discount").prefetch_related("items", "items__product"),
        id=pk, business=business,
    )
    sale_items = sale.items.all()

    total_items = 0
    total_refunded = 0
    for item in sale_items:
        total_items += item.quantity
        total_refunded += item.refunded_quantity or 0

    if sale.status == "Proforma":
        computed_status = "Proforma"
    elif total_refunded == total_items and total_items > 0:
        computed_status = "Refunded"
    elif total_refunded > 0:
        computed_status = "Partially Refunded"
    elif sale.amount_paid >= sale.total:
        computed_status = "Completed"
    else:
        computed_status = "Pending"

    subtotal = sale.subtotal or Decimal("0.00")
    tax_amount = sale.tax_amount or Decimal("0.00")
    discount_amount = sale.discount_amount or Decimal("0.00")

    return render(request, "sales/receipt.html", {
        "sale": sale,
        "sale_items": sale_items,
        "subtotal": subtotal,
        "tax_amount": tax_amount,
        "discount_amount": discount_amount,
        "computed_status": computed_status,
        "title": "Pro-forma Invoice" if sale.status == "Proforma" else "POS Receipt",
    })


@login_required
def proforma_invoice(request, pk):
    business = get_business(request)
    sale = get_object_or_404(
        Sale.objects.select_related("customer", "tax", "discount").prefetch_related("items", "items__product"),
        id=pk, business=business, status="Proforma",
    )
    sale_items = sale.items.all()

    return render(request, "sales/proforma_invoice.html", {
        "sale": sale,
        "sale_items": sale_items,
        "subtotal": sale.subtotal or Decimal("0.00"),
        "tax_amount": sale.tax_amount or Decimal("0.00"),
        "discount_amount": sale.discount_amount or Decimal("0.00"),
        "title": "Pro-forma Invoice",
    })


# =============================================================
# SALE DETAIL (for drawer / refund flow)
# =============================================================
@login_required
def sale_detail_api(request, pk):
    business = get_business(request)
    sale = get_object_or_404(
        Sale.objects.select_related("customer").prefetch_related(
            "items__product",
            "refund_set__items__sale_item__product",
        ),
        id=pk, business=business,
    )

    items = []
    for item in sale.items.all():
        remaining_qty = item.quantity - item.refunded_quantity
        items.append({
            "id": item.id,
            "name": item.product.product_name,
            "qty": item.quantity,
            "refunded_qty": item.refunded_quantity,
            "remaining_qty": remaining_qty,
            "can_refund": remaining_qty > 0,
            "is_fully_refunded": remaining_qty == 0,
            "price": float(item.price),
            "total": float(item.total),
        })

    refunds = []
    for refund in sale.refund_set.all().order_by("-created_at"):
        refunds.append({
            "id": refund.id,
            "date": refund.created_at.strftime("%d %b %Y %H:%M"),
            "processed_by": refund.processed_by.username if refund.processed_by else "-",
            "reason": refund.reason or "-",
            "items": [
                {
                    "name": ri.sale_item.product.product_name,
                    "qty": ri.quantity,
                    "unit_price": float(ri.unit_price),
                    "total": float(ri.unit_price * ri.quantity),
                }
                for ri in refund.items.all()
            ],
        })

    return JsonResponse({
        "id": sale.id,
        "receipt": sale.receipt_number,
        "invoice": sale.invoice_number,
        "customer": sale.customer.full_name if sale.customer else "Walk-in Customer",
        "subtotal": float(sale.subtotal),
        "tax_amount": float(sale.tax_amount),
        "discount_amount": float(sale.discount_amount),
        "total": float(sale.total),
        "paid": float(sale.amount_paid),
        "change": float(sale.change),
        "status": sale.status,
        "payment_method": sale.payment_method,
        "date": sale.created_at.strftime("%d %b %Y %H:%M"),
        "refund_date": sale.refund_date.strftime("%d %b %Y %H:%M") if sale.refund_date else None,
        "created_at": sale.created_at.strftime("%d %b %Y %H:%M"),
        "can_refund": sale.can_refund,
        "items": items,
        "refunds": refunds,
        "total_profit": float(sale.total_profit),
    })


# =============================================================
# PDF EXPORTS
# =============================================================
@login_required
def sale_pdf_view(request, sale_id):
    business = get_business(request)
    sale = get_object_or_404(
        Sale.objects.select_related("customer", "tax", "discount").prefetch_related("items", "items__product"),
        id=sale_id, business=business,
    )

    html = render_to_string("sales/sale_pdf.html", {"sale": sale})
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="SALE-{sale.receipt_number}.pdf"'

    pisa_status = pisa.CreatePDF(html, dest=response, encoding="UTF-8")
    if pisa_status.err:
        return HttpResponse("Error generating PDF", status=500)
    return response


@login_required
def sales_report_pdf(request):
    business = get_business(request)
    tab = (request.GET.get("tab") or "all").strip()

    sales_qs = (
        Sale.objects.filter(business=business)
        .select_related("customer")
        .prefetch_related("items")
        .order_by("-created_at")
    )
    if tab == "completed":
        sales_qs = sales_qs.filter(status="Completed")
    elif tab == "refunded":
        sales_qs = sales_qs.filter(status="Refunded")
    else:
        sales_qs = sales_qs.exclude(status="Proforma")

    total_revenue = Decimal("0.00")
    total_profit = Decimal("0.00")
    for sale in sales_qs:
        if sale.status in ("Completed", "Partially Refunded"):
            total_revenue += sale.total
        for item in sale.items.all():
            remaining = item.quantity - item.refunded_quantity
            if remaining > 0:
                total_profit += (item.price - item.cost_price) * remaining

    template = get_template("sales/sales_report_pdf.html")
    html = template.render({
        "business": business,
        "sales": sales_qs,
        "tab": tab,
        "total_revenue": total_revenue,
        "total_profit": total_profit,
        "user": request.user,
    })

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="sales-report.pdf"'
    pisa_status = pisa.CreatePDF(html, dest=response)
    if pisa_status.err:
        return HttpResponse("PDF generation error", status=500)
    return response