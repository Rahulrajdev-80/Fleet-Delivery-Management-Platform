from fastapi import FastAPI

from app.routers import auth, drivers, vehicles, deliveries, analytics
from app.websocket import tracking
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Fleet & Delivery Management Platform",
    description="Backend platform for managing delivery operations, drivers, vehicles, and real-time tracking.",
    version="1.0.0",
)

app.include_router(auth.router)
app.include_router(drivers.router)
app.include_router(vehicles.router)
app.include_router(deliveries.router)
app.include_router(tracking.router)
app.include_router(analytics.router)


@app.get("/", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "fleet-delivery-platform"}

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
