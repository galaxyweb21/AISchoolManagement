from decimal import Decimal

from .models import Invoice, InvoiceItem

DEFAULT_RATES = {
    "OP": Decimal("50.00"),   # outpatient consult
    "IP": Decimal("200.00"),  # inpatient day
    "ER": Decimal("150.00"),
    "TM": Decimal("30.00"),
}


def create_invoice_for_encounter(encounter):
    """Generate an invoice from an encounter with line items."""
    rate = DEFAULT_RATES.get(encounter.encounter_type, Decimal("50.00"))
    invoice = Invoice.objects.create(
        patient=encounter.patient,
        encounter=encounter,
        status=Invoice.Status.DRAFT,
    )

    InvoiceItem.objects.create(
        invoice=invoice,
        service_code=f"CONSULT-{encounter.encounter_type}",
        description=f"{encounter.get_encounter_type_display()} consultation",
        quantity=1,
        unit_price=rate,
    )

    for lab in encounter.lab_orders.all():
        InvoiceItem.objects.create(
            invoice=invoice,
            service_code=f"LAB-{lab.test.code}",
            description=f"Lab: {lab.test.name}",
            quantity=1,
            unit_price=lab.test.price,
        )

    invoice.total_amount = sum((i.subtotal for i in invoice.items.all()), Decimal("0.00"))
    invoice.save(update_fields=["total_amount"])
    return invoice