# AgriTrace — Project Architecture

**Project:** AI-Driven Agricultural Supply Chain & Post-Harvest Loss Prevention Platform
**Phase:** 1 — Foundation, architecture, database design, UI prototype

---

## 1. System Overview

AgriTrace is a web application with three layers:

```
┌─────────────────────────────────────────────────────────────┐
│  BROWSER (Frontend)                                          │
│  HTML5 + CSS3 + JavaScript  ·  Jinja2 templates              │
│  Landing page  ·  Dashboard UI preview                       │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP (Flask routes)
┌──────────────────────────▼──────────────────────────────────┐
│  FLASK APPLICATION (Backend)                                 │
│  app.py (factory)  ·  config.py  ·  routes/ (blueprints)     │
│  /  ·  /dashboard  ·  /health                                │
└──────────────────────────┬──────────────────────────────────┘
                           │ psycopg (prepared, not yet used
                           │ for queries in Phase 1)
┌──────────────────────────▼──────────────────────────────────┐
│  POSTGRESQL DATABASE                                         │
│  8 tables designed in database/schema.sql (applied Phase 2)  │
└─────────────────────────────────────────────────────────────┘
```

## 2. Frontend

| Concern | Choice | Why |
|---|---|---|
| Markup | HTML5 + Jinja2 templates | Server-rendered, SEO-friendly, no build step — ideal for a beginner project |
| Styling | Hand-written CSS3 (`static/css/`) | Full control of the brand look; no framework to learn |
| Icons | Inline SVG (Lucide-style paths) | Zero dependencies, works offline, no console errors |
| Fonts | Google Fonts (Fraunces + Inter) with system fallbacks | Premium look with graceful degradation |
| JS | Vanilla JavaScript (`static/js/main.js`) | Only UI helpers in Phase 1 (mobile nav, sidebar toggle) |

**Template structure**

- `templates/base.html` — shared layout (head, navbar/footer blocks).
- `templates/components/navbar.html`, `footer.html` — reusable partials.
- `templates/index.html` — landing page (hero, problem, solution, how-it-works, SDG, about).
- `templates/dashboard.html` — dashboard preview with sidebar layout.

## 3. Backend

- **Framework:** Flask 3, using the **application factory** pattern (`create_app()` in `app.py`).
- **Routing:** Flask **Blueprints** — `routes/main.py` (pages + health), `routes/auth.py` (register/login/logout + role guards), `routes/harvest.py` (harvest CRUD). Later phases add `routes/marketplace.py`, etc., and register them in `app.py` — the factory makes this a one-line change.
- **Configuration:** `config.py` reads environment variables (loaded from `.env` via python-dotenv). No secrets in source code.
- **Health check:** `GET /health` returns JSON with app status and database reachability. It never crashes, even if PostgreSQL is down.

## 4. Database

- **Engine:** PostgreSQL, accessed with **psycopg** (v3).
- **Connection module:** `database/db.py` — `get_connection()` + `check_database()`. Connection errors raise a clear `DatabaseUnavailable` exception instead of crashing the app.
- **Schema:** 8 tables (`users`, `crops`, `harvest_records`, `market_prices`, `buyer_requests`, `transport_providers`, `transport_requests`, `spoilage_assessments`) — see `docs/database_design.md` and `database/schema.sql`.
- **Phase 2 status:** schema is applied and live; auth + harvest CRUD query it directly. The app still renders the landing page if the DB is down.

## 5. Future Modules (roadmap)

| Phase | Module | Technology |
|---|---|---|
| 2 | Authentication + harvest CRUD | Flask sessions / Werkzeug hashing, PostgreSQL queries |
| 3 | Marketplace + market prices | Buyer requests, price comparison UI |
| 4 | Transport matching + spoilage risk | Matching logic, first ML model (scikit-learn) |
| 5 | Analytics + maps | Chart.js dashboards, Leaflet + OpenStreetMap |

## 6. Security & Quality Rules (applied from Phase 1)

- Secrets only in `.env` (git-ignored); `.env.example` holds placeholders.
- No fake backend functionality — demo data is labelled as demo.
- No unnecessary libraries; `requirements.txt` stays minimal.
- Responsive design (desktop / tablet / mobile) from day one.
