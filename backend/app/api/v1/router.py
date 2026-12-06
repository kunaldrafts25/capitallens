"""Version 1 API router aggregation."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import analysis, exports, health, projects

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(projects.router)
api_v1_router.include_router(analysis.router)
api_v1_router.include_router(exports.router)
