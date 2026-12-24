# AgriTrace — Phase 2 Completion Report

**Phase:** 2 — PostgreSQL live, authentication, harvest CRUD, real dashboard data
**Date:** 30 November 2026

---

## What was built

### 1. PostgreSQL is live
- PostgreSQL 17 installed and running; `agritrace` database created.
- `database/schema.sql` applied — all 8 tables created (verified with `\dt`).
- `/health` now reports `"database": "connected"`.

### 2. Authentication (`routes/auth.py`)
- **Register** (`/register`) — full name, email, password, phone, role
  (farmer / buyer / transport / admin), location. Passwords hashed with
  Werkzeug; duplicate emails rejected with a friendly message.
- **Login** (`/login`) — email + password verified against the hash;
  session cookie stores the user id.
- **Logout** (`/logout`) — clears the session.
- **Protection** — `@login_required` decorator redirects guests to `/login`;
  `@role_required(...)` restricts pages by role (e.g. only farmers/admins
  can create harvest records). Dashboard is now login-protected.
- Navbar switches automatically: Login/Get Started ⇄ "Hi, Name (role)" + Dashboard/Logout.

### 3. Harvest CRUD (`routes/harvest.py`)
- **List** (`/harvest`) — farmers see their own records; admins see all.
- **Create** (`/harvest/new`) — crop (dropdown with suggestions; new crops
  are added to the catalogue automatically), quantity, unit, harvest date,
  quality grade, storage type/location, expected shelf life, status.
- **Edit** (`/harvest/<id>/edit`) and **Delete** (`/harvest/<id>/delete`,
  POST-only with confirmation) — ownership enforced: a farmer can only
  modify their own records.
- All queries are parameterised (SQL-injection safe); validation gives
  clear error messages.

### 4. Real dashboard data (`routes/main.py`)
- KPIs (total produce, available inventory, buyer-request count), recent
  harvests, crop-wise inventory and activity feed now come from
  PostgreSQL for the logged-in farmer. Panels are tagged **Live data**.
- Market prices and spoilage risk remain demo data (Phases 3–4) and are
  labelled as such. If the DB is unreachable, the dashboard falls back to
  demo data and says so.

### 5. Demo seed script (`seed_demo.py`)
- Creates a demo farmer (`demo@agritrace.in` / `demo1234`), 5 crops,
  5 harvest records and 5 market prices. Safe to re-run.

### 6. Supporting changes
- `database/db.py` — added `fetch_all`, `fetch_one`, `execute`,
  `execute_returning` helpers (dict rows, parameterised queries).
- `app.py` — registers auth + harvest blueprints; injects `current_user`
  into all templates; adds a `fmt_qty` Jinja filter.
- New templates: `auth/login.html`, `auth/register.html`,
  `harvest/list.html`, `harvest/form.html`, shared `components/sidebar.html`.
- New styles: flash messages, auth cards, forms, harvest table actions.

## Tests performed (all passed)

| Test | Result |
|---|---|
| `/health` reports database `connected` | ✅ |
| `/dashboard` without login → 302 to `/login` | ✅ |
| Register new farmer → redirect to login | ✅ |
| Login with correct password → dashboard | ✅ |
| Dashboard shows **Live data** + correct totals (1,790 kg / 1,010 kg for demo farmer) | ✅ |
| Create harvest (new crop "Brinjal" auto-added) | ✅ |
| Edit harvest quantity 150 → 175 | ✅ |
| Delete harvest (row removed) | ✅ |
| Wrong password rejected, still logged out | ✅ |
| Duplicate email rejected | ✅ |
| Buyer role blocked from `/harvest/new`, can view dashboard | ✅ |
| Logout → dashboard protected again | ✅ |
| Zero browser console errors on all pages | ✅ |

## Screenshots (`docs/screenshots/`)

`login.png`, `register.png`, `dashboard-live.png`, `harvest-list.png`,
`harvest-form.png`, `landing-loggedin.png`

## Known limitations

- Market price panel is still demo data (Phase 3 will use `market_prices`).
- Spoilage risk KPI is a demo estimate (AI model in Phase 4).
- No password reset / email verification yet (keep scope small for 30 days).
- Session auth only (no JWT) — appropriate for a server-rendered Flask app.

## Recommendation for Phase 3

1. Marketplace: buyer request CRUD (`buyer_requests` table) + farmer view of matching requests.
2. Market price pages: record prices per market (`market_prices`), show price comparison per crop on the dashboard (replace demo panel).
3. Keep the same patterns: blueprint + `login_required`/`role_required` + parameterised queries.
