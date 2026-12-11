"""Populate a realistic demo organization (hotel + events + F&B) and run the AI engine."""
import random
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from ai_engine.insights import run_all
from billing.models import Invoice, InvoiceItem, Payment
from billing.services import invoice_for_reservation
from event.models import Event, EventAttendee, EventVendor, Venue
from hospitality.models import Feedback, Guest, GuestRequest, Reservation
from hotels.models import Hotel, Room, RoomType
from housekeeping.models import HousekeepingTask, MaintenanceRequest
from inventory.models import InventoryItem, StockMovement, Supplier
from laundry.models import LaundryOrder, LaundryPriceItem
from organization.models import Department, Organization
from restaurant.models import MenuCategory, MenuItem, Order, OrderItem, RestaurantTable

FIRST = ["Kwame", "Ama", "Kofi", "Abena", "Yaw", "Akosua", "Kojo", "Efua", "Nana", "Esi", "John", "Sarah", "Michael", "Aisha", "Chidi", "Fatima", "David", "Grace", "Samuel", "Linda"]
LAST = ["Mensah", "Owusu", "Boateng", "Asante", "Adjei", "Osei", "Agyeman", "Darko", "Smith", "Johnson", "Okafor", "Bello", "Tetteh", "Quaye", "Amoah"]
GOOD = ["Wonderful stay, the staff were friendly and the room was spotless.", "Amazing breakfast and a very comfortable bed. Highly recommend!",
        "Excellent service at reception, check-in was quick and smooth.", "Loved the pool and the relaxing atmosphere. Great value."]
BAD = ["The room was dirty and the AC was broken. Very disappointing.", "Slow service at the restaurant and the food was cold.",
       "Noisy at night and the staff were rude at check-out.", "Overpriced for the poor quality. Bathroom smelly."]
MID = ["Decent room, average breakfast.", "Location is fine, nothing special."]


class Command(BaseCommand):
    help = "Create demo data. Login: admin / admin12345"

    def handle(self, *a, **k):
        from django.conf import settings
        settings.SEEDING = True            # demo payments must not queue receipt emails to fake guests
        try:
            return self._seed()
        finally:
            settings.SEEDING = False

    def _seed(self):
        random.seed(7)
        if Organization.objects.filter(slug="akwaaba-demo").exists():
            self.stdout.write("Demo already seeded (login: admin / admin12345).")
            return
        org = Organization.objects.create(name="Akwaaba Demo Hotels", slug="akwaaba-demo", email="hello@akwaaba.demo", city="Accra", phone="+233 30 000 0000")
        mk = lambda m, **kw: m.objects.create(organization=org, **kw)
        admin = User.objects.create_superuser("admin", "admin@akwaaba.demo", "admin12345", organization=org, role="admin", first_name="Ama", last_name="Mensah")
        for u, r in [("manager", "manager"), ("frontdesk", "front_desk"), ("chef", "restaurant"), ("events", "events"), ("finance", "finance")]:
            User.objects.create_user(u, f"{u}@akwaaba.demo", "demo12345", organization=org, role=r, first_name=u.title())
        hk = [User.objects.create_user(f"hk{i}", f"hk{i}@akwaaba.demo", "demo12345", organization=org, role="housekeeping", first_name=n) for i, n in enumerate(["Abena", "Efua", "Kojo"])]
        from billing.models import Discount
        from datetime import date as _d, timedelta as _td
        for nm, code, kind, val, scope, mn, auto, days in [("Early Bird", "", "percent", 10, "room", 2, True, 60), ("Long Stay (5+ nights)", "", "percent", 15, "room", 5, True, 90),
                                                           ("Welcome back", "WELCOME5", "percent", 5, "all", 0, False, 120), ("Event launch offer", "EVENT100", "fixed", 1000, "event", 0, False, 45),
                                                           ("Black Friday (expired)", "BF2025", "percent", 20, "all", 0, False, -30)]:
            Discount.objects.create(organization=org, name=nm, code=code, kind=kind, value=val, applies_to=scope, min_nights=mn, auto_apply=auto,
                                    start_date=_d.today() - _td(days=abs(days) if days < 0 else 5) - (_td(days=30) if days < 0 else _td(0)), end_date=_d.today() + _td(days=days))
        for d in ["Front Office", "Housekeeping", "Food & Beverage", "Events", "Finance"]:
            mk(Department, name=d)
        hotel = mk(Hotel, name="Akwaaba Grand Accra", city="Accra", address="Independence Ave", star_rating=5, phone="+233 30 111 2222")
        types = [mk(RoomType, hotel=hotel, name=n, base_rate=r, max_occupancy=o, bed_type=b) for n, r, o, b in
                 [("Standard", 650, 2, "Queen"), ("Deluxe", 950, 3, "King"), ("Executive Suite", 1600, 4, "King + Sofa")]]
        rooms = []
        for i in range(24):
            rt = types[0] if i < 12 else types[1] if i < 20 else types[2]
            rooms.append(mk(Room, hotel=hotel, room_type=rt, number=str(101 + i + (i // 8) * 92), floor=i // 8 + 1))
        guests = [mk(Guest, first_name=random.choice(FIRST), last_name=random.choice(LAST), email=f"guest{i}@mail.com", phone=f"+23324{random.randint(1000000, 9999999)}",
                     nationality=random.choice(["Ghanaian", "Nigerian", "British", "American"]), vip=i % 9 == 0) for i in range(36)]
        today = date.today()
        for i in range(150):                      # history + future bookings
            start = today + timedelta(days=random.randint(-90, 35))
            n = random.randint(1, 5)
            rt = random.choices(types, [5, 3, 1])[0]
            past = start + timedelta(days=n) <= today
            st = "checked_out" if past else ("checked_in" if start <= today else random.choice(["confirmed", "confirmed", "pending"]))
            if past and random.random() < .07: st = "cancelled"
            if past and random.random() < .04: st = "no_show"
            r = mk(Reservation, guest=random.choice(guests), hotel=hotel, room_type=rt, check_in=start, check_out=start + timedelta(days=n), status=st,
                   source=random.choice(["direct", "ota", "ota", "phone", "corporate", "walk_in"]), rate=Decimal(rt.base_rate) * Decimal(str(round(random.uniform(.9, 1.25), 2))),
                   deposit=random.choice([0, 0, 200]), adults=random.randint(1, 3))
            Reservation.objects.filter(pk=r.pk).update(created_at=timezone.now() - timedelta(days=random.randint(1, 60)))
            if st in ("checked_in", "checked_out"):
                room = random.choice([x for x in rooms if x.room_type_id == rt.id]); Reservation.objects.filter(pk=r.pk).update(room=room)
                if st == "checked_out":
                    r.refresh_from_db(); inv = invoice_for_reservation(r)
                    Payment.objects.create(organization=org, invoice=inv, amount=inv.balance, method=random.choice(["cash", "card", "momo", "bank"]),
                                           paid_at=timezone.now() - timedelta(days=(today - r.check_out).days))
        for room in rooms[:6]: Room.objects.filter(pk=room.pk).update(status="occupied")
        for room in rooms[6:9]: Room.objects.filter(pk=room.pk).update(status="dirty")
        Room.objects.filter(pk=rooms[9].pk).update(status="maintenance")
        for i in range(24):
            txt = random.choice(GOOD if i % 3 else BAD if i % 4 == 0 else MID)
            mk(Feedback, guest=random.choice(guests), rating=5 if txt in GOOD else 2 if txt in BAD else 3, comment=txt, channel=random.choice(["post_stay", "google", "tripadvisor"]))
        for g in guests[:5]: mk(GuestRequest, guest=g, category=random.choice(["housekeeping", "room_service", "concierge"]), description="Extra towels and late checkout please.", priority=random.choice(["low", "normal", "high"]))
        # events
        halls = [mk(Venue, name=n, hotel=hotel, capacity=c, daily_rate=p, features="Projector, PA, stage") for n, c, p in [("Grand Ballroom", 400, 12000), ("Executive Boardroom", 40, 2500), ("Garden Terrace", 150, 6000)]]
        specs = [("Ghana Tech Summit", "conference", 0, 15, 350, 60000), ("Mensah–Boateng Wedding", "wedding", 2, 28, 220, 90000), ("Q4 Sales Retreat", "corporate", 1, 9, 35, 15000),
                 ("Accra Food Expo", "exhibition", 0, 45, 300, 50000), ("NYE Gala Dinner", "gala", 2, 80, 140, 70000), ("Product Launch", "corporate", 0, -12, 120, 40000)]
        for name, typ, v, d, g, b in specs:
            s = timezone.now().replace(hour=9, minute=0) + timedelta(days=d)
            ev = mk(Event, name=name, event_type=typ, venue=halls[v], client_name=random.choice(FIRST) + " " + random.choice(LAST), client_email="client@mail.com", start=s, end=s + timedelta(hours=9),
                    expected_guests=g, budget=b, deposit=b * .3 if d < 40 else 0, status="completed" if d < 0 else random.choice(["confirmed", "confirmed", "proposal"]))
            for j in range(min(g // 15, 14)): mk(EventAttendee, event=ev, name=f"{random.choice(FIRST)} {random.choice(LAST)}", rsvp=random.choice(["confirmed", "confirmed", "invited", "declined"]), ticket_type=random.choice(["general", "vip"]))
            mk(EventVendor, event=ev, name="Savannah Catering", service="Catering", cost=Decimal(b) * Decimal("0.35"), status="booked")
            mk(EventVendor, event=ev, name="SoundWave", service="AV & DJ", cost=Decimal(b) * Decimal("0.12"), status="requested")
        # inventory
        sup = [mk(Supplier, name=n, lead_time_days=l, email="sales@supplier.com") for n, l in [("Accra Linen Co.", 7), ("CleanPro Ghana", 5), ("FreshFarms", 2)]]
        stock = [("Bath towels", "linen", 120, 80, 18, 0), ("Bed sheets (queen)", "linen", 90, 60, 45, 0), ("Shampoo 30ml", "amenities", 40, 150, 1.5, 1), ("Soap bars", "amenities", 60, 150, 1, 1),
                 ("Floor cleaner 5L", "cleaning", 6, 8, 35, 1), ("Light bulbs", "maintenance", 25, 20, 6, 1), ("Rice (50kg)", "food", 4, 5, 420, 2), ("Chicken (kg)", "food", 18, 25, 38, 2), ("Coffee (kg)", "food", 9, 6, 120, 2)]
        for nm, cat, q, rl, c, s in stock:
            it = mk(InventoryItem, name=nm, category=cat, quantity=q, reorder_level=rl, unit_cost=c, supplier=sup[s], sku=nm[:3].upper() + "-001")
            for dd in range(30):
                if random.random() < .5:
                    m = StockMovement(organization=org, item=it, movement_type="out", quantity=random.randint(1, 5)); m.save(); StockMovement.objects.filter(pk=m.pk).update(created_at=timezone.now() - timedelta(days=dd))
            InventoryItem.objects.filter(pk=it.pk).update(quantity=q)
        # housekeeping & laundry
        for room in rooms[:12]:
            mk(HousekeepingTask, room=room, task_type=random.choice(["checkout_clean", "daily", "deep_clean", "turndown"]), priority=random.choice(["normal", "normal", "high", "urgent"]),
               status=random.choice(["pending", "pending", "in_progress", "done"]), due_at=timezone.now() + timedelta(hours=random.randint(-2, 6)))
        mk(MaintenanceRequest, room=rooms[9], title="AC not cooling", priority="high", reported_by="Front desk")
        for n, p in [("Shirt", 8), ("Trousers", 10), ("Dress", 15), ("Suit", 35)]: mk(LaundryPriceItem, name=n, price=p)
        for i in range(8): mk(LaundryOrder, guest=random.choice(guests), room=random.choice(rooms), pieces=random.randint(2, 9), price=random.randint(30, 150), express=i % 4 == 0, status=random.choice(LaundryOrder.FLOW))
        # restaurant
        cats = {n: mk(MenuCategory, name=n) for n in ["Starters", "Mains", "Desserts", "Drinks"]}
        EM = {"Waakye Special": "🍛", "Jollof & Grilled Chicken": "🍗", "Grilled Tilapia": "🐟", "Fufu & Light Soup": "🥘", "Chicken Spring Rolls": "🥟",
              "Kelewele": "🍌", "Cheesecake": "🍰", "Fresh Juice": "🍹", "Craft Beer": "🍺"}
        menu = [mk(MenuItem, category=cats[c], name=n, price=p, cost=co, prep_minutes=m, emoji=EM[n], is_vegetarian=n in ("Kelewele", "Cheesecake", "Fresh Juice"),
                   description=d) for n, c, p, co, m, d in
                [("Waakye Special", "Mains", 85, 28, 15, "Rice & beans with shito, gari, spaghetti, egg and fried plantain"), ("Jollof & Grilled Chicken", "Mains", 110, 45, 20, "Smoky party jollof with spiced grilled chicken and coleslaw"),
                 ("Grilled Tilapia", "Mains", 140, 70, 25, "Whole tilapia, banku and fresh pepper"), ("Fufu & Light Soup", "Mains", 95, 35, 20, "Pounded cassava and plantain in a spicy goat light soup"),
                 ("Chicken Spring Rolls", "Starters", 55, 18, 10, "Crispy rolls with sweet chilli dip"), ("Kelewele", "Starters", 40, 10, 8, "Spiced fried plantain cubes with roasted peanuts"),
                 ("Cheesecake", "Desserts", 50, 22, 5, "Baked vanilla cheesecake with mango coulis"), ("Fresh Juice", "Drinks", 30, 8, 3, "Pineapple, orange or watermelon – squeezed to order"),
                 ("Craft Beer", "Drinks", 45, 20, 1, "Local craft lager served ice cold")]]
        tables = [mk(RestaurantTable, number=str(i + 1), seats=random.choice([2, 4, 6])) for i in range(8)]
        for i in range(40):
            o = mk(Order, order_type=random.choice(["dine_in", "dine_in", "room_service"]), table=random.choice(tables), status=random.choice(["paid", "paid", "served", "open", "preparing"]))
            for _ in range(random.randint(1, 4)): mk(OrderItem, order=o, menu_item=random.choices(menu, [6, 8, 2, 4, 3, 3, 1, 5, 4])[0], quantity=random.randint(1, 3))
            Order.objects.filter(pk=o.pk).update(created_at=timezone.now() - timedelta(days=random.randint(0, 25)))
        # a couple of standalone invoices
        for n in ["Kofi Annan Foundation", "Blue Sky Travel"]:
            inv = mk(Invoice, customer_name=n, status="overdue" if n.startswith("Blue") else "sent", due_date=today - timedelta(days=5) if n.startswith("Blue") else today + timedelta(days=5))
            mk(InvoiceItem, invoice=inv, description="Conference package", category="event", quantity=1, unit_price=Decimal("8500"))
        self.stdout.write(f"AI insights generated: {run_all(org)}")
        self.stdout.write(self.style.SUCCESS("Seeded. Login → admin / admin12345"))
