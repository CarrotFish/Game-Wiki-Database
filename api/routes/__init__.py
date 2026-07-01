"""
API 路由包
"""

from fastapi import APIRouter

# 创建主路由器
api_router = APIRouter()

# 导入并注册所有子路由
from .auth_routes import router as auth_router
from .game_routes import router as game_router
from .library_routes import router as library_router
from .character_routes import router as character_router
from .seed_routes import router as seed_router
from .admin_routes import router as admin_router

# 注册路由
api_router.include_router(auth_router)
api_router.include_router(game_router)
api_router.include_router(library_router)
api_router.include_router(character_router)
api_router.include_router(seed_router)
api_router.include_router(admin_router)
