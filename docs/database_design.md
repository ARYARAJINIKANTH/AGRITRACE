# AgriTrace — Database Design

**Engine:** PostgreSQL · **Driver:** psycopg (v3) · **SQL file:** `database/schema.sql`

The schema is deliberately simple: 8 tables, one `SERIAL` primary key per table,
foreign keys for every relationship, and `CHECK` constraints for values that must
never be impossible (negative quantities, risk scores outside 0–100, invalid roles).

---

## 1. Tables

### `users`
One table for every kind of account. The `role` column decides permissions.

| Column | Type | Constraints |
|---|---|---|
| `user_id` | SERIAL | PRIMARY KEY |
| `full_name` | VARCHAR(120) | NOT NULL |
| `email` | VARCHAR(160) | NOT NULL, UNIQUE |
| `password_hash` | VARCHAR(255) | NOT NULL (hash only — never plain text) |
| `phone` | VARCHAR(20) | — |
| `role` | VARCHAR(20) | NOT NULL, CHECK in (`farmer`, `buyer`, `transport`, `admin`) |
| `location` | VARCHAR(120) | — |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

### `crops`
The crop catalogue (tomato, onion, banana, turmeric, …).

| Column | Type | Constraints |
|---|---|---|
| `crop_id` | SERIAL | PRIMARY KEY |
| `crop_name` | VARCHAR(120) | NOT NULL, UNIQUE |
| `category` | VARCHAR(60) | — |
| `typical_shelf_life_days` | INTEGER | CHECK > 0 |

### `harvest_records`
A batch of produce harvested by a farmer and put into storage.

| Column | Type | Constraints |
|---|---|---|
| `harvest_id` | SERIAL | PRIMARY KEY |
| `farmer_id` | INTEGER | NOT NULL, FK → users |
| `crop_id` | INTEGER | NOT NULL, FK → crops |
| `quantity` | NUMERIC(10,2) | NOT NULL, CHECK > 0 |
| `unit` | VARCHAR(20) | NOT NULL, DEFAULT 'kg' |
| `harvest_date` | DATE | NOT NULL |
| `quality_grade` | VARCHAR(20) | CHECK in (`A`, `B`, `C`) |
| `storage_type` | VARCHAR(60) | — |
| `storage_location` | VARCHAR(120) | — |
| `expected_shelf_life` | INTEGER | CHECK > 0 |
| `status` | VARCHAR(20) | NOT NULL, DEFAULT 'stored', CHECK in (`stored`, `available`, `reserved`, `sold`, `spoiled`) |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

**Indexes:** `farmer_id`, `status`, `crop_id` (the common lookup paths).

### `market_prices`
One row per crop + market + day. The UNIQUE constraint prevents duplicate daily entries.

| Column | Type | Constraints |
|---|---|---|
| `price_id` | SERIAL | PRIMARY KEY |
| `crop_id` | INTEGER | NOT NULL, FK → crops |
| `market_name` | VARCHAR(120) | NOT NULL |
| `location` | VARCHAR(120) | — |
| `price_per_unit` | NUMERIC(10,2) | NOT NULL, CHECK ≥ 0 |
| `recorded_date` | DATE | NOT NULL, DEFAULT CURRENT_DATE |
| `source` | VARCHAR(120) | — |

**Unique:** (`crop_id`, `market_name`, `recorded_date`) · **Index:** (`crop_id`, `recorded_date`).

### `buyer_requests`
What a buyer wants to buy.

| Column | Type | Constraints |
|---|---|---|
| `request_id` | SERIAL | PRIMARY KEY |
| `buyer_id` | INTEGER | NOT NULL, FK → users |
| `crop_id` | INTEGER | NOT NULL, FK → crops |
| `requested_quantity` | NUMERIC(10,2) | NOT NULL, CHECK > 0 |
| `offered_price` | NUMERIC(10,2) | CHECK ≥ 0 |
| `delivery_location` | VARCHAR(120) | — |
| `request_status` | VARCHAR(20) | NOT NULL, DEFAULT 'open', CHECK in (`open`, `matched`, `fulfilled`, `cancelled`) |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

**Indexes:** `crop_id`, `request_status` (used by marketplace matching).

### `transport_providers`
A vehicle/service account. One-to-one with a user account (`user_id` is UNIQUE).

| Column | Type | Constraints |
|---|---|---|
| `provider_id` | SERIAL | PRIMARY KEY |
| `user_id` | INTEGER | NOT NULL, UNIQUE, FK → users |
| `vehicle_type` | VARCHAR(60) | — |
| `capacity` | NUMERIC(10,2) | CHECK > 0 |
| `availability` | BOOLEAN | NOT NULL, DEFAULT TRUE |
| `operating_location` | VARCHAR(120) | — |

### `transport_requests`
A farmer's request to move one harvest batch.

| Column | Type | Constraints |
|---|---|---|
| `transport_request_id` | SERIAL | PRIMARY KEY |
| `harvest_id` | INTEGER | NOT NULL, FK → harvest_records |
| `provider_id` | INTEGER | FK → transport_providers (nullable until matched) |
| `pickup_location` | VARCHAR(120) | — |
| `destination` | VARCHAR(120) | — |
| `estimated_cost` | NUMERIC(10,2) | CHECK ≥ 0 |
| `status` | VARCHAR(20) | NOT NULL, DEFAULT 'requested', CHECK in (`requested`, `accepted`, `in_transit`, `delivered`, `cancelled`) |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() |

**Indexes:** `harvest_id`, `provider_id`.

### `spoilage_assessments`
AI-assisted risk scores for a harvest batch. `factors` is `JSONB` so the model
can store many signals (temperature, days in storage, humidity, …) without
changing the table.

| Column | Type | Constraints |
|---|---|---|
| `assessment_id` | SERIAL | PRIMARY KEY |
| `harvest_id` | INTEGER | NOT NULL, FK → harvest_records |
| `risk_score` | NUMERIC(5,2) | NOT NULL, CHECK 0–100 |
| `risk_level` | VARCHAR(20) | NOT NULL, CHECK in (`low`, `medium`, `high`, `critical`) |
| `assessment_date` | DATE | NOT NULL, DEFAULT CURRENT_DATE |
| `factors` | JSONB | — |
| `recommendation` | TEXT | — |

**Index:** `harvest_id`.

---

## 2. Relationships (ER summary)

```
users ──1:N──► harvest_records ◄──N:1── crops
  │                  │  │
  │                  │  └──1:N──► spoilage_assessments
  │                  └──1:N──► transport_requests ◄──N:1── transport_providers ──1:1── users
  └──1:N──► buyer_requests ◄──N:1── crops
crops ──1:N──► market_prices
```

- A **farmer** (user) owns many **harvest records**; each harvest is one **crop**.
- A **crop** has many **market price** observations and many **buyer requests**.
- A **buyer** (user) posts many **buyer requests**.
- A **transport provider** is one **user** account plus vehicle details.
- A **transport request** moves one **harvest** and is served by one **provider**.
- A **harvest** can have many **spoilage assessments** over time (history).

## 3. Design Decisions (kept beginner-friendly)

1. **Single `users` table** instead of four separate tables — simpler queries, one login system.
2. **`SERIAL` keys** instead of UUIDs — easier to read while learning; can migrate later.
3. **Status columns as CHECK-constrained text** instead of separate lookup tables — fewer joins, still safe.
4. **`JSONB` for model factors** — the AI phase won't need schema changes.
5. **Indexes only where lookups happen** — no speculative over-engineering.
