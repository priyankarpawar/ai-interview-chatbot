from fastapi import APIRouter

from app.api.routes import admin, auth, student

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["Auth"])
api_router.include_router(student.router, prefix="/student", tags=["Student"])
api_router.include_router(admin.router, prefix="/admin", tags=["Admin"])

