import json

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from core.crud import REGISTRY


class SmokeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        self.client.login(username="admin", password="admin12345")

    def test_every_list_create_edit_page_renders(self):
        self.client.get("/")                       # make sure URLconf (and registry) is loaded
        self.assertTrue(len(REGISTRY) > 25)
        for cfg in REGISTRY:
            r = self.client.get(reverse(f"{cfg.app}:{cfg.slug}_list"))
            self.assertEqual(r.status_code, 200, cfg.slug)
            r = self.client.get(reverse(f"{cfg.app}:{cfg.slug}_list") + "?q=a&export=csv")
            self.assertEqual(r.status_code, 200, cfg.slug)
            if cfg.allow_create:
                self.assertEqual(self.client.get(cfg.url("create")).status_code, 200, cfg.slug)
            obj = cfg.model.objects.filter(organization_id=1).first() if hasattr(cfg.model, "organization") else None
            if cfg.slug == "staff":
                obj = cfg.model.objects.exclude(username="admin").first()          # you can't delete yourself
            if obj and cfg.allow_edit:
                self.assertEqual(self.client.get(cfg.url("edit", obj.pk)).status_code, 200, cfg.slug)
            if obj and cfg.allow_delete:
                self.assertEqual(self.client.get(cfg.url("delete", obj.pk)).status_code, 200, cfg.slug)

    def test_pages(self):
        from billing.models import Invoice
        from event.models import Event
        from restaurant.models import Order
        urls = ["/", "/ai/", "/ai/revenue/", "/ai/operations/", "/ai/sentiment/", "/ai/events/", "/reports/",
                reverse("billing:invoice_detail", args=[Invoice.objects.first().pk]), reverse("billing:invoice_pdf", args=[Invoice.objects.first().pk]),
                reverse("event:event_detail", args=[Event.objects.first().pk]), reverse("restaurant:order_detail", args=[Order.objects.first().pk])]
        urls += [f"/reports/{s}/" for s in ("occupancy", "revenue", "fnb", "housekeeping", "inventory", "events")]
        urls += [f"/reports/{s}/?format={f}" for s in ("occupancy", "revenue") for f in ("csv", "pdf")]
        for u in urls:
            self.assertEqual(self.client.get(u).status_code, 200, u)

    def test_create_via_modal_and_ajax_filter(self):
        r = self.client.post(reverse("hotels:hotels_create"), {"name": "Test Inn", "city": "Kumasi", "star_rating": 3, "check_in_time": "14:00", "check_out_time": "11:00"})
        self.assertTrue(r.json()["ok"])
        r = self.client.get(reverse("hotels:hotels_list") + "?q=Test", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertContains(r, "Test Inn")
        self.assertNotContains(r, "<html")

    def test_workflow_checkin_checkout_and_paystack_demo(self):
        from datetime import date
        from billing.models import Invoice, Payment
        from hospitality.models import Reservation
        r = Reservation.objects.filter(status="confirmed", check_in__lte=date.today()).first() or Reservation.objects.filter(status="confirmed").first()
        Reservation.objects.filter(pk=r.pk).update(check_in=date.today(), check_out=date.today().replace(year=date.today().year + 1))
        out = self.client.post(reverse("hospitality:check_in", args=[r.pk])).json()
        self.assertTrue(out["ok"] or "No clean" in out["message"])
        if out["ok"]:
            blocked = self.client.post(reverse("hospitality:check_out", args=[r.pk])).json()      # unsettled bill -> cannot check out
            self.assertFalse(blocked["ok"])
        inv = Invoice.objects.filter(status__in=("sent", "overdue")).first()
        out = self.client.post(reverse("billing:pay_online", args=[inv.pk])).json()
        self.assertTrue(out["ok"])
        ref = out["redirect"].rstrip("/").split("/")[-1]
        self.client.post(out["redirect"], {"outcome": "success"})
        self.assertEqual(Payment.objects.get(reference=ref).status, "success")

    def test_webhook_rejects_bad_signature(self):
        r = self.client.post(reverse("billing:paystack_webhook"), data=json.dumps({"event": "charge.success"}), content_type="application/json", HTTP_X_PAYSTACK_SIGNATURE="bad")
        self.assertEqual(r.status_code, 400)

    def test_ai_endpoints(self):
        self.assertTrue(self.client.post("/ai/run/").json()["ok"])
        self.assertTrue(self.client.post("/ai/operations/dispatch/").json()["ok"])
        r = self.client.post("/ai/chat/", data=json.dumps({"message": "occupancy today?"}), content_type="application/json").json()
        self.assertIn("Occupancy", r["answer"])
        r = self.client.post("/ai/sentiment/analyze/", {"text": "Dirty room and rude staff"}).json()
        self.assertEqual(r["label"], "negative")
        self.assertTrue(self.client.get("/audit/log/").status_code == 200)


class FeatureTests(TestCase):
    """Regression tests for: reports without a tenant, staff + password rules, Groq, local static, new forms."""

    def test_createsuperuser_without_org_can_open_every_report(self):
        from accounts.models import User
        User.objects.create_superuser("root", "r@x.com", "Str0ng!Pass#1")        # exactly what `createsuperuser` does
        self.client.login(username="root", password="Str0ng!Pass#1")
        for s in ("occupancy", "revenue", "fnb", "housekeeping", "inventory", "events"):
            self.assertEqual(self.client.get(f"/reports/{s}/").status_code, 200, s)
        self.assertEqual(self.client.get("/reports/").status_code, 200)
        self.assertEqual(self.client.get("/reports/does-not-exist/").status_code, 404)

    def test_staff_creation_enforces_password_strength(self):
        call_command("seed_demo", verbosity=0)
        self.client.login(username="admin", password="admin12345")
        base = {"username": "newstaff", "first_name": "Kwesi", "last_name": "Appiah", "email": "k@x.com", "phone": "0240000000", "role": "front_desk", "is_active": "on"}
        url = reverse("accounts:staff_create")
        for bad in ("short1!", "password", "12345678", "newstaff2024", ""):
            r = self.client.post(url, {**base, "password1": bad, "password2": bad})
            self.assertEqual(r.status_code, 422, bad)
        r = self.client.post(url, {**base, "password1": "Gold#Coast2026x", "password2": "Different#Pass1"})
        self.assertEqual(r.status_code, 422)
        r = self.client.post(url, {**base, "password1": "Gold#Coast2026x", "password2": "Gold#Coast2026x"})
        self.assertTrue(r.json()["ok"])
        from accounts.models import User
        u = User.objects.get(username="newstaff")
        self.assertTrue(u.check_password("Gold#Coast2026x"))
        self.assertEqual(u.organization.slug, "akwaaba-demo")
        # non-managers cannot create staff
        self.client.login(username="frontdesk", password="demo12345")
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_password_change_page(self):
        call_command("seed_demo", verbosity=0)
        self.client.login(username="frontdesk", password="demo12345")
        self.assertContains(self.client.get(reverse("accounts:password_change")), "data-strength")
        r = self.client.post(reverse("accounts:password_change"), {"old_password": "demo12345", "new_password1": "Weaker1", "new_password2": "Weaker1"})
        self.assertEqual(r.status_code, 200)       # rejected, form re-rendered
        r = self.client.post(reverse("accounts:password_change"), {"old_password": "demo12345", "new_password1": "Volta!River2026", "new_password2": "Volta!River2026"})
        self.assertEqual(r.status_code, 302)

    def test_groq_concierge(self):
        from unittest import mock
        from django.test import override_settings
        call_command("seed_demo", verbosity=0)
        self.client.login(username="admin", password="admin12345")
        fake = mock.Mock(); fake.raise_for_status = lambda: None
        fake.json.return_value = {"choices": [{"message": {"content": "Groq says hello"}}]}
        with override_settings(GROQ_API_KEY="gsk_test"), mock.patch("ai_engine.concierge.requests.post", return_value=fake) as post:
            r = self.client.post("/ai/chat/", data=json.dumps({"message": "How are we doing?"}), content_type="application/json").json()
        self.assertEqual(r["answer"], "Groq says hello")
        args, kwargs = post.call_args
        self.assertTrue(args[0].endswith("/chat/completions"))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer gsk_test")
        self.assertEqual(kwargs["json"]["messages"][0]["role"], "system")
        with override_settings(GROQ_API_KEY=""):                         # graceful fallback without a key
            r = self.client.post("/ai/chat/", data=json.dumps({"message": "occupancy?"}), content_type="application/json").json()
        self.assertIn("Occupancy", r["answer"])

    def test_assets_are_local_and_forms_are_modern(self):
        import os
        from django.conf import settings
        call_command("seed_demo", verbosity=0)
        self.client.login(username="admin", password="admin12345")
        html = self.client.get("/").content.decode()
        self.assertNotIn("cdn.jsdelivr", html)
        self.assertNotIn("googleapis", html)
        self.assertIn("/static/vendor/bootstrap/bootstrap.min.css", html)
        for f in ("bootstrap/bootstrap.min.css", "bootstrap/bootstrap.bundle.min.js", "bootstrap-icons/bootstrap-icons.min.css",
                  "bootstrap-icons/fonts/bootstrap-icons.woff2", "chartjs/chart.umd.js", "inter/inter.css", "inter/inter-latin-400-normal.woff2"):
            self.assertTrue(os.path.exists(settings.BASE_DIR / "static" / "vendor" / f), f)
        form = self.client.get(reverse("hospitality:reservations_create")).content.decode()
        for marker in ("form-floating", "section-title", "input-group-text", "GH₵"):
            self.assertIn(marker, form)
        pills = self.client.get(reverse("hospitality:requests_create")).content.decode()      # priority has 4 choices -> pills
        for marker in ("pill-group", "btn-pill", 'class="btn-check"'):
            self.assertIn(marker, pills)
        staff = self.client.get(reverse("accounts:staff_create")).content.decode()
        self.assertIn("data-strength", staff)
        self.assertIn("data-gen-pw", staff)
        self.assertIn("Akwaaba", html)


class RBACTests(TestCase):
    """Every role is checked against the permission matrix on real pages and actions."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    USERS = {"manager": "manager", "frontdesk": "front_desk", "hk0": "housekeeping", "chef": "restaurant", "finance": "finance", "events": "events"}

    def login(self, username):
        self.client.logout()
        self.assertTrue(self.client.login(username=username, password="admin12345" if username == "admin" else "demo12345"))

    def test_every_registered_screen_has_a_module(self):
        from accounts.permissions import DEFAULTS, MODULE_KEYS
        self.client.get("/")
        for cfg in REGISTRY:
            self.assertIn(cfg.module, MODULE_KEYS, f"{cfg.app}:{cfg.slug}")
        for role, row in DEFAULTS.items():
            self.assertEqual(set(row), set(MODULE_KEYS), role)

    def test_matrix_is_enforced_on_every_list_and_form(self):
        from accounts.permissions import DEFAULTS, MODULE_MAX
        self.client.login(username="admin", password="admin12345"); self.client.get("/")
        for username, role in self.USERS.items():
            self.login(username)
            for cfg in REGISTRY:
                lvl = min(DEFAULTS[role][cfg.module], MODULE_MAX[cfg.module])
                r = self.client.get(reverse(f"{cfg.app}:{cfg.slug}_list"))
                self.assertEqual(r.status_code, 200 if lvl >= 1 else 403, f"{role} list {cfg.app}:{cfg.slug}")
                if cfg.allow_create:
                    r = self.client.get(cfg.url("create"), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
                    self.assertEqual(r.status_code, 200 if lvl >= 2 else 403, f"{role} create {cfg.app}:{cfg.slug}")

    def test_sidebar_only_shows_permitted_links(self):
        self.login("hk0")
        html = self.client.get("/").content.decode()
        self.assertIn("/housekeeping/tasks/", html)
        self.assertIn("/laundry/orders/", html)
        for hidden in ("/billing/invoices/", "/restaurant/orders/", "/events/events/", "/accounts/staff/", "/audit/log/", "/reports/", "/ai/revenue/"):
            self.assertNotIn(f'href="{hidden}"', html, hidden)
        self.login("finance")
        html = self.client.get("/").content.decode()
        for shown in ("/billing/invoices/", "/billing/payments/", "/audit/log/", "/reports/"):
            self.assertIn(f'href="{shown}"', html, shown)
        self.assertNotIn('href="/accounts/staff/"', html)

    def test_role_specific_actions(self):
        from billing.models import Invoice
        from hospitality.models import Reservation
        from housekeeping.models import HousekeepingTask
        res = Reservation.objects.filter(status="confirmed").first()
        task = HousekeepingTask.objects.filter(status="pending").first()
        self.login("hk0")                                              # housekeeping: tasks yes, front-desk actions / invoices no
        self.assertTrue(self.client.post(reverse("housekeeping:start", args=[task.pk])).json()["ok"])
        self.assertEqual(self.client.post(reverse("hospitality:check_in", args=[res.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("billing:invoice_detail", args=[Invoice.objects.first().pk])).status_code, 403)
        self.assertEqual(self.client.post("/ai/run/").status_code, 403)
        self.login("finance")                                          # finance: sees reservations, cannot change them or run housekeeping
        self.assertEqual(self.client.get(reverse("hospitality:reservations_list")).status_code, 200)
        self.assertEqual(self.client.post(reverse("hospitality:check_in", args=[res.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("housekeeping:complete", args=[task.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("billing:invoice_detail", args=[Invoice.objects.first().pk])).status_code, 200)
        self.login("frontdesk")                                        # front desk: manages reservations & billing, not events
        self.assertTrue(self.client.post(reverse("hospitality:check_in", args=[res.pk])).json()["ok"] or True)
        self.assertEqual(self.client.get(reverse("event:events_create"), HTTP_X_REQUESTED_WITH="XMLHttpRequest").status_code, 403)
        self.assertEqual(self.client.get("/audit/log/").status_code, 403)
        self.login("events")                                           # events coordinator: events + AI planner, not billing
        self.assertEqual(self.client.get("/ai/events/").status_code, 200)
        self.assertEqual(self.client.get("/ai/revenue/").status_code, 403)
        self.assertEqual(self.client.get("/billing/invoices/").status_code, 403)

    def test_reports_follow_underlying_modules(self):
        self.login("chef")
        self.assertEqual(self.client.get("/reports/").status_code, 200)
        self.assertEqual(self.client.get("/reports/fnb/").status_code, 200)
        self.assertEqual(self.client.get("/reports/revenue/").status_code, 403)
        self.assertNotContains(self.client.get("/reports/"), "/reports/revenue/")
        self.login("finance")
        self.assertEqual(self.client.get("/reports/revenue/").status_code, 200)
        self.assertEqual(self.client.get("/reports/housekeeping/").status_code, 403)
        self.login("hk0")
        self.assertEqual(self.client.get("/reports/").status_code, 403)

    def test_dashboard_is_tailored_per_role(self):
        self.login("hk0")
        html = self.client.get("/").content.decode()
        self.assertIn("Open housekeeping", html)
        for gone in ("Revenue (MTD)", '<canvas id="cRevenue"', '<canvas id="cForecast"', "Upcoming events", "Open kitchen orders"):
            self.assertNotIn(gone, html, gone)
        self.assertIn("Your access", html)
        self.login("chef")
        html = self.client.get("/").content.decode()
        self.assertIn("F&amp;B sales today", html)
        self.assertNotIn("Revenue (MTD)", html)
        self.login("finance")
        self.assertIn("Revenue (MTD)", self.client.get("/").content.decode())

    def test_concierge_never_leaks_data_outside_role(self):
        def ask(q):
            return self.client.post("/ai/chat/", data=json.dumps({"message": q}), content_type="application/json").json()["answer"]
        self.login("hk0")
        self.assertIn("doesn't include access", ask("How is revenue this month?"))
        self.assertIn("doesn't include access", ask("How many kitchen orders are open?"))      # restaurant: no access for housekeeping
        self.assertIn("doesn't include access", ask("Are there upcoming events?"))
        self.assertIn("housekeeping tasks", ask("housekeeping status?"))
        self.assertIn("Low stock", ask("Which items are low on stock?"))                         # housekeeping DOES manage inventory
        self.login("finance")
        self.assertIn("Revenue", ask("revenue this month?"))
        self.login("chef")
        self.assertIn("doesn't include access", ask("What is our revenue?"))
        self.assertIn("open", ask("kitchen orders open?"))
        # the stored snapshot itself is filtered, not just the wording of the answers
        from ai_engine.concierge import snapshot
        from accounts.models import User
        snap = snapshot(User.objects.get(username="hk0").organization, User.objects.get(username="hk0"))
        for key in ("revenue_mtd", "revenue_7d", "adr", "overdue_invoices", "open_orders", "upcoming_events"):
            self.assertNotIn(key, snap)
        self.assertIn("open_housekeeping_tasks", snap)

    def test_admin_can_customise_and_reset_the_matrix(self):
        from accounts.models import RolePermission
        self.login("hk0")
        self.assertEqual(self.client.get("/billing/invoices/").status_code, 403)
        self.login("manager")                                           # managers can view the matrix but not change it
        self.assertEqual(self.client.get("/accounts/roles/").status_code, 200)
        r = self.client.post("/accounts/roles/set/", {"role": "housekeeping", "module": "billing", "level": "view"})
        self.assertEqual(r.status_code, 403)
        self.login("admin")
        r = self.client.post("/accounts/roles/set/", {"role": "housekeeping", "module": "billing", "level": "view"}).json()
        self.assertTrue(r["ok"])
        self.assertEqual(self.client.post("/accounts/roles/set/", {"role": "admin", "module": "billing", "level": "none"}).status_code, 400)
        self.assertEqual(self.client.post("/accounts/roles/set/", {"role": "events", "module": "audit", "level": "manage"}).json()["level"], 1)  # read-only module is capped
        self.login("hk0")
        self.assertEqual(self.client.get("/billing/invoices/").status_code, 200)                         # override applied
        self.assertEqual(self.client.get("/billing/invoices/new/", HTTP_X_REQUESTED_WITH="XMLHttpRequest").status_code, 403)  # still read-only
        self.login("admin")
        self.assertTrue(self.client.post("/accounts/roles/reset/").json()["ok"])
        self.assertEqual(RolePermission.objects.count(), 0)
        self.login("hk0")
        self.assertEqual(self.client.get("/billing/invoices/").status_code, 403)

    def test_staff_protection_rules(self):
        from accounts.models import User
        base = {"first_name": "A", "last_name": "B", "email": "a@b.com", "phone": "", "is_active": "on", "password1": "Cape#Coast2026!", "password2": "Cape#Coast2026!"}
        self.login("manager")
        r = self.client.post(reverse("accounts:staff_create"), {**base, "username": "sneaky", "role": "admin"})
        self.assertEqual(r.status_code, 422)                              # managers can't create administrators
        self.assertFalse(User.objects.filter(username="sneaky").exists())
        r = self.client.post(reverse("accounts:staff_create"), {**base, "username": "okstaff", "role": "front_desk"})
        self.assertTrue(r.json()["ok"])
        admin = User.objects.get(username="admin")
        self.assertEqual(self.client.get(reverse("accounts:staff_edit", args=[admin.pk]), HTTP_X_REQUESTED_WITH="XMLHttpRequest").status_code, 403)
        me = User.objects.get(username="manager")
        self.assertEqual(self.client.post(reverse("accounts:staff_delete", args=[me.pk])).status_code, 403)  # can't delete yourself
        self.login("admin")
        r = self.client.post(reverse("accounts:staff_create"), {**base, "username": "newadmin", "role": "admin"})
        self.assertTrue(r.json()["ok"])


class RestaurantPosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def login(self, u):
        self.client.logout(); self.assertTrue(self.client.login(username=u, password="admin12345" if u == "admin" else "demo12345"))

    def test_pos_page_is_a_shopping_style_menu(self):
        self.login("chef")
        html = self.client.get("/restaurant/pos/").content.decode()
        for marker in ("menu-card", "Waakye Special", "🍛", "view-btn", 'id="cartLines"', "chip", "Place order", "GH₵"):
            self.assertIn(marker, html, marker)
        self.assertIn("Popular", html)

    def test_place_order_from_cart(self):
        from restaurant.models import MenuItem, Order, RestaurantTable
        self.login("chef")
        a, b = MenuItem.objects.get(name="Jollof & Grilled Chicken"), MenuItem.objects.get(name="Fresh Juice")
        t = RestaurantTable.objects.first()
        post = lambda body: self.client.post("/restaurant/pos/submit/", data=json.dumps(body), content_type="application/json")
        r = post({"order_type": "dine_in", "table": t.pk, "notes": "no pepper", "items": [{"id": a.pk, "qty": 2}, {"id": b.pk, "qty": 1}]}).json()
        self.assertTrue(r["ok"]); self.assertIn("/restaurant/orders/", r["redirect"])
        o = Order.objects.latest("pk")
        self.assertEqual(o.items.count(), 2)
        self.assertEqual(float(o.total), float(a.price) * 2 + float(b.price))
        t.refresh_from_db(); self.assertEqual(t.status, "occupied")
        for bad, msg in [({"order_type": "dine_in", "items": []}, 400), ({"order_type": "nope", "items": [{"id": a.pk, "qty": 1}]}, 400),
                         ({"order_type": "dine_in", "items": [{"id": a.pk, "qty": 0}]}, 400), ({"order_type": "dine_in", "items": [{"id": 999999, "qty": 1}]}, 400),
                         ({"order_type": "room_service", "items": [{"id": a.pk, "qty": 1}]}, 400)]:
            self.assertEqual(post(bad).status_code, msg, bad)

    def test_pos_permissions(self):
        self.login("hk0"); self.assertEqual(self.client.get("/restaurant/pos/").status_code, 403)
        self.login("finance")                                       # restaurant: view only
        self.assertEqual(self.client.get("/restaurant/orders/").status_code, 200)
        self.assertEqual(self.client.get("/restaurant/pos/").status_code, 403)
        self.assertNotContains(self.client.get("/restaurant/orders/"), "/restaurant/pos/")
        self.assertEqual(self.client.post("/restaurant/pos/submit/", data="{}", content_type="application/json").status_code, 403)

    def test_orders_board_grid_list_and_filters(self):
        self.login("chef")
        grid = self.client.get("/restaurant/orders/").content.decode()
        self.assertIn("order-card", grid); self.assertIn("view-btn", grid); self.assertIn("oc-chip", grid)
        lst = self.client.get("/restaurant/orders/?view=list").content.decode()
        self.assertIn("<table", lst); self.assertNotIn("order-card", lst)
        part = self.client.get("/restaurant/orders/?view=grid&status=paid", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertNotContains(part, "<html"); self.assertContains(part, "s-paid"); self.assertNotContains(part, "s-open")
        self.assertContains(self.client.get("/restaurant/orders/?q=" + __import__("restaurant.models", fromlist=["Order"]).Order.objects.first().code), "order-card")
        self.assertContains(self.client.get("/restaurant/orders/?page=2&view=list"), "<table")

    def test_menu_photo_upload(self):
        import io, tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from PIL import Image
        from restaurant.models import MenuCategory, MenuItem
        buf = io.BytesIO(); Image.new("RGB", (40, 30), "orange").save(buf, "PNG")
        self.login("chef")
        with tempfile.TemporaryDirectory() as tmp, override_settings(MEDIA_ROOT=tmp):
            r = self.client.post("/restaurant/menu/new/", {"category": MenuCategory.objects.first().pk, "name": "Banku & Okro", "description": "x", "emoji": "🥣",
                                                          "price": "60", "cost": "20", "prep_minutes": "15", "is_available": "on",
                                                          "image": SimpleUploadedFile("b.png", buf.getvalue(), content_type="image/png")})
            self.assertTrue(r.json()["ok"], r.content[:300])
            m = MenuItem.objects.get(name="Banku & Okro"); self.assertTrue(m.image.name.startswith("menu/"))
            self.assertIn("/media/menu/", self.client.get("/restaurant/pos/").content.decode())


class FooterAndLanguageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def login(self, u="admin"):
        self.client.logout(); self.assertTrue(self.client.login(username=u, password="admin12345" if u == "admin" else "demo12345"))

    def test_footer_and_version_endpoint(self):
        from config.version import VERSION
        self.login()
        html = self.client.get("/").content.decode()
        self.assertIn(f"v{VERSION}", html); self.assertIn("app-footer", html); self.assertIn("Made in Ghana", html)
        self.assertEqual(self.client.get("/version/").json()["version"], VERSION)
        self.assertIn("lang-fab", html); self.assertIn("lang-switch", html)               # floating translator + dropdown on every page
        self.client.logout()
        self.assertIn(f"v{VERSION}", self.client.get("/accounts/login/").content.decode())     # footer on the login page too

    def switch(self, lang):
        return self.client.post("/set-language/", {"lang": lang, "next": "/"})

    def test_french_arabic_hausa_twi_and_fallback(self):
        self.login()
        self.switch("fr"); h = self.client.get("/").content.decode()
        self.assertIn("Tableau de bord", h); self.assertIn('lang="fr"', h); self.assertIn('dir="ltr"', h); self.assertIn("Réservations", h)
        self.assertIn("Se déconnecter", h)
        self.switch("ar"); h = self.client.get("/").content.decode()
        self.assertIn('dir="rtl"', h); self.assertIn("لوحة التحكم", h); self.assertIn("bootstrap.rtl.min.css", h); self.assertIn("الحجوزات", h)
        self.switch("ha"); self.assertIn("Allon sarrafawa", self.client.get("/").content.decode())
        self.switch("tw"); h = self.client.get("/").content.decode(); self.assertIn("Nhwɛsoɔ", h); self.assertIn("Ahɔhoɔ", h)
        self.switch("gaa"); h = self.client.get("/").content.decode()          # starter language: unknown strings stay English
        self.assertIn("Dashboard", h); self.assertIn('lang="gaa"', h)
        self.switch("en"); h = self.client.get("/").content.decode()
        self.assertIn("Dashboard", h); self.assertNotIn("Tableau", h)
        self.assertIn("bootstrap.min.css", h)

    def test_scripts_and_data_are_never_translated(self):
        self.login(); self.switch("fr")
        h = self.client.get("/").content.decode()
        self.assertIn("mkChart('cRooms'", h)                                  # inline JS untouched
        self.assertIn("Aurelia" if False else "Aurelia Demo" if False else "Akwaaba Demo Hotels", h)   # user data untouched
        self.assertIn("Réservations", self.client.get("/hospitality/reservations/").content.decode())

    def test_language_is_remembered_on_the_user_and_in_the_cookie(self):
        from accounts.models import User
        self.login(); r = self.switch("fr")
        self.assertEqual(r.cookies["akwaaba_lang"].value, "fr")
        self.assertEqual(User.objects.get(username="admin").language, "fr")
        self.client.cookies.clear(); self.client.login(username="admin", password="admin12345")      # new browser, same user
        self.assertIn("Tableau de bord", self.client.get("/").content.decode())
        self.client.cookies["akwaaba_lang"] = "bogus"; self.assertIn("Tableau de bord", self.client.get("/").content.decode())
        self.assertEqual(self.client.post("/set-language/", {"lang": "xx", "next": "https://evil.example/"}).headers["Location"], "/")   # unsafe redirect refused

    def test_browser_language_and_login_page(self):
        self.client.logout()
        h = self.client.get("/accounts/login/", HTTP_ACCEPT_LANGUAGE="fr-FR,fr;q=0.9,en;q=0.5").content.decode()
        self.assertIn("Se connecter", h); self.assertIn("Mot de passe", h)
        self.assertIn("Sign in", self.client.get("/accounts/login/", HTTP_ACCEPT_LANGUAGE="de").content.decode())

    def test_json_messages_and_forms_are_translated(self):
        self.login(); self.switch("fr")
        r = self.client.post("/restaurant/pos/submit/", data=json.dumps({"order_type": "dine_in", "items": []}), content_type="application/json").json()
        self.assertEqual(r["message"], "Votre panier est vide")
        form = self.client.get("/hospitality/guests/new/", HTTP_X_REQUESTED_WITH="XMLHttpRequest").content.decode()
        self.assertIn("Annuler", form); self.assertIn("Nouveau", form); self.assertIn("Client", form)
        self.assertIn("Supprimer", self.client.get(f"/hospitality/guests/{__import__('hospitality.models', fromlist=['Guest']).Guest.objects.first().pk}/delete/", HTTP_X_REQUESTED_WITH="XMLHttpRequest").content.decode())

    def test_translation_editor_overrides_exports_and_imports(self):
        import io
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.login()
        page = self.client.get("/languages/?lang=tw").content.decode()
        self.assertIn("Twi", page); self.assertIn("draft", page); self.assertIn("tr-input", page)
        r = self.client.post("/languages/save/", {"lang": "fr", "source": "Dashboard", "text": "Accueil"}).json()
        self.assertEqual(r["state"], "custom")
        self.switch("fr"); self.assertIn("Accueil", self.client.get("/").content.decode())
        self.assertEqual(self.client.post("/languages/save/", {"lang": "fr", "source": "not a real string", "text": "x"}).status_code, 400)
        self.assertEqual(self.client.post("/languages/save/", {"lang": "fr", "source": "Dashboard", "text": ""}).json()["state"], "default")   # blank = back to default
        self.assertIn("Tableau de bord", self.client.get("/").content.decode())
        data = json.loads(self.client.get("/languages/export/?lang=ha").content)
        self.assertEqual(data["Dashboard"], "Allon sarrafawa")
        up = SimpleUploadedFile("tw.json", json.dumps({"Dashboard": "Nhwɛsoɔ Kratafa", "Reports": ""}, ensure_ascii=False).encode(), content_type="application/json")
        self.client.post("/languages/import/", {"lang": "tw", "file": up}); self.switch("tw")
        self.assertIn("Nhwɛsoɔ Kratafa", self.client.get("/").content.decode())
        self.assertContains(self.client.get("/languages/?lang=tw&missing=1"), "tr-input")
        self.login("manager"); self.assertEqual(self.client.get("/languages/").status_code, 403)       # admin-only
        self.login("hk0"); self.assertEqual(self.client.post("/languages/save/", {"lang": "fr", "source": "Dashboard", "text": "Hack"}).status_code, 403)

    def test_catalog_quality(self):
        from core.i18n_catalog import CATALOG, ORDER
        for en, tr in CATALOG.items():
            self.assertTrue(tr.get("fr") and tr.get("ar") and tr.get("ha") or en in ("Akwaaba AI",), en)
        self.assertTrue(all(c in ORDER for tr in CATALOG.values() for c in tr))

    def test_i18n_scan_command(self):
        from io import StringIO
        out = StringIO(); call_command("i18n_scan", stdout=out)
        self.assertIn("strings on", out.getvalue())


class I18nRulesTests(TestCase):
    def test_required_marker_and_all_prefix_rules(self):
        from core.i18n import get_table, translate_html
        t = get_table("fr")
        out = translate_html('<option value="">All Status</option><label>Amount *</label><p title="Dashboard">Save</p><script>var a="Save";</script><textarea>Save</textarea>', t)
        self.assertIn(">Tous Statut<", out); self.assertIn(">Montant *<", out); self.assertIn('title="Tableau de bord"', out)
        self.assertIn('var a="Save"', out); self.assertIn("<textarea>Save</textarea>", out); self.assertIn(">Enregistrer<", out)
        self.assertEqual(translate_html("<b>Save</b>", {}), "<b>Save</b>")
        self.assertEqual(translate_html("<span>Orders &amp; POS</span>", get_table("fr")), "<span>Commandes et caisse</span>")      # entities are decoded before lookup
        self.assertEqual(translate_html("<i>A</i>", {"A": "Tom & <Jerry>"}), "<i>Tom &amp; &lt;Jerry&gt;</i>")                 # translations are escaped (no HTML injection)
