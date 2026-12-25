from fastapi import APIRouter

from app.api.routes import (
    admin,
    auth,
    blockchain,
    bookings,
    categories,
    customers,
    events,
    health,
    intelligence,
    notifications,
    reviews,
    storage,
    vendors,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(categories.router, prefix="/categories", tags=["Categories"])
api_router.include_router(customers.router, prefix="/customers", tags=["Customers"])
api_router.include_router(events.router, prefix="/events", tags=["Events & Optimization"])
api_router.include_router(bookings.router, prefix="/bookings", tags=["Bookings"])
api_router.include_router(reviews.router, prefix="/reviews", tags=["Reviews & Ratings"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["Notifications"])
api_router.include_router(vendors.router, prefix="/vendors", tags=["Vendors"])
api_router.include_router(admin.router, prefix="/admin", tags=["Admin"])
api_router.include_router(intelligence.router, prefix="/intelligence", tags=["Trust & Compatibility"])
api_router.include_router(storage.router, prefix="/storage", tags=["Storage"])
api_router.include_router(blockchain.router, tags=["Blockchain Audit Ledger"])
