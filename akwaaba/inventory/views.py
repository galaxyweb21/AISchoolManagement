from django.db.models import F

from core.crud import Crud, kpi, register

from .models import InventoryItem, StockMovement, Supplier


def inv_kpis(request, qs):
    val = sum(float(i.stock_value) for i in qs)
    return [kpi("SKUs", qs.count(), "bi-box-seam"), kpi("Stock value", round(val), "bi-cash-stack", "success", prefix="GH₵"),
            kpi("Low stock", qs.filter(quantity__lte=F("reorder_level"), quantity__gt=0).count(), "bi-exclamation-triangle", "warning"),
            kpi("Out of stock", qs.filter(quantity__lte=0).count(), "bi-x-octagon", "danger")]


CFGS = [
    register(Crud(model=InventoryItem, slug="items", app="inventory", title="Item", plural="Stock Items", icon="bi-box-seam", section="Inventory",
                  fields=["name", "sku", "category", "unit", "quantity", "reorder_level", "unit_cost", "supplier"],
                  columns=["name", "sku", "category", "quantity", "unit", "reorder_level", "unit_cost", "stock_value", "stock_status"],
                  search=["name", "sku"], filters=["category", "supplier"], select_related=["supplier"], order_by="name", kpis=inv_kpis)),
    register(Crud(model=StockMovement, slug="movements", app="inventory", title="Stock movement", plural="Stock Movements", icon="bi-arrow-left-right",
                  section="Inventory", fields=["item", "movement_type", "quantity", "note"], columns=["item", "movement_type", "quantity", "note", "created_at"],
                  search=["item__name", "note"], filters=["movement_type", "item"], select_related=["item"], allow_edit=False, allow_delete=False)),
    register(Crud(model=Supplier, slug="suppliers", app="inventory", title="Supplier", plural="Suppliers", icon="bi-truck", section="Inventory",
                  fields=["name", "contact_person", "email", "phone", "lead_time_days"], columns=["name", "contact_person", "email", "phone", "lead_time_days"],
                  search=["name", "contact_person"], order_by="name")),
]
