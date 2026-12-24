# AgriTrace — Phase 4 Completion Report

**Phase:** 4 — Transport Matching & Spoilage Risk Prediction
**Date:** 30 November 2026

## What was built

### Spoilage risk model (`services/spoilage.py`)
- Transparent **rule-based model v1** scoring each harvest 0–100 from three
  explainable factors: shelf life consumed (0–50), storage quality (0–30),
  quality grade (0–20). Levels: low / medium / high / critical, each with a
  practical recommendation. Factors are stored as JSONB so a future
  scikit-learn model can replace the function without schema changes.
- **Spoilage page** (`/spoilage`) — latest assessment per harvest, one-click
  assess/re-assess (`POST /spoilage/<id>/assess`), ownership enforced.
- **Dashboard KPI** now shows the real average risk across the farmer's
  assessed harvests (demo farmer: 28% · Medium).

### Transport matching (`routes/transport.py`)
- **Provider profile** (`/transport/profile`, transport/admin) — vehicle type,
  capacity, availability, operating location (one-to-one with the user account).
- **Farmer requests transport** (`/transport/new`) for one of their
  stored/available harvests: pickup + destination. Cost estimate uses a
  documented placeholder heuristic (quantity × ₹3/kg) until distance-based
  costing arrives with maps.
- **Providers** see open requests, **accept** them (become the assigned
  provider), then update status: accepted → in_transit → delivered/cancelled.
- Role-based views: farmers see their requests, providers see open + own,
  admins see everything.

### Seed data
- Demo transport provider (`transport@agritrace.in` / `transport1234`) with
  profile, 1 sample transport request, 5 spoilage assessments.

## Tests performed (all passed)
- Spoilage page lists harvests with scores/levels/recommendations ✅
- Assess action saves a new assessment ✅
- Dashboard KPI shows real average risk ✅
- Provider sees profile strip + open request, accepts it (status → accepted,
  provider assigned) ✅
- Provider updates status → in_transit ✅
- Farmer blocked from provider profile page ✅
- Zero console errors ✅

## Screenshots
`spoilage.png`, `transport.png`
