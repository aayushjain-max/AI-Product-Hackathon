from fastapi import APIRouter
from app.routes.auth import router as auth_router
from app.routes.prospects import router as prospects_router
from app.routes.activities import router as activities_router
from app.routes.calls import router as calls_router
from app.routes.ai import router as ai_router
from app.routes.calendar import router as calendar_router
from app.routes.email import router as email_router
from app.routes.uploads import router as uploads_router
from app.routes.search import router as search_router
from app.routes.manager import router as manager_router
from app.routes.digest import router as digest_router
from app.routes.orgs import router as orgs_router
from app.routes.follow_up import router as follow_up_router

api_router = APIRouter(prefix="/api")

api_router.include_router(auth_router)
api_router.include_router(prospects_router)
api_router.include_router(activities_router)
api_router.include_router(calls_router)
api_router.include_router(ai_router)
api_router.include_router(calendar_router)
api_router.include_router(email_router)
api_router.include_router(uploads_router)
api_router.include_router(search_router)
api_router.include_router(manager_router)
api_router.include_router(digest_router)
api_router.include_router(orgs_router)
api_router.include_router(follow_up_router)

__all__ = ["api_router"]
