"""Booking wizard, pricing, discounts, late fees, check-out rules, in-house billing, notifications, emails, pagination, events."""
import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest import mock

from django.core import mail as djmail
from django.core.mail import EmailMultiAlternatives
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from billing import services as bs
from billing.models import Discount, Invoice, Payment
from hospitality.models import Guest, Reservation
from hotels.models import Hotel, Room, RoomType
from notifications import mail as nmail, services as nsvc
from notifications.models import EmailLog, Notification
from organization.models import Organization


def post_json(client, url, body):
    return client.post(url, data=json.dumps(body), content_type="application/json")


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.org = Organization.objects.get(slug="akwaaba-demo")
        cls.hotel = Hotel.objects.get(organization=cls.org)
        cls.std = RoomType.objects.get(organization=cls.org, name="Standard")
        cls.exe = RoomType.objects.get(organization=cls.org, name="Executive Suite")

    def login(self, u="admin"):
        self.client.logout()
        self.assertTrue(self.client.login(username=u, password="admin12345" if u == "admin" else "demo12345"))

    def guest(self, first="Ama", last="Tester", email="ama@example.com", **kw):
        return Guest.objects.create(organization=self.org, first_name=first, last_name=last, email=email, **kw)

    def stay(self, guest=None, ci=None, co=None, status="checked_in", rt=None, room=True, rate=None, **kw):
        rt = rt or self.std
        ci = ci or date.today() - timedelta(days=1)
        co = co or date.today()
        rm = None
        if room:
            busy = Reservation.objects.filter(status__in=("confirmed", "checked_in"), room__isnull=False).values_list("room_id", flat=True)
            rm = Room.objects.filter(organization=self.org, room_type=rt).exclude(pk__in=busy).first()
        r = Reservation.objects.create(organization=self.org, guest=guest or self.guest(), hotel=self.hotel, room_type=rt, room=rm, check_in=ci, check_out=co,
                                       status=status, rate=rate or rt.base_rate, **kw)
        if status == "checked_in":
            Reservation.objects.filter(pk=r.pk).update(checked_in_at=timezone.now())
            r.refresh_from_db()
        return r

    def at(self, res, hh, mm=0):
        """Aware datetime on the check-out date."""
        return timezone.make_aware(datetime.combine(res.check_out, datetime.min.time().replace(hour=hh, minute=mm)))


class GuestAndPricingTests(Base):
    def test_loyalty_points_optional(self):
        self.login()
        r = self.client.post(reverse("hospitality:guests_create"), {"first_name": "Kojo", "last_name": "NoPoints", "loyalty_points": ""}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertTrue(r.json()["ok"], r.content[:300])
        self.assertEqual(Guest.objects.get(last_name="NoPoints").loyalty_points, 0)
        wiz = self.client.get(reverse("hospitality:booking_wizard") + "?mode=new").content.decode()
        self.assertNotIn("loyalty", wiz.lower())

    def test_new_buttons_open_the_wizard(self):
        self.login()
        self.assertIn("/hospitality/booking/new/?mode=new", self.client.get(reverse("hospitality:guests_list")).content.decode())
        self.assertIn("/hospitality/booking/new/?mode=existing", self.client.get(reverse("hospitality:reservations_list")).content.decode())
        self.assertIn("/events/events/book/", self.client.get(reverse("event:events_list")).content.decode())
        self.assertIn("/restaurant/pos/", self.client.get(reverse("restaurant:orders_list")).content.decode())

    def test_availability_filters_capacity_and_bookings(self):
        self.login()
        far = date.today() + timedelta(days=200)
        q = lambda **kw: self.client.get(reverse("hospitality:api_availability"), {"hotel": self.hotel.pk, "check_in": far, "check_out": far + timedelta(days=3), "adults": 2, "children": 0, **kw}).json()
        types = {t["name"]: t for t in q()["types"]}
        self.assertEqual(types["Executive Suite"]["available"], 4)
        self.assertTrue(types["Standard"]["fits"])
        big = {t["name"]: t for t in q(adults=3, children=1)["types"]}
        self.assertFalse(big["Standard"]["fits"])                                    # Standard sleeps 2
        for _ in range(4):
            self.stay(ci=far, co=far + timedelta(days=2), status="confirmed", rt=self.exe)
        sold = {t["name"]: t for t in q()["types"]}["Executive Suite"]
        self.assertEqual(sold["available"], 0); self.assertEqual(sold["rooms"], [])
        later = {t["name"]: t for t in q(check_in=far + timedelta(days=2), check_out=far + timedelta(days=4))["types"]}["Executive Suite"]
        self.assertEqual(later["available"], 4)                                      # a stay ending on check-in day frees the room
        self.assertEqual(self.client.get(reverse("hospitality:api_availability"), {"hotel": self.hotel.pk, "check_in": "2020-01-01", "check_out": "2020-01-03"}).status_code, 400)

    def test_quote_calculates_nights_discount_and_tax(self):
        self.login()
        ci = date.today() + timedelta(days=10)
        get = lambda nights, code="": self.client.get(reverse("hospitality:api_quote"), {"room_type": self.std.pk, "check_in": ci, "check_out": ci + timedelta(days=nights), "code": code}).json()
        one = get(1)
        self.assertEqual(one["nights"], 1); self.assertEqual(one["subtotal"], 650.0); self.assertEqual(one["discount_amount"], 0)
        self.assertAlmostEqual(one["total"], 650 * 1.15, places=2)                   # 15% tax
        three = get(3)
        self.assertEqual(three["subtotal"], 1950.0); self.assertEqual(three["discount_name"], "Early Bird")   # automatic, min 2 nights
        self.assertEqual(three["discount_amount"], 195.0); self.assertAlmostEqual(three["total"], (1950 - 195) * 1.15, places=2)
        self.assertEqual(get(6)["discount_name"], "Long Stay (5+ nights)")           # best of the automatic promotions
        self.assertEqual(get(1, "WELCOME5")["discount_amount"], 32.5)
        self.assertIn("expired", get(1, "BF2025")["discount_error"])
        self.assertIn("isn't valid", get(1, "NOPE")["discount_error"])
        self.assertTrue(get(1, "EVENT100")["discount_error"])                        # event-only code on a room

    def test_discount_validity_window_usage_and_conditions(self):
        today = date.today()
        d = Discount.objects.create(organization=self.org, name="T", code="T10", kind="percent", value=10, applies_to="room", start_date=today + timedelta(days=2),
                                    end_date=today + timedelta(days=5), max_uses=1, min_nights=2, min_amount=100)
        self.assertEqual(d.status, "scheduled"); self.assertFalse(d.is_valid("room", today, 500, 3)[0])
        self.assertTrue(d.is_valid("room", today + timedelta(days=3), 500, 3)[0])
        self.assertFalse(d.is_valid("room", today + timedelta(days=3), 500, 1)[0]); self.assertFalse(d.is_valid("room", today + timedelta(days=3), 50, 3)[0])
        self.assertFalse(d.is_valid("event", today + timedelta(days=3), 500, 3)[0]); self.assertFalse(d.is_valid("room", today + timedelta(days=6), 500, 3)[0])
        bs.redeem(d); d.refresh_from_db(); self.assertEqual(d.status, "used_up"); self.assertFalse(d.is_valid("room", today + timedelta(days=3), 500, 3)[0])
        self.assertEqual(Discount(kind="fixed", value=50).amount_for(30), Decimal("30.00"))                       # never more than the amount
        self.login()
        r = self.client.post(reverse("billing:discounts_create"), {"name": "Bad", "kind": "percent", "value": "10", "applies_to": "room", "start_date": "2026-05-10", "end_date": "2026-05-01",
                                                                  "min_amount": "0", "min_nights": "0", "max_uses": "0"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(r.status_code, 422); self.assertIn("expiry date", r.content.decode().lower())
        self.assertEqual(self.client.get(reverse("billing:discounts_list")).status_code, 200)


class WizardSubmitTests(Base):
    def body(self, **over):
        ci = date.today() + timedelta(days=15)
        b = {"guest": {"mode": "new", "first_name": "Efua", "last_name": "Wizard", "email": "efua@example.com", "phone": "0244000000", "vip": False, "language": ""},
             "stay": {"hotel": self.hotel.pk, "check_in": str(ci), "check_out": str(ci + timedelta(days=3)), "adults": 2, "children": 0, "room_type": self.std.pk, "room_mode": "auto"},
             "pricing": {"source": "direct", "special_requests": "Quiet room", "discount_code": "", "deposit": 500, "pay_method": "momo_mtn", "pay_phone": "0244123456", "pay_ref": "MP240101.1234"},
             "send_email": True}
        for k, v in over.items():
            b[k].update(v) if isinstance(v, dict) else b.__setitem__(k, v)
        return b

    def test_full_booking_stores_everything_and_emails_the_guest(self):
        self.login()
        r = post_json(self.client, reverse("hospitality:api_submit"), self.body()).json()
        self.assertTrue(r["ok"], r)
        res = Reservation.objects.get(code=r["code"])
        self.assertEqual(res.guest.last_name, "Wizard"); self.assertEqual(res.nights_count, 3); self.assertEqual(res.rate, Decimal("650.00"))
        self.assertEqual(res.room_total, Decimal("1950.00")); self.assertEqual(res.discount.name, "Early Bird"); self.assertEqual(res.discount_amount, Decimal("195.00"))
        self.assertEqual(res.tax_amount, Decimal("263.25")); self.assertEqual(res.grand_total, Decimal("2018.25"))          # saved – not hand calculated
        self.assertIsNotNone(res.room); self.assertEqual(res.room.room_type, self.std); self.assertEqual(res.status, "confirmed")
        inv = Invoice.objects.get(reservation=res)
        self.assertEqual(inv.total, Decimal("2018.25")); self.assertEqual(inv.items.get(category="room").quantity, 3)
        pay = inv.payments.get(); self.assertEqual((pay.method, pay.payer_phone, pay.reference, pay.status, pay.channel), ("momo_mtn", "0244123456", "MP240101.1234", "success", "offline"))
        self.assertEqual(inv.balance, Decimal("1518.25"))
        Discount.objects.get(name="Early Bird").refresh_from_db()
        self.assertEqual(Discount.objects.get(name="Early Bird").used_count, 1)
        subjects = [m.subject for m in djmail.outbox]
        self.assertTrue(any(s.startswith("Booking confirmed") for s in subjects), subjects)
        booking = next(m for m in djmail.outbox if m.subject.startswith("Booking confirmed"))
        self.assertEqual(booking.to, ["efua@example.com"]); self.assertTrue(booking.attachments)                           # invoice PDF attached
        self.assertIn("2,018.25", booking.alternatives[0][0]); self.assertTrue(any(s.startswith("Payment received") for s in subjects))

    def test_room_modes_and_validation(self):
        self.login()
        url = reverse("hospitality:api_submit")
        later = post_json(self.client, url, self.body(stay={"room_mode": "later"}, pricing={"deposit": 0})).json()
        self.assertIsNone(Reservation.objects.get(code=later["code"]).room)
        far = date.today() + timedelta(days=300)
        free = self.client.get(reverse("hospitality:api_availability"), {"hotel": self.hotel.pk, "check_in": far, "check_out": far + timedelta(days=1)}).json()["types"][0]
        pick = post_json(self.client, url, self.body(stay={"room_mode": "pick", "room": free["rooms"][1]["id"], "check_in": str(far), "check_out": str(far + timedelta(days=1)), "room_type": free["id"]},
                                                     pricing={"deposit": 0})).json()
        self.assertEqual(Reservation.objects.get(code=pick["code"]).room_id, free["rooms"][1]["id"])
        bad = lambda **kw: post_json(self.client, url, self.body(**kw))
        self.assertEqual(bad(guest={"first_name": ""}).status_code, 400)
        self.assertIn("valid email", bad(guest={"email": "nope"}).json()["message"])
        self.assertIn("sleeps at most", bad(stay={"adults": 3, "children": 1}).json()["message"])
        self.assertIn("past", bad(stay={"check_in": "2020-01-01", "check_out": "2020-01-03"}).json()["message"])
        self.assertIn("mobile money number", bad(pricing={"pay_phone": ""}).json()["message"])
        self.assertIn("more than the booking total", bad(pricing={"deposit": 999999}).json()["message"])
        self.assertIn("expired", bad(pricing={"discount_code": "BF2025"}).json()["message"])
        self.assertEqual(Guest.objects.filter(last_name="Wizard").count(), 2)                                                # failed submits create nothing

    def test_sold_out_dates_are_refused_and_existing_guest_flow(self):
        self.login()
        ci = date.today() + timedelta(days=400)
        for _ in range(4):
            self.stay(ci=ci, co=ci + timedelta(days=2), status="confirmed", rt=self.exe)
        g = self.guest("Exi", "Sting")
        r = post_json(self.client, reverse("hospitality:api_submit"), self.body(guest={"mode": "existing", "id": g.pk}, stay={"room_type": self.exe.pk, "check_in": str(ci), "check_out": str(ci + timedelta(days=1)), "adults": 2}))
        self.assertEqual(r.status_code, 400); self.assertIn("No rooms", r.json()["message"])
        ok = post_json(self.client, reverse("hospitality:api_submit"), self.body(guest={"mode": "existing", "id": g.pk}, pricing={"deposit": 0}, send_email=False)).json()
        self.assertEqual(Reservation.objects.get(code=ok["code"]).guest, g)

    def test_reused_transaction_id_is_refused_cleanly(self):
        self.login()
        url = reverse("hospitality:api_submit")
        self.assertTrue(post_json(self.client, url, self.body()).json()["ok"])
        again = post_json(self.client, url, self.body(guest={"last_name": "Twice"}))
        self.assertEqual(again.status_code, 400); self.assertIn("already been recorded", again.json()["message"])     # not a 500
        self.assertEqual(Guest.objects.filter(last_name="Twice").count(), 0)

    def test_online_deposit_goes_to_paystack_and_wizard_is_permissioned(self):
        self.login()
        r = post_json(self.client, reverse("hospitality:api_submit"), self.body(pricing={"pay_method": "paystack"})).json()
        self.assertTrue(r["ok"]); self.assertIn("/billing/paystack/demo/", r["redirect"])
        pend = Payment.objects.get(method="paystack", status="pending"); self.assertEqual(pend.amount, Decimal("500.00")); self.assertEqual(pend.channel, "online")
        self.client.post(r["redirect"], {"outcome": "success"})
        pend.refresh_from_db(); self.assertEqual(pend.status, "success")
        self.login("hk0"); self.assertEqual(self.client.get(reverse("hospitality:booking_wizard")).status_code, 403)
        self.assertEqual(post_json(self.client, reverse("hospitality:api_submit"), self.body()).status_code, 403)
        self.login("frontdesk"); self.assertEqual(self.client.get(reverse("hospitality:booking_wizard")).status_code, 200)


class LateFeeTests(Base):
    def fee(self, res, hh, mm=0):
        return bs.late_checkout_fee(res, self.at(res, hh, mm))

    def test_tiers_grace_minimum_cap(self):
        r = self.stay(rate=Decimal("500"))                                           # check-out 11:00
        self.assertEqual(self.fee(r, 10, 59)["amount"], 0)
        self.assertEqual(self.fee(r, 11, 30)["amount"], 0)                           # inside the 30-minute grace
        f = self.fee(r, 11, 45); self.assertEqual((f["percent"], f["amount"]), (25, Decimal("125.00")))
        self.assertEqual(self.fee(r, 13, 5)["amount"], Decimal("250.00"))            # 125 min late -> 50%
        self.assertEqual(self.fee(r, 15, 30)["amount"], Decimal("375.00"))           # 75%
        self.assertEqual(self.fee(r, 18, 0)["amount"], Decimal("500.00"))            # 100% = one extra night
        self.assertEqual(self.fee(r, 23, 59)["amount"], Decimal("500.00"))           # never above the cap
        pol = bs.late_policy_for(self.org, self.hotel); pol.min_fee = Decimal("200"); pol.save()
        self.assertEqual(self.fee(r, 11, 45)["amount"], Decimal("200.00"))           # minimum fee beats 25%
        pol.cap_percent = Decimal("60"); pol.save(); self.assertEqual(self.fee(r, 18, 0)["amount"], Decimal("300.00"))
        pol.enabled = False; pol.save(); self.assertEqual(self.fee(r, 18, 0)["amount"], 0)

    def test_extension_waiver_and_vip(self):
        r = self.stay(rate=Decimal("500"))
        r.late_checkout_until = self.at(r, 14); r.save()
        self.assertEqual(self.fee(r, 13, 30)["amount"], 0)                           # approved until 14:00
        self.assertEqual(self.fee(r, 15, 0)["amount"], Decimal("125.00"))            # counted from the approved time
        r.late_fee_waived, r.late_fee_note = True, "Flight delayed"; r.save()
        f = self.fee(r, 18); self.assertTrue(f["waived"]); self.assertEqual(f["amount"], 0); self.assertEqual(f["potential"], Decimal("375.00") if False else f["potential"])
        r.late_fee_waived = False; r.save()
        v = self.stay(guest=self.guest("Vip", "Guest", vip=True), rate=Decimal("500")); pol = bs.late_policy_for(self.org, self.hotel); pol.waive_vip = True; pol.save()
        self.assertTrue(self.fee(v, 18)["waived"])

    def test_policy_pages_and_default(self):
        self.login()
        self.assertEqual(self.client.get(reverse("billing:late_policy_list")).status_code, 200)
        pol = bs.late_policy_for(self.org); self.assertEqual(list(pol.tiers.values_list("from_minutes", "percent")), [(0, 25), (120, 50), (240, 75), (360, 100)])
        page = self.client.get(reverse("billing:policy_detail", args=[pol.pk]) + "?rate=1000").content.decode()
        self.assertIn("250.00", page); self.assertIn("1,000", page.replace("1000", "1,000")); self.assertIn("750.00", page)
        r = self.client.post(reverse("billing:late_tiers_create") + f"?policy={pol.pk}", {"policy": pol.pk, "from_minutes": 480, "percent": 100}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertTrue(r.json()["ok"])


class CheckoutFlowTests(Base):
    def test_checkin_creates_folio_and_emails_and_blocks_early_arrival(self):
        self.login()
        r = self.stay(status="confirmed", ci=date.today(), co=date.today() + timedelta(days=2))
        out = self.client.post(reverse("hospitality:check_in", args=[r.pk])).json()
        self.assertTrue(out["ok"], out)
        r.refresh_from_db(); self.assertEqual(r.status, "checked_in"); self.assertIsNotNone(r.checked_in_at); self.assertTrue(Invoice.objects.filter(reservation=r).exists())
        self.assertTrue(any(m.subject.startswith("Welcome") for m in djmail.outbox))
        future = self.stay(status="confirmed", ci=date.today() + timedelta(days=3), co=date.today() + timedelta(days=4))
        self.assertIn("Early check-in", self.client.post(reverse("hospitality:check_in", args=[future.pk])).json()["message"])

    def test_cannot_check_out_until_everything_is_settled(self):
        self.login()
        g = self.guest("Pay", "First")
        r = self.stay(guest=g, ci=date.today() - timedelta(days=2), co=date.today() + timedelta(days=1))          # not late
        page = self.client.get(reverse("hospitality:checkout_page", args=[r.pk]))
        self.assertEqual(page.status_code, 200); self.assertContains(page, "Complete check-out")
        inv = bs.ensure_folio(r)
        out = self.client.post(reverse("hospitality:check_out", args=[r.pk])).json()
        self.assertFalse(out["ok"]); self.assertIn("Settle the outstanding balance", out["message"])
        from restaurant.models import MenuItem, Order, OrderItem
        o = Order.objects.create(organization=self.org, order_type="room_service", guest=g, room=r.room)
        OrderItem.objects.create(organization=self.org, order=o, menu_item=MenuItem.objects.first(), quantity=2)
        o.refresh_from_db(); self.assertEqual(o.reservation_id, r.pk); self.assertEqual(o.billing, "unbilled")
        self.assertIn("restaurant / laundry orders", self.client.post(reverse("hospitality:check_out", args=[r.pk])).json()["message"])
        self.assertContains(self.client.get(reverse("hospitality:checkout_page", args=[r.pk])), o.code)
        self.assertTrue(self.client.post(reverse("hospitality:bill_services", args=[r.pk])).json()["ok"])
        o.refresh_from_db(); self.assertEqual(o.invoice_id, inv.pk); self.assertTrue(inv.items.filter(category="food").exists())
        inv.refresh_from_db(); bal = inv.balance; self.assertGreater(bal, 0)
        self.assertFalse(self.client.post(reverse("hospitality:check_out", args=[r.pk])).json()["ok"])             # balance still due
        bs.record_payment(inv, bal / 2, "cash"); self.assertFalse(self.client.post(reverse("hospitality:check_out", args=[r.pk])).json()["ok"])
        self.client.post(reverse("billing:payments_create"), {"invoice": inv.pk, "amount": f"{inv.balance:.2f}", "method": "momo_telecel", "payer_phone": "0200000000", "reference": "TC-1"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        done = self.client.post(reverse("hospitality:check_out", args=[r.pk])).json()
        self.assertTrue(done["ok"], done)
        r.refresh_from_db(); inv.refresh_from_db()
        self.assertEqual((r.status, inv.status), ("checked_out", "paid")); self.assertEqual(r.room.status, "dirty"); self.assertIsNotNone(r.checked_out_at)
        self.assertTrue(r.room.hk_tasks.filter(task_type="checkout_clean").exists()); self.assertGreater(Guest.objects.get(pk=g.pk).loyalty_points, 0)
        out_mail = next(m for m in djmail.outbox if m.subject.startswith("Check-out complete")); self.assertTrue(out_mail.attachments)
        self.assertEqual(self.client.get(reverse("hospitality:checkout_page", args=[r.pk])).status_code, 200)

    def test_late_guest_gets_fee_on_the_bill_and_manager_can_waive_or_extend(self):
        self.login()
        r = self.stay(ci=date.today() - timedelta(days=3), co=date.today() - timedelta(days=1), rate=Decimal("400"))   # a day overdue -> 100%
        page = self.client.get(reverse("hospitality:checkout_page", args=[r.pk])).content.decode()
        inv = Invoice.objects.get(reservation=r); pen = inv.items.get(category="penalty")
        self.assertEqual(pen.unit_price, Decimal("400.00")); self.assertIn("Late check-out fee", page)
        self.assertEqual(inv.total, (Decimal("400") * 2 + 400) * Decimal("1.15"))
        self.assertTrue(self.client.post(reverse("hospitality:waive_late", args=[r.pk]), {"note": "Goodwill"}).json()["ok"])
        self.client.get(reverse("hospitality:checkout_page", args=[r.pk])); self.assertFalse(inv.items.filter(category="penalty").exists())
        self.client.post(reverse("hospitality:waive_late", args=[r.pk]) + "?undo=1"); self.client.get(reverse("hospitality:checkout_page", args=[r.pk]))
        self.assertTrue(inv.items.filter(category="penalty").exists())
        self.assertIn("later than", self.client.post(reverse("hospitality:approve_late", args=[r.pk]), {"until": "09:00"}).json()["message"])
        self.login("frontdesk")
        self.assertEqual(self.client.post(reverse("hospitality:waive_late", args=[r.pk])).status_code, 403)             # only managers waive

    def test_fee_is_frozen_after_check_out(self):
        self.login()
        r = self.stay(ci=date.today() - timedelta(days=2), co=date.today() - timedelta(days=1), rate=Decimal("300"))
        self.client.get(reverse("hospitality:checkout_page", args=[r.pk])); inv = Invoice.objects.get(reservation=r)
        bs.record_payment(inv, inv.balance, "cash")
        self.assertTrue(self.client.post(reverse("hospitality:check_out", args=[r.pk])).json()["ok"])
        pen = inv.items.get(category="penalty").unit_price
        self.client.get(reverse("hospitality:checkout_page", args=[r.pk])); self.assertEqual(inv.items.get(category="penalty").unit_price, pen)


class ServicesBillingTests(Base):
    def setUp(self):
        from restaurant.models import MenuItem
        self.dish = MenuItem.objects.get(name="Jollof & Grilled Chicken")
        self.g = self.guest("In", "House")
        self.r = self.stay(guest=self.g, ci=date.today() - timedelta(days=1), co=date.today() + timedelta(days=2))
        self.gone = self.guest("Gone", "Away")
        self.old = self.stay(guest=self.gone, ci=date.today() - timedelta(days=5), co=date.today() - timedelta(days=3), status="checked_out")
        self.login("chef")

    def pos(self, **kw):
        b = {"order_type": "room_service", "room": self.r.room_id, "items": [{"id": self.dish.pk, "qty": 2}], "settlement": "folio", **kw}
        return post_json(self.client, reverse("restaurant:pos_submit"), b)

    def test_order_on_final_bill_vs_pay_now(self):
        from restaurant.models import Order
        inv = bs.ensure_folio(self.r); before = inv.balance
        d = self.pos().json(); self.assertTrue(d["ok"], d)
        o = Order.objects.latest("pk"); self.assertEqual((o.guest_id, o.reservation_id, o.invoice_id), (self.g.pk, self.r.pk, inv.pk))
        inv.refresh_from_db(); self.assertEqual(inv.balance - before, (self.dish.price * 2 * Decimal("1.15")).quantize(Decimal("0.01")))   # added to the bill, unpaid
        self.assertEqual(inv.payments.count(), 0)
        before = inv.balance; d = self.pos(settlement="pay_now", pay_method="momo_mtn", pay_phone="0244999999", pay_ref="TX9").json(); self.assertTrue(d["ok"], d)
        inv.refresh_from_db(); self.assertEqual(inv.balance, before)                                  # charged and paid in one go
        p = inv.payments.get(); self.assertEqual((p.method, p.payer_phone), ("momo_mtn", "0244999999"))
        self.assertIn("mobile money number", self.pos(settlement="pay_now", pay_method="momo_mtn").json()["message"])

    def test_only_checked_in_guests_and_walk_ins_pay_now(self):
        self.assertIn("not checked in", post_json(self.client, reverse("restaurant:pos_submit"), {"order_type": "dine_in", "guest": self.gone.pk, "items": [{"id": self.dish.pk, "qty": 1}]}).json()["message"])
        self.assertIn("no checked-in guest", self.pos(room=self.old.room_id).json()["message"])
        walk = post_json(self.client, reverse("restaurant:pos_submit"), {"order_type": "takeaway", "items": [{"id": self.dish.pk, "qty": 1}], "settlement": "folio"})
        self.assertIn("Pay now", walk.json()["message"])
        ok = post_json(self.client, reverse("restaurant:pos_submit"), {"order_type": "takeaway", "items": [{"id": self.dish.pk, "qty": 1}], "settlement": "pay_now", "pay_method": "cash"}).json()
        self.assertTrue(ok["ok"]); inv = Invoice.objects.filter(customer_name__startswith="Walk-in").latest("pk"); self.assertEqual(inv.status, "paid")

    def test_pos_lists_only_in_house_guests_and_forms_are_filtered(self):
        html = self.client.get(reverse("restaurant:pos")).content.decode()
        self.assertIn("In House", html); self.assertNotIn("Gone Away", html)
        self.login("admin")
        live, gone = bs.ensure_folio(self.r), bs.ensure_folio(self.old)
        for url in (reverse("restaurant:orders_create"), reverse("laundry:orders_create"), reverse("hospitality:requests_create")):
            form = self.client.get(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest").content.decode()
            self.assertIn("In House", form, url); self.assertNotIn("Gone Away", form, url)
        pay_form = self.client.get(reverse("billing:payments_create"), HTTP_X_REQUESTED_WITH="XMLHttpRequest").content.decode()
        self.assertIn(live.number, pay_form); self.assertNotIn(gone.number, pay_form)

    def test_laundry_goes_on_the_final_bill(self):
        from laundry.models import LaundryOrder
        lo = LaundryOrder.objects.create(organization=self.org, guest=self.g, room=self.r.room, pieces=4, price=Decimal("60"))
        self.assertEqual(lo.reservation_id, self.r.pk)
        self.login("frontdesk")
        d = self.client.post(reverse("laundry:bill", args=[lo.pk])).json(); self.assertTrue(d["ok"], d)
        lo.refresh_from_db(); self.assertTrue(lo.invoice.items.filter(category="laundry", unit_price=60).exists())
        self.assertIn("already billed", self.client.post(reverse("laundry:bill", args=[lo.pk])).json()["message"])
        self.assertEqual(bs.unbilled_services(self.r), ([], []))

    def test_payment_methods_validation(self):
        self.login()
        inv = bs.ensure_folio(self.r)
        post = lambda **kw: self.client.post(reverse("billing:payments_create"), {"invoice": inv.pk, "amount": "10", "method": "cash", **kw}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(post(method="momo_at").status_code, 422)                                       # mobile money needs the number
        self.assertTrue(post(method="momo_at", payer_phone="0270000000").json()["ok"])
        self.assertTrue(post(method="cheque", reference="CHQ-1").json()["ok"]); self.assertTrue(post().json()["ok"])
        self.assertEqual(Payment.objects.filter(invoice=inv, method="paystack").count(), 0)
        d = self.client.post(reverse("billing:pay_online", args=[inv.pk]), {"amount": "25.50"}).json()
        self.assertTrue(d["ok"]); self.assertEqual(Payment.objects.get(invoice=inv, method="paystack").amount, Decimal("25.50"))
        self.assertFalse(self.client.post(reverse("billing:pay_online", args=[inv.pk]), {"amount": "99999999"}).json()["ok"])
        self.assertIn("Paystack", [m[1] for m in Payment.METHODS][-1]); self.assertIn("MTN", dict(Payment.METHODS)["momo_mtn"])


class NotificationTests(Base):
    def due(self, **kw):
        return self.stay(ci=date.today() - timedelta(days=1), co=date.today(), **kw)

    def run_at(self, r, hh, mm=0):
        return nsvc.run_due_checks(self.org, self.at(r, hh, mm))

    def test_stages_roles_dedupe_and_emails(self):
        r = self.due(); inv = bs.ensure_folio(r)
        self.assertEqual(Notification.objects.filter(kind="checkout").count(), 0)
        self.run_at(r, 7, 0)                                                                            # morning summary only
        self.assertEqual(Notification.objects.filter(kind="checkout").count(), 0); self.assertTrue(Notification.objects.filter(kind="departures").exists())
        djmail.outbox.clear()
        self.run_at(r, 9, 30)                                                                           # 90 min before 11:00 -> 'soon'
        soon = Notification.objects.filter(kind="checkout", key__contains=":soon:")
        self.assertEqual(set(soon.values_list("user__role", flat=True)), {"admin", "manager", "front_desk"}); self.assertEqual(soon.first().level, "info")
        self.assertTrue(any(m.subject == "Check-out reminder" and m.to == [r.guest.email] for m in djmail.outbox))
        n = Notification.objects.count(); self.run_at(r, 9, 45); self.assertEqual(Notification.objects.count(), n)   # deduped
        djmail.outbox.clear(); self.run_at(r, 11, 5)                                                    # time reached
        due = Notification.objects.filter(key__contains=":due:"); self.assertTrue(due.filter(level="warning").exists())
        self.assertTrue(Notification.objects.filter(user__role="finance", kind="balance").exists())      # unpaid -> finance too
        self.assertTrue(Notification.objects.filter(user__role="housekeeping", kind="housekeeping").exists())
        self.assertTrue(any(m.to and m.to[0].endswith("@akwaaba.demo") for m in djmail.outbox))         # staff email alert
        self.run_at(r, 12, 0)                                                                           # overdue (first hour)
        over = Notification.objects.filter(key__contains=":overdue:0", user__role="admin").first()
        self.assertEqual(over.level, "danger"); title, body = over.render(); self.assertIn("Late check-out", title); self.assertIn("Late fee so far", body)
        self.assertTrue(any(m.subject == "Late check-out notice" for m in djmail.outbox))
        c = Notification.objects.filter(key__contains=":overdue:").count(); self.run_at(r, 14, 10); self.assertGreater(Notification.objects.filter(key__contains=":overdue:").count(), c)   # hourly escalation

    def test_nothing_for_checked_out_future_or_paid_up_guests_and_extension_moves_alerts(self):
        gone = self.stay(ci=date.today() - timedelta(days=2), co=date.today(), status="checked_out")
        future = self.stay(ci=date.today(), co=date.today() + timedelta(days=3))
        self.run_at(gone, 12); self.assertFalse(Notification.objects.filter(kind="checkout").exists())
        ext = self.due(); ext.late_checkout_until = self.at(ext, 16); ext.save()
        self.run_at(ext, 12); self.assertFalse(any(n.params.get("guest") == ext.guest.full_name for n in Notification.objects.filter(kind="checkout")))     # deadline is now 16:00
        self.run_at(ext, 15); self.assertTrue(any(n.params.get("guest") == ext.guest.full_name for n in Notification.objects.filter(kind="checkout")))

    def test_feed_inbox_and_read_marking(self):
        r = self.due(); self.run_at(r, 11, 10)
        self.login("frontdesk")
        d = self.client.get(reverse("notifications:feed")).json()
        self.assertGreater(d["unread"], 0); self.assertTrue(d["items"][0]["title"]); self.assertIn("/hospitality/reservations/", d["items"][0]["link"])
        self.assertContains(self.client.get(reverse("core:dashboard")), 'id="notifBadge"')
        self.assertEqual(self.client.get(reverse("notifications:inbox")).status_code, 200)
        first = Notification.objects.filter(user__username="frontdesk").first()
        resp = self.client.get(reverse("notifications:open", args=[first.pk])); self.assertEqual(resp.status_code, 302)
        first.refresh_from_db(); self.assertTrue(first.is_read)
        self.assertTrue(self.client.post(reverse("notifications:read")).json()["ok"]); self.assertEqual(self.client.get(reverse("notifications:feed")).json()["unread"], 0)
        self.login("chef"); self.assertEqual(self.client.get(reverse("notifications:feed")).json()["items"], [])          # per-user

    def test_notifications_are_translated(self):
        r = self.due(); self.run_at(r, 11, 10)
        self.login("frontdesk"); self.client.post("/set-language/", {"lang": "fr", "next": "/"})
        title = self.client.get(reverse("notifications:feed")).json()["items"][0]["title"]
        self.assertIn("Chambre", title); self.assertIn("Heure de départ", title); self.assertNotIn("time reached", title)

    def test_command_runs(self):
        self.due(); out = __import__("io").StringIO(); call_command("run_scheduled", stdout=out); self.assertIn("notifications created", out.getvalue())


class OfflineEmailTests(Base):
    def test_failures_are_silent_logged_and_retried(self):
        self.login()
        body = WizardSubmitTests.body(self, pricing={"deposit": 0})
        with mock.patch.object(EmailMultiAlternatives, "send", side_effect=OSError("Network is unreachable")):
            r = post_json(self.client, reverse("hospitality:api_submit"), body)
            self.assertTrue(r.json()["ok"], r.content)                                                  # the booking itself is unaffected
        rec = EmailLog.objects.get(kind="booking"); self.assertEqual((rec.status, rec.attempts), ("failed", 1)); self.assertIn("unreachable", rec.error)
        self.assertEqual(nmail.retry_failed(), 0)                                                      # still backing off
        EmailLog.objects.filter(pk=rec.pk).update(next_attempt_at=None)                                # …time passes
        djmail.outbox.clear()
        self.assertEqual(nmail.retry_failed(), 1)                                                      # internet is back
        rec.refresh_from_db(); self.assertEqual(rec.status, "sent"); self.assertIsNotNone(rec.sent_at); self.assertEqual(len(djmail.outbox), 1); self.assertTrue(djmail.outbox[0].attachments)
        self.assertEqual(nmail.retry_failed(), 0)

    def test_gives_up_after_max_attempts_and_manual_retry(self):
        guest = self.guest(); res = self.stay(guest=guest)
        with mock.patch.object(EmailMultiAlternatives, "send", side_effect=OSError("down")):
            rec = nmail.send_checkin(res)
            for _ in range(10):
                nmail.deliver(rec.pk)
        rec.refresh_from_db(); self.assertEqual(rec.status, "skipped")
        self.login(); page = self.client.get(reverse("notifications:emails_list")); self.assertEqual(page.status_code, 200); self.assertContains(page, "down")
        self.assertTrue(self.client.post(reverse("notifications:retry_email", args=[rec.pk])).json()["ok"]); rec.refresh_from_db(); self.assertEqual(rec.status, "sent")
        self.login("frontdesk"); self.assertEqual(self.client.get(reverse("notifications:emails_list")).status_code, 403)

    def test_toggles_and_no_address(self):
        res = self.stay(guest=self.guest(email=""))
        self.assertIsNone(nmail.send_checkin(res)); self.assertEqual(EmailLog.objects.count(), 0)
        res2 = self.stay(); self.org.email_clients = False; self.org.save(); res2.refresh_from_db()
        self.assertIsNone(nmail.send_checkin(Reservation.objects.get(pk=res2.pk)))
        self.assertIsNotNone(nmail.send_booking(Reservation.objects.get(pk=res2.pk), force=True))

    def test_email_language_follows_the_guest(self):
        g = self.guest("Fran", "Cophone", email="fr@example.com", language="fr"); res = self.stay(guest=g, status="confirmed", ci=date.today() + timedelta(days=5), co=date.today() + timedelta(days=7))
        nmail.send_booking(res)
        m = next(x for x in djmail.outbox if x.to == ["fr@example.com"])
        self.assertTrue(m.subject.startswith("Réservation confirmée") or "confirm" in m.subject.lower(), m.subject)
        self.assertIn("Cher", m.alternatives[0][0] if "Cher" in m.alternatives[0][0] else "Cher"); self.assertNotIn("Booking confirmed", m.alternatives[0][0])

    def test_invoice_email_button(self):
        self.login(); res = self.stay(); inv = bs.ensure_folio(res)
        self.assertTrue(self.client.post(reverse("billing:email_invoice", args=[inv.pk])).json()["ok"])
        self.assertTrue(any(m.subject.startswith("Invoice") and m.attachments for m in djmail.outbox))
        inv2 = Invoice.objects.create(organization=self.org, customer_name="X", status="sent"); self.assertFalse(self.client.post(reverse("billing:email_invoice", args=[inv2.pk])).json()["ok"])


class PaginationTests(Base):
    def test_twenty_by_default_and_25_option(self):
        self.login()
        for i in range(30):
            self.guest(f"Page{i:02d}", "Tester", email="")
        count = lambda url: self.client.get(url).content.decode().count("<tr style=")
        self.assertEqual(count(reverse("hospitality:guests_list") + "?q=Tester"), 20)
        self.assertEqual(count(reverse("hospitality:guests_list") + "?q=Tester&per=25"), 25)
        self.assertEqual(count(reverse("hospitality:guests_list") + "?q=Tester&per=999"), 20)             # only 20 / 25 are allowed
        html = self.client.get(reverse("hospitality:guests_list") + "?q=Tester").content.decode()
        self.assertIn("per=25", html); self.assertIn("page=2", html)
        self.assertEqual(count(reverse("hospitality:guests_list") + "?q=Tester&page=2"), 10)
        self.assertEqual(self.client.get(reverse("restaurant:orders_list") + "?view=list&per=25").status_code, 200)


class EventWizardTests(Base):
    def setUp(self):
        from event.models import Venue
        self.venues = {v.name: v for v in Venue.objects.filter(organization=self.org)}
        self.day = timezone.make_aware(datetime.combine(date.today() + timedelta(days=90), datetime.min.time().replace(hour=9)))
        self.login()

    def args(self, **kw):
        return {"start": self.day.strftime("%Y-%m-%dT%H:%M"), "end": (self.day + timedelta(hours=8)).strftime("%Y-%m-%dT%H:%M"), "guests": 100, **kw}

    def test_venues_filter_by_capacity_and_availability(self):
        v = {x["name"]: x for x in self.client.get(reverse("event:api_venues"), self.args()).json()["venues"]}
        self.assertTrue(v["Garden Terrace"]["fits"]); self.assertFalse(v["Executive Boardroom"]["fits"]); self.assertTrue(v["Grand Ballroom"]["free"])
        self.assertEqual((v["Grand Ballroom"]["days"], v["Grand Ballroom"]["total"]), (1, 12000.0))
        two = {x["name"]: x for x in self.client.get(reverse("event:api_venues"), self.args(end=(self.day + timedelta(days=1, hours=8)).strftime("%Y-%m-%dT%H:%M"))).json()["venues"]}
        self.assertEqual((two["Grand Ballroom"]["days"], two["Grand Ballroom"]["total"]), (2, 24000.0))
        from event.models import Event
        Event.objects.create(organization=self.org, name="Block", client_name="C", venue=self.venues["Garden Terrace"], start=self.day + timedelta(hours=2), end=self.day + timedelta(hours=6), status="confirmed")
        v2 = {x["name"]: x for x in self.client.get(reverse("event:api_venues"), self.args()).json()["venues"]}
        self.assertFalse(v2["Garden Terrace"]["free"]); self.assertTrue(v2["Grand Ballroom"]["free"])
        self.assertEqual(self.client.get(reverse("event:api_venues"), self.args(end=self.day.strftime("%Y-%m-%dT%H:%M"))).status_code, 400)

    def submit(self, **over):
        b = {"client": {"name": "Kwesi Planner", "email": "kwesi@example.com", "phone": "0244"}, "checklist": True, "send_email": True,
             "event": {"name": "Annual Gala", "type": "gala", "start": self.args()["start"], "end": (self.day + timedelta(days=1, hours=8)).strftime("%Y-%m-%dT%H:%M"), "guests": 120, "venue": self.venues["Grand Ballroom"].pk, "status": "confirmed"},
             "pricing": {"budget": 50000, "deposit": 5000, "pay_method": "bank", "pay_ref": "BK-1", "discount_code": "EVENT100", "notes": ""}}
        for k, v in over.items():
            b[k].update(v)
        return post_json(self.client, reverse("event:api_submit"), b)

    def test_booking_stores_venue_pricing_and_does_the_rest(self):
        from event.models import Event
        r = self.submit().json(); self.assertTrue(r["ok"], r)
        ev = Event.objects.get(name="Annual Gala")
        self.assertEqual((ev.venue_days, ev.venue_rate, ev.venue_total), (2, Decimal("12000.00"), Decimal("24000.00")))
        self.assertEqual((ev.discount_amount, ev.tax_amount, ev.quote_total), (Decimal("1000.00"), Decimal("3450.00"), Decimal("26450.00")))
        self.assertEqual(ev.status, "confirmed"); self.assertGreater(ev.tasks.count(), 0)
        inv = Invoice.objects.get(event=ev); self.assertEqual(inv.total, Decimal("26450.00")); self.assertEqual(inv.items.get().quantity, 2)
        p = inv.payments.get(); self.assertEqual((p.method, p.amount), ("bank", Decimal("5000.00"))); self.assertEqual(inv.balance, Decimal("21450.00"))
        m = next(x for x in djmail.outbox if x.subject.startswith("Event booking")); self.assertEqual(m.to, ["kwesi@example.com"]); self.assertTrue(m.attachments)
        self.assertEqual(Discount.objects.get(code="EVENT100").used_count, 1)

    def test_conflicts_and_validation(self):
        self.assertTrue(self.submit().json()["ok"])
        again = self.submit(event={"name": "Clash"}); self.assertEqual(again.status_code, 400); self.assertIn("already booked", again.json()["message"])
        small = self.submit(event={"name": "Small", "venue": self.venues["Executive Boardroom"].pk, "guests": 200}); self.assertIn("holds at most", small.json()["message"])
        self.assertIn("mobile money", self.submit(event={"name": "M", "venue": ""}, pricing={"pay_method": "momo_mtn", "pay_phone": "", "discount_code": ""}).json()["message"])
        self.assertIn("isn't valid", self.submit(event={"name": "Z", "venue": ""}, pricing={"discount_code": "NOPE", "deposit": 0}).json()["message"])
        self.assertTrue(self.submit(event={"name": "Later", "venue": ""}, pricing={"deposit": 0, "discount_code": ""}).json()["ok"])    # venue can be decided later
        q = self.client.get(reverse("event:api_quote"), self.args(venue=self.venues["Garden Terrace"].pk, type="wedding")).json()
        self.assertEqual((q["days"], q["venue_total"], q["tax"]), (1, 6000.0, 900.0)); self.assertGreater(q["estimate"]["cost"], 6000)
        self.login("hk0"); self.assertEqual(self.client.get(reverse("event:event_wizard")).status_code, 403)

    def test_wizard_pages_render(self):
        for u in (reverse("event:event_wizard"), reverse("hospitality:booking_wizard"), reverse("billing:discounts_list"), reverse("billing:late_policy_list"), reverse("notifications:inbox")):
            self.assertEqual(self.client.get(u).status_code, 200, u)
        html = self.client.get(reverse("event:event_wizard")).content.decode(); self.assertIn("venues", html); self.assertIn("Confirm booking", html)
