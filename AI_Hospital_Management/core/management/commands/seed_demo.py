import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import DoctorProfile, NurseProfile, PatientProfile
from patients.models import Patient
from appointments.models import Appointment
from clinical.models import Encounter, Diagnosis, Prescription, VitalSign
from billing.models import Invoice, InvoiceItem, Payment
from pharmacy.models import Medicine, MedicineBatch
from laboratory.models import LabTest

User = get_user_model()

DOCTORS = [
    ("john", "Smith", "Cardiology"),
    ("mary", "Johnson", "Pediatrics"),
    ("david", "Williams", "General Medicine"),
    ("sarah", "Brown", "Dermatology"),
]

PATIENTS = [
    ("James", "Anderson", "M", "1990-05-12", "O+"),
    ("Emma", "Thomas", "F", "1985-11-23", "A-"),
    ("Michael", "Jackson", "M", "1978-02-04", "B+"),
    ("Olivia", "White", "F", "1995-08-19", "AB+"),
    ("William", "Harris", "M", "2001-03-30", "O-"),
    ("Sophia", "Martin", "F", "1962-07-07", "A+"),
    ("Liam", "Thompson", "M", "1955-12-15", "B-"),
    ("Isabella", "Garcia", "F", "2010-09-21", "O+"),
    ("Noah", "Martinez", "M", "1988-04-11", "AB-"),
    ("Ava", "Rodriguez", "F", "1993-06-02", "A+"),
    ("Ethan", "Lee", "M", "1972-01-25", "B+"),
    ("Mia", "Walker", "F", "2018-10-10", "O+"),
]

MEDICINES = [
    ("Paracetamol", "Acetaminophen", "Analgesic", "tablet", "0.50"),
    ("Amoxicillin", "Amoxicillin", "Antibiotic", "capsule", "1.20"),
    ("Ibuprofen", "Ibuprofen", "NSAID", "tablet", "0.80"),
    ("Omeprazole", "Omeprazole", "PPI", "capsule", "1.50"),
    ("Metformin", "Metformin", "Antidiabetic", "tablet", "0.90"),
    ("Atorvastatin", "Atorvastatin", "Statin", "tablet", "1.80"),
    ("Salbutamol", "Albuterol", "Bronchodilator", "inhaler", "8.00"),
    ("Lisinopril", "Lisinopril", "ACE Inhibitor", "tablet", "1.10"),
]

LAB_TESTS = [
    ("Complete Blood Count", "CBC", "150.00", "blood"),
    ("Lipid Panel", "LIPID", "120.00", "blood"),
    ("HbA1c", "HBA1C", "90.00", "blood"),
    ("Urinalysis", "UA", "60.00", "urine"),
    ("Thyroid Panel", "TSH", "180.00", "blood"),
    ("Liver Function", "LFT", "160.00", "blood"),
]


class Command(BaseCommand):
    help = "Seed the database with demo data for testing charts and dashboards."

    def handle(self, *args, **options):
        random.seed(42)
        self.stdout.write("Seeding demo data...")

        # ---------- Doctors ----------
        doctors = []
        for i, (username, lastname, spec) in enumerate(DOCTORS):
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": username.title(),
                    "last_name": lastname,
                    "email": f"{username}.{lastname}@hospital.local",
                    "role": "DOCTOR",
                    "employee_id": f"DOC{i+1:04d}",
                    "phone": f"555-010{i}",
                    "is_staff": True,
                },
            )
            if created:
                user.set_password("demo12345")
                user.save()
            profile, _ = DoctorProfile.objects.get_or_create(
                user=user,
                defaults={
                    "specialization": spec,
                    "license_number": f"LIC-{i+1:05d}",
                    "years_of_experience": random.randint(5, 25),
                    "consultation_fee": Decimal(random.choice(["50.00", "80.00", "100.00"])),
                },
            )
            doctors.append(profile)
        self.stdout.write(f"  Doctors: {len(doctors)}")

        # ---------- Patients ----------
        patients = []
        for i, (fn, ln, gender, dob, blood) in enumerate(PATIENTS):
            p, created = Patient.objects.get_or_create(
                first_name=fn, last_name=ln, date_of_birth=dob,
                defaults={
                    "gender": gender,
                    "blood_group": blood,
                    "phone": f"555-02{i:02d}",
                    "email": f"{fn.lower()}.{ln.lower()}@example.com",
                    "address": f"{random.randint(1,999)} Demo St",
                    "allergies": random.choice(["", "Penicillin", "Peanuts", "None"]),
                    "chronic_conditions": random.choice(["", "Hypertension", "Diabetes T2", "Asthma"]),
                },
            )
            patients.append(p)
        self.stdout.write(f"  Patients: {len(patients)}")

        # ---------- Medicines + batches ----------
        medicines = []
        for name, generic, category, unit, price in MEDICINES:
            m, _ = Medicine.objects.get_or_create(
                name=name,
                defaults={
                    "generic_name": generic,
                    "category": category,
                    "unit": unit,
                    "unit_price": Decimal(price),
                    "reorder_level": 20,
                },
            )
            # Two batches per medicine with random quantities and expiry dates
            for b in range(2):
                MedicineBatch.objects.get_or_create(
                    medicine=m,
                    batch_number=f"B-{name[:3].upper()}-{b+1:02d}",
                    defaults={
                        "expiry_date": timezone.localdate() + timedelta(days=random.randint(20, 400)),
                        "quantity": random.randint(5, 200),
                    },
                )
            medicines.append(m)
        self.stdout.write(f"  Medicines: {len(medicines)}")

        # ---------- Lab tests ----------
        for name, code, price, sample in LAB_TESTS:
            LabTest.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "price": Decimal(price),
                    "sample_type": sample,
                },
            )
        self.stdout.write(f"  Lab tests: {len(LAB_TESTS)}")

        # ---------- Appointments across last 45 days ----------
        today = timezone.localdate()
        appt_count = 0
        for day_offset in range(0, 45):
            day = today - timedelta(days=day_offset)
            # 0–5 appointments per day
            n = random.randint(0, 5)
            for _ in range(n):
                patient = random.choice(patients)
                doctor = random.choice(doctors)
                hour = random.randint(9, 17)
                minute = random.choice([0, 15, 30, 45])
                scheduled = timezone.make_aware(
                    timezone.datetime(day.year, day.month, day.day, hour, minute)
                )
                # Skip if a conflict already exists at this doctor/slot
                if Appointment.objects.filter(doctor=doctor, scheduled_at=scheduled).exists():
                    continue

                status = random.choices(
                    ["SCHEDULED", "CHECKED_IN", "IN_PROGRESS", "COMPLETED", "CANCELLED", "NO_SHOW"],
                    weights=[15, 10, 5, 60, 5, 5],
                )[0]

                # Past appointments that "happened" get COMPLETED
                if day < today and status in ("SCHEDULED", "CHECKED_IN", "IN_PROGRESS"):
                    status = "COMPLETED"

                appt = Appointment.objects.create(
                    patient=patient,
                    doctor=doctor,
                    scheduled_at=scheduled,
                    duration_minutes=30,
                    status=status,
                    reason=random.choice([
                        "Routine checkup", "Follow-up", "Headache", "Chest pain",
                        "Fever", "Skin rash", "Diabetes review", "Blood pressure",
                    ]),
                )
                appt_count += 1

                # Create an encounter for completed appointments (~70% chance)
                if appt.status == "COMPLETED" and random.random() < 0.7:
                    self._make_encounter(appt, medicines)

        self.stdout.write(f"  Appointments: {appt_count}")
        self.stdout.write(self.style.SUCCESS("Seeding complete."))
        self.stdout.write("Demo doctor logins: john, mary, david, sarah — password: demo12345")

    # ---------------------------------------------------------
    def _make_encounter(self, appt, medicines):
        enc = Encounter.objects.create(
            patient=appt.patient,
            doctor=appt.doctor,
            appointment=appt,
            encounter_type=random.choice(["OP", "OP", "OP", "IP", "ER"]),
            chief_complaint=appt.reason,
            notes="Patient examined. Vitals stable.",
            closed_at=appt.scheduled_at + timedelta(minutes=30),
        )
        Encounter.objects.filter(pk=enc.pk).update(started_at=appt.scheduled_at)

        # Diagnosis
        Diagnosis.objects.create(
            encounter=enc,
            icd10_code=random.choice(["R51", "R05", "I10", "E11", "J45", "L20"]),
            description=random.choice([
                "Headache", "Cough", "Essential hypertension",
                "Type 2 diabetes mellitus", "Asthma", "Atopic dermatitis",
            ]),
            is_primary=True,
        )

        # Prescription
        med = random.choice(medicines)
        Prescription.objects.create(
            encounter=enc,
            medicine_name=med.name,
            dosage=random.choice(["1 tablet", "2 tablets", "5 ml"]),
            frequency=random.choice(["Once daily", "Twice daily", "Three times daily"]),
            duration_days=random.choice([3, 5, 7, 14]),
            instructions="Take with food.",
        )

        # Vitals
        VitalSign.objects.create(
            encounter=enc,
            temperature_c=Decimal(str(round(random.uniform(36.2, 38.5), 1))),
            heart_rate=random.randint(60, 110),
            blood_pressure=f"{random.randint(105, 145)}/{random.randint(65, 95)}",
            respiratory_rate=random.randint(12, 22),
            oxygen_saturation=random.randint(94, 100),
        )

        # Invoice with line items
        invoice = Invoice.objects.create(
            patient=appt.patient,
            encounter=enc,
            status=random.choices(["DRAFT", "SENT", "PAID", "PARTIAL"], weights=[1, 3, 5, 1])[0],
        )
        InvoiceItem.objects.create(
            invoice=invoice,
            service_code=f"CONSULT-{enc.encounter_type}",
            description="Consultation",
            quantity=1,
            unit_price=Decimal(random.choice(["50.00", "80.00", "100.00"])),
        )
        InvoiceItem.objects.create(
            invoice=invoice,
            service_code="LAB-CBC",
            description="Complete Blood Count",
            quantity=1,
            unit_price=Decimal("150.00"),
        )
        total = sum(i.subtotal for i in invoice.items.all())
        invoice.total_amount = total

        # Payment
        if invoice.status == "PAID":
            Payment.objects.create(
                invoice=invoice,
                amount=total,
                method=random.choice(["CASH", "CARD", "INS"]),
                reference=f"TXN-{random.randint(100000, 999999)}",
            )
            invoice.amount_paid = total
        elif invoice.status == "PARTIAL":
            partial = (total / 2).quantize(Decimal("0.01"))
            Payment.objects.create(
                invoice=invoice,
                amount=partial,
                method="CASH",
                reference=f"TXN-{random.randint(100000, 999999)}",
            )
            invoice.amount_paid = partial

        invoice.save(update_fields=["total_amount", "amount_paid"])