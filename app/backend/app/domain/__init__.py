from fastapi import APIRouter

from . import admin, agent, collaboration, projects
from .seed import seed

router = APIRouter()
for module in (projects, collaboration, agent, admin):
    router.include_router(module.router)

__all__ = ["router", "seed"]
