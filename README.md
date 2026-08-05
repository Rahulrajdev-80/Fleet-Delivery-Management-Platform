# Fleet & Delivery Management Platform

Backend for managing delivery operations, drivers, vehicles, real-time tracking, and analytics.

**Stack:** FastAPI · PostgreSQL · SQLAlchemy · Alembic · Redis · Celery · WebSockets · JWT

---

## 1. Prerequisites (Windows)

- Python 3.11+
- PostgreSQL 17 (already installed)
- Memurai (Redis-compatible, for Windows) — download from https://www.memurai.com/get-memurai and install as a service

## 2. Setup

```powershell
cd fleet-delivery-platform
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 3. Database setup

Open `psql` and run:

```sql
CREATE DATABASE fleet_delivery_db;
CREATE USER fleet_admin WITH PASSWORD 'ChangeThisPassword123';
GRANT ALL PRIVILEGES ON DATABASE fleet_delivery_db TO fleet_admin;
\c fleet_delivery_db
GRANT ALL ON SCHEMA public TO fleet_admin;
```

## 4. Configure environment

Edit `.env` — set a real `SECRET_KEY` (any long random string) and confirm `DATABASE_URL` matches your setup.

## 5. Run migrations

```powershell
alembic revision --autogenerate -m "initial schema"
alembic upgrade head
```

## 6. Seed sample data (optional but recommended)

```powershell
python seed.py
```

Creates:
- `admin@fleet.com` / `Admin@123`
- `dispatcher@fleet.com` / `Dispatch@123`
- `driver@fleet.com` / `Driver@123`
- One vehicle, one driver record, one sample delivery.

## 7. Run the API

```powershell
uvicorn app.main:app --reload
```

Visit **http://127.0.0.1:8000/docs** for Swagger UI.

## 8. Run Redis-dependent features (Celery)

In a separate terminal (with `.venv` activated):

```powershell
celery -A app.celery_app worker --pool=solo --loglevel=info
```

For the scheduled delay-check task, in another terminal:

```powershell
celery -A app.celery_app beat --loglevel=info
```

> `--pool=solo` is required on Windows — the default prefork pool doesn't work there.

## 9. Run tests

```powershell
pytest tests/ -v
```

---

## API overview

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `/auth/login`, `/auth/refresh` |
| Drivers | `POST/GET /drivers`, `PUT/DELETE /drivers/{id}` (delete = suspend) |
| Vehicles | `POST/GET /vehicles`, `PUT/DELETE /vehicles/{id}` |
| Deliveries | `POST/GET /deliveries`, `GET/PUT/DELETE /deliveries/{id}`, `POST /deliveries/{id}/assign` |
| Tracking | `POST /tracking/location`, `GET /tracking/{delivery_id}`, `WS /ws/tracking/{delivery_id}?token=...` |
| Analytics | `GET /analytics/dashboard`, `/analytics/drivers`, `/analytics/deliveries` |

## Roles

- **Admin** — full access, manages drivers/vehicles, views analytics
- **Dispatcher** — creates/assigns/updates deliveries
- **Driver** — views own assigned deliveries, posts location, updates delivery progress

## Delivery status flow

```
Pending → Assigned → Picked Up → In Transit → Delivered
   ↓          ↓            ↓            ↓
   └──────────┴────────────┴──── Cancelled
```

Enforced server-side in `app/services/delivery_status.py` — illegal jumps (e.g. Pending → Delivered) are rejected with a 400.

## WebSocket usage

Connect to `ws://127.0.0.1:8000/ws/tracking/{delivery_id}?token=<access_token>` to receive live location broadcasts as a dispatcher. Drivers push updates via `POST /tracking/location`, which persists to Postgres, caches the latest point in Redis, and broadcasts to connected sockets.

## Notes on design decisions

- **Reassignment** creates a fresh `Assignment` row rather than mutating the old one, preserving history for analytics.
- **Notifications** are queued via Celery (`send_notification.delay(...)`) so the API request isn't blocked; if Celery/Redis isn't running, the call fails silently with a console log rather than breaking the request.
- **Analytics dashboard** results are cached in Redis for 60 seconds to reduce aggregate query load.
- **Driver DELETE** is implemented as a suspend (soft state change) rather than a hard delete, since deliveries reference drivers via assignments and hard-deleting would break history.

## Known follow-ups (not yet implemented)

- Docker Compose (native Postgres/Memurai used instead due to Windows Docker/WSL2 issues)
- Route optimization for multi-stop deliveries (currently straight-line haversine distance only)
- Geo-fencing auto-detection
- Email/push notification delivery (currently logs to console + DB row)
