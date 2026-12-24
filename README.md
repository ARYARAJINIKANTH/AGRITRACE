# AgriTrace — AI-Driven Agricultural Supply Chain & Post-Harvest Loss Prevention Platform

A Flask + PostgreSQL web app connecting farmers, buyers and transport providers to manage harvests, compare market prices, coordinate transport and assess spoilage risk.

> **Status: Complete — all five project phases implemented.** The spoilage model is transparent rule-based v1 (not a trained ML model); maps use approximate demo coordinates; transport cost uses a ₹3/kg placeholder heuristic.

## Features

| Phase | Feature | Status |
|---|---|---|
| 1 | Responsive landing page, Flask structure, schema, `/health` | ✅ |
| 2 | Registration/login, roles, harvest CRUD, PostgreSQL dashboard | ✅ |
| 3 | Market price comparison/recording/trends; buyer request CRUD | ✅ |
| 4 | Transport profiles, requests, accept/status flow; spoilage risk scoring | ✅ |
| 5 | Chart.js inventory/harvest/price analytics; Leaflet market map | ✅ |

## Stack

- Python 3.10+ / Flask 3.1, Jinja2, HTML/CSS/JavaScript
- PostgreSQL 15+ / psycopg 3
- Chart.js 4 and Leaflet 1.9 (CDN-based; internet is needed for charts/map tiles)

## Project structure

```text
AgriTrace/
├── app.py                     # Flask factory and blueprint registration
├── config.py                  # env-driven configuration
├── seed_demo.py               # idempotent demo data
├── requirements.txt
├── .env.example               # safe placeholders; copy to .env
├── database/schema.sql        # PostgreSQL schema (8 tables)
├── database/db.py             # parameterised psycopg helpers
├── routes/                    # auth, harvest, prices, marketplace,
│   │                          # transport, spoilage, analytics, main
├── services/spoilage.py       # explainable rule-based score v1
├── templates/                 # Jinja views, forms and shared components
├── static/                    # CSS, JS, hero image
└── docs/                      # architecture, DB design, phase reports,
    └── screenshots/           # UI screenshots from the local test run
```

## Windows + VS Code setup

### 1. Prerequisites

Install Python 3.10+, VS Code, and PostgreSQL 15+ for the full app. During Python installation, enable **Add Python to PATH**. Open the project folder in VS Code (`File → Open Folder`) and use **Terminal → New Terminal**.

### 2. Create database and apply schema

In PowerShell, ensure PostgreSQL is running, then:

```powershell
psql -U postgres
CREATE DATABASE agritrace;
\q
psql -U postgres -d agritrace -f database\schema.sql
```

If `psql` is not found, add PostgreSQL's `bin` folder to PATH or use SQL Shell (psql). Set a password for the PostgreSQL user and keep it available for the next step.

### 3. Environment and dependencies

From the project root in the VS Code terminal:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
```

If PowerShell blocks activation, run once:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

Edit `.env` and set a unique `SECRET_KEY` and your local PostgreSQL values (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`). `.env` is ignored by Git; never commit credentials.

Install pinned dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Seed demo data and launch

```powershell
python seed_demo.py
python app.py
```

Open <http://127.0.0.1:5000>. Stop Flask with **Ctrl+C**.

Demo credentials (change passwords before any real deployment):

| Role | Email | Password |
|---|---|---|
| Farmer | `demo@agritrace.in` | `demo1234` |
| Buyer | `buyer@agritrace.in` | `buyer1234` |
| Transport provider | `transport@agritrace.in` | `transport1234` |

The seeder creates sample users/harvests/prices/buyer requests/provider profile/transport request/spoilage assessments. Treat those records as demo data, not live market data.

### 5. Useful routes

- `/` — public landing page (also works without PostgreSQL)
- `/register`, `/login`, `/logout` — account access
- `/dashboard` — logged-in dashboard
- `/harvest` — harvest CRUD
- `/prices` — market price comparison; `/prices/new` — record price
- `/buyers` — buyer marketplace
- `/transport` — transport request board; `/transport/profile` — provider profile
- `/spoilage` — spoilage assessment list
- `/analytics` — charts and approximate market map
- `/health` — database health JSON

## Notes and limitations

- Dashboard live values come from PostgreSQL. If the DB is unavailable, the public landing page remains usable and the dashboard presents a labelled demo fallback where appropriate.
- Spoilage scoring is an explainable **rule-based heuristic**, not machine learning, diagnosis, or a food-safety guarantee. Validate recommendations operationally before use.
- Transport cost is currently estimated at quantity × ₹3/kg; it is not a quote. Distance-aware calculation and real provider verification are future improvements.
- Market map coordinates are approximate examples around Coimbatore; use verified geocoding before operational use.
- Chart.js, Leaflet and OpenStreetMap tiles are external CDN/network dependencies; with no internet, app pages and APIs still work but visualizations may not load.
- Settings remains the only sidebar item marked **Soon**.
- This is a portfolio/student project, not a production system. Add CSRF protection, rate limiting, email verification, audit logging, secure secret management and production deployment controls before real use.

## Reports and screenshots

- `docs/phase_1_report.md` through `docs/phase_5_report.md`
- `docs/project_architecture.md`, `docs/database_design.md`
- `docs/screenshots/` — phase screenshots, including `prices.png`, `buyers.png`, `transport.png`, `spoilage.png`, `analytics.png`, and `dashboard-final.png`.
