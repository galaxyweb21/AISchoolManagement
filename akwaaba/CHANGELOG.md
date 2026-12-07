# Changelog

## 1.2.1
- Fix: `SQLite does not support JSONFields` on migrate – notification details no longer use a JSON column (works on any database)
- PostgreSQL / MySQL configuration via `DB_ENGINE` + `DB_*` variables or `DATABASE_URL`; `manage.py db_info` diagnostic

## 1.2.0
- Booking wizard (guest → stay → pricing & payment → review) with live availability, auto room-type/room filtering and stored nights × rate, discount, tax and totals
- Event wizard with venue filtering (capacity + availability), venue days × rate pricing, AI estimate and checklist
- Payments: cash, MTN / Telecel / AirtelTigo mobile money, POS card, bank, cheque (offline) or Paystack (online); partial online payments
- Services (payments, orders, laundry, requests) attach to checked-in guests only; restaurant & laundry can go on the final bill or be paid now; guests must settle everything before check-out
- Check-out page with late check-out fees (grace period + tiered % of the nightly rate, minimum, cap, VIP waiver, approved extensions)
- Notifications (bell + inbox) for check-out soon / due / overdue to admin, manager, front desk, finance and housekeeping; optional staff and guest emails
- Email outbox: booking, check-in, check-out, invoice and receipt emails (PDF attached) that fail silently offline and retry automatically
- Discounts with start / expiry dates, usage limits, conditions, automatic or code-based
- Pagination 20 / 25 per page; guest loyalty points optional
- Hundreds more translated strings (French, Arabic, Hausa; Twi/Ewe/Ga drafts) incl. emails and notifications

## 1.1.1
- Language translator: floating 🌐 button on every page (plus top bar, sidebar and login page)
- Footer pinned to the bottom of every page; version badge so you can confirm the update

## 1.1.0
- Restaurant: shopping-style POS ordering page (grid / list menu, categories, search, cart) and an orders board with grid / list views
- Multi-language UI: English, French, Arabic (RTL), Twi, Ewe, Ga (starter), Hausa – works fully offline; in-app translation editor
- Role-based access control with an admin-editable permission matrix
- Footer with version / build information and a `/version/` endpoint

## 1.0.0
- Initial release: hotel + events + F&B + billing (Paystack) + AI engine
