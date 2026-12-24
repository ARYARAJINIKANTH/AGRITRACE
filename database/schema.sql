-- ============================================================================
-- AgriTrace — PostgreSQL schema (Phase 1 design, implemented in Phase 2)
-- ============================================================================
-- How to apply (once PostgreSQL is set up):
--   psql -U postgres -d agritrace -f database/schema.sql
--
-- Design notes:
--   * Every table has a SERIAL primary key (simple, beginner-friendly).
--   * Foreign keys keep related rows consistent.
--   * CHECK constraints reject impossible values (negative quantities, etc.).
--   * Indexes are added only where lookups will actually happen.
--   * Timestamps use TIMESTAMPTZ and default to NOW().
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. users — farmers, buyers, transport providers and admins in one table.
--    The `role` column tells the app which kind of user this is.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    user_id       SERIAL PRIMARY KEY,
    full_name     VARCHAR(120) NOT NULL,
    email         VARCHAR(160) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    phone         VARCHAR(20),
    role          VARCHAR(20) NOT NULL
                  CHECK (role IN ('farmer', 'buyer', 'transport', 'admin')),
    location      VARCHAR(120),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 2. crops — the catalogue of crops that can be harvested / traded.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS crops (
    crop_id               SERIAL PRIMARY KEY,
    crop_name             VARCHAR(120) NOT NULL UNIQUE,
    category              VARCHAR(60),
    typical_shelf_life_days INTEGER CHECK (typical_shelf_life_days > 0)
);

-- ----------------------------------------------------------------------------
-- 3. harvest_records — produce a farmer has harvested and stored.
--    status lifecycle: 'stored' -> 'available' -> 'reserved' -> 'sold'
--                      (or 'spoiled' if it is lost).
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS harvest_records (
    harvest_id         SERIAL PRIMARY KEY,
    farmer_id          INTEGER NOT NULL REFERENCES users (user_id),
    crop_id            INTEGER NOT NULL REFERENCES crops (crop_id),
    quantity           NUMERIC(10, 2) NOT NULL CHECK (quantity > 0),
    unit               VARCHAR(20) NOT NULL DEFAULT 'kg',
    harvest_date       DATE NOT NULL,
    quality_grade      VARCHAR(20)
                       CHECK (quality_grade IN ('A', 'B', 'C')),
    storage_type       VARCHAR(60),
    storage_location   VARCHAR(120),
    expected_shelf_life INTEGER CHECK (expected_shelf_life > 0),
    status             VARCHAR(20) NOT NULL DEFAULT 'stored'
                       CHECK (status IN ('stored', 'available', 'reserved', 'sold', 'spoiled')),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_harvest_farmer ON harvest_records (farmer_id);
CREATE INDEX idx_harvest_status ON harvest_records (status);
CREATE INDEX idx_harvest_crop   ON harvest_records (crop_id);

-- ----------------------------------------------------------------------------
-- 4. market_prices — daily price observations from different markets.
--    One row per crop + market + day (enforced by the UNIQUE constraint).
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS market_prices (
    price_id        SERIAL PRIMARY KEY,
    crop_id         INTEGER NOT NULL REFERENCES crops (crop_id),
    market_name     VARCHAR(120) NOT NULL,
    location        VARCHAR(120),
    price_per_unit  NUMERIC(10, 2) NOT NULL CHECK (price_per_unit >= 0),
    recorded_date   DATE NOT NULL DEFAULT CURRENT_DATE,
    source          VARCHAR(120),
    UNIQUE (crop_id, market_name, recorded_date)
);

CREATE INDEX idx_prices_crop_date ON market_prices (crop_id, recorded_date);

-- ----------------------------------------------------------------------------
-- 5. buyer_requests — what buyers want to buy, and at what price.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS buyer_requests (
    request_id         SERIAL PRIMARY KEY,
    buyer_id           INTEGER NOT NULL REFERENCES users (user_id),
    crop_id            INTEGER NOT NULL REFERENCES crops (crop_id),
    requested_quantity NUMERIC(10, 2) NOT NULL CHECK (requested_quantity > 0),
    offered_price      NUMERIC(10, 2) CHECK (offered_price >= 0),
    delivery_location  VARCHAR(120),
    request_status     VARCHAR(20) NOT NULL DEFAULT 'open'
                       CHECK (request_status IN ('open', 'matched', 'fulfilled', 'cancelled')),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_buyer_requests_crop   ON buyer_requests (crop_id);
CREATE INDEX idx_buyer_requests_status ON buyer_requests (request_status);

-- ----------------------------------------------------------------------------
-- 6. transport_providers — vehicles/services available for pickup & delivery.
--    One provider account links to one user account.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transport_providers (
    provider_id        SERIAL PRIMARY KEY,
    user_id            INTEGER NOT NULL UNIQUE REFERENCES users (user_id),
    vehicle_type       VARCHAR(60),
    capacity           NUMERIC(10, 2) CHECK (capacity > 0),
    availability       BOOLEAN NOT NULL DEFAULT TRUE,
    operating_location VARCHAR(120)
);

-- ----------------------------------------------------------------------------
-- 7. transport_requests — a farmer asks a provider to move a harvest.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transport_requests (
    transport_request_id SERIAL PRIMARY KEY,
    harvest_id           INTEGER NOT NULL REFERENCES harvest_records (harvest_id),
    provider_id          INTEGER REFERENCES transport_providers (provider_id),
    pickup_location      VARCHAR(120),
    destination          VARCHAR(120),
    estimated_cost       NUMERIC(10, 2) CHECK (estimated_cost >= 0),
    status               VARCHAR(20) NOT NULL DEFAULT 'requested'
                         CHECK (status IN ('requested', 'accepted', 'in_transit', 'delivered', 'cancelled')),
    created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_transport_harvest  ON transport_requests (harvest_id);
CREATE INDEX idx_transport_provider ON transport_requests (provider_id);

-- ----------------------------------------------------------------------------
-- 8. spoilage_assessments — AI-assisted risk scores for a harvest batch.
--    `factors` is JSONB so the model can store many signals without
--    changing the table. risk_score is 0–100.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS spoilage_assessments (
    assessment_id   SERIAL PRIMARY KEY,
    harvest_id      INTEGER NOT NULL REFERENCES harvest_records (harvest_id),
    risk_score      NUMERIC(5, 2) NOT NULL CHECK (risk_score >= 0 AND risk_score <= 100),
    risk_level      VARCHAR(20) NOT NULL
                    CHECK (risk_level IN ('low', 'medium', 'high', 'critical')),
    assessment_date DATE NOT NULL DEFAULT CURRENT_DATE,
    factors         JSONB,
    recommendation  TEXT
);

CREATE INDEX idx_spoilage_harvest ON spoilage_assessments (harvest_id);

-- ============================================================================
-- Relationships (summary)
--   users 1───* harvest_records        (a farmer owns many harvests)
--   crops 1───* harvest_records        (a crop appears in many harvests)
--   crops 1───* market_prices          (many price observations per crop)
--   users 1───* buyer_requests         (a buyer posts many requests)
--   crops 1───* buyer_requests
--   users 1───1 transport_providers    (one account per provider)
--   harvest_records 1───* transport_requests
--   transport_providers 1───* transport_requests
--   harvest_records 1───* spoilage_assessments
-- ============================================================================
