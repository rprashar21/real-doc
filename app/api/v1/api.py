from fastapi import APIRouter
from app.api.v1.endpoints import health  # each module in endpoints/ holds the routes of one feature

api_router = APIRouter()
# include_router mounts a module's routes here. tags only group them in the Swagger UI (/docs).
api_router.include_router(health.router, tags=["health"])
