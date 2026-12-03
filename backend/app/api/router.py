"""API router — aggregates route modules."""

from fastapi import APIRouter

from app.api import chat, health, transactions

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(transactions.router)
api_router.include_router(chat.router)
