from core.crud import Crud, register

from .models import Department, Organization

CFGS = [
    register(Crud(model=Organization, slug="profile", app="organization", title="Organization", plural="Organization Profile",
                  icon="bi-building-gear", section="Administration", allow_create=False, allow_delete=False,
                  fields=["name", "email", "phone", "address", "city", "country", "currency", "tax_rate", "email_clients", "email_staff", "public_price_lists", "checkout_reminder_minutes"],
                  columns=["name", "email", "city", "currency", "tax_rate", "plan"],
                  queryset=lambda r: Organization.objects.filter(pk=r.org.pk))),
    register(Crud(model=Department, slug="departments", app="organization", title="Department", plural="Departments",
                  icon="bi-diagram-3", section="Administration", fields=["name", "head_name", "description"],
                  columns=["name", "head_name", "description"], search=["name", "head_name"], order_by="name")),
]
